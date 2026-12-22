#!/usr/bin/env python3
"""
Extract text and publication figures from a paper PDF for narrative literature reading.

Usage:
    python extract_paper.py <paper.pdf> <output_dir> [--dpi 300]

Outputs:
    <output_dir>/paper_text.txt   - full text (per page, plain text)
    <output_dir>/figures/figN.png - extracted main figures (high-DPI renders)
    <output_dir>/figures/extfigN.png - Extended Data figures (if present)
    <output_dir>/figures/supfigN.png - Supplementary figures (if present)
    <output_dir>/figures.json     - mapping: figure num -> {file, page, caption, kind}

Figure extraction strategy:
    Most journal figures (especially Nature/Science/Cell) are a mix of raster
    images, vector drawings and text. Simply looking for embedded raster image
    bboxes misses phylogenetic trees, maps, bar plots, etc.

    We therefore locate each figure caption and crop the entire page region
    above the caption (from the previous caption, the page header margin, or
    the top of the page). This captures raster images, vector graphics, text
    labels and annotations in one shot.

    For figures that continue from the previous page, we also crop the bottom
    of the preceding page and vertically stitch the two parts.
"""
import argparse
import io
import json
import re
import sys
from pathlib import Path

import pymupdf  # PyMuPDF >= 1.24
from PIL import Image

# --- caption patterns -----------------------------------------------------
CAPTION_RE = re.compile(
    r'^\s*(?:(?:Extended\s+Data|Supplementary|Supplementary\s+Information)\s+)?'
    r'(?:Fig(?:ure)?\.?|FIG(?:URE)?\.?|图)\s*\.?\s*(\d+[A-Za-z]?)',
    re.IGNORECASE,
)
SUPPORTED_EXT = {'.pdf'}


def classify_caption(text: str) -> tuple[str, str] | None:
    """Return (fig_number, kind) for a caption line, or None.

    Kind is decided by the LEADING prefix only ("Extended Data ...",
    "Supplementary ..."), NOT by keywords elsewhere in the caption body —
    Nature captions frequently cite other figures inside their own text.
    """
    low = text.lower().lstrip()
    kind = 'main'
    if low.startswith('extended data'):
        kind = 'ext'
    elif low.startswith('supplementary'):
        kind = 'sup'
    m = CAPTION_RE.match(text)
    if not m:
        return None
    return (m.group(1), kind)


def extract_text(doc: pymupdf.Document, out_dir: Path) -> None:
    parts = []
    for i, page in enumerate(doc, 1):
        parts.append(f"\n===== PAGE {i} =====\n")
        parts.append(page.get_text("text"))
    (out_dir / "paper_text.txt").write_text("".join(parts), encoding="utf-8")


# ---------------------------------------------------------------------------
# Visual-element helpers (used for cross-page fallback and diagnostics)
# ---------------------------------------------------------------------------
def get_visual_bboxes(page: pymupdf.Page, min_area: float = 200.0) -> list[pymupdf.Rect]:
    """Collect raster-image and vector-drawing bboxes on a page."""
    bboxes: list[pymupdf.Rect] = []
    try:
        for info in page.get_image_info():
            bbox = pymupdf.Rect(info["bbox"])
            area = bbox.width * bbox.height
            if bbox.width > 10 and bbox.height > 10 and area >= min_area:
                bboxes.append(bbox)
    except Exception:
        pass
    try:
        for d in page.get_drawings():
            r = d.get("rect")
            if r:
                bbox = pymupdf.Rect(r)
                area = bbox.width * bbox.height
                if bbox.width > 5 and bbox.height > 5 and area >= min_area:
                    bboxes.append(bbox)
    except Exception:
        pass
    return bboxes


def merge_bboxes(bboxes: list[pymupdf.Rect], x_gap: float = 20.0,
                 y_gap: float = 20.0) -> list[pymupdf.Rect]:
    """Merge bboxes that overlap or are close to each other."""
    if not bboxes:
        return []
    bboxes = sorted(bboxes, key=lambda r: (r.y0, r.x0))
    merged = [bboxes[0]]
    for r in bboxes[1:]:
        last = merged[-1]
        x_overlap = not (r.x1 < last.x0 - x_gap or r.x0 > last.x1 + x_gap)
        y_overlap = not (r.y1 < last.y0 - y_gap or r.y0 > last.y1 + y_gap)
        if x_overlap and y_overlap:
            merged[-1] = last | r
        else:
            merged.append(r)
    return merged


# ---------------------------------------------------------------------------
# Main figure-region detection
# ---------------------------------------------------------------------------
def estimate_figure_x_range(page: pymupdf.Page, top: float, cap_y0: float) -> tuple[float, float] | None:
    """Inspect visual elements above the caption to infer the figure's horizontal span.

    This handles both full-width figures (e.g. Fig. 1) and column-width figures
    in two-column layouts (e.g. Fig. 2 in this Nature paper).
    """
    bboxes = get_visual_bboxes(page, min_area=200)
    candidates = [b for b in bboxes if b.y1 <= cap_y0 + 15 and b.y0 >= top - 5]
    if not candidates:
        return None
    merged = merge_bboxes(candidates, x_gap=25, y_gap=25)
    x0 = min(m.x0 for m in merged)
    x1 = max(m.x1 for m in merged)
    return (x0, x1)


def column_bounds_from_caption(page_rect: pymupdf.Rect, cap_x0: float, cap_x1: float) -> tuple[float, float]:
    """Fallback column inference from caption horizontal position."""
    page_w = page_rect.width
    col_margin = page_w * 0.02
    if cap_x1 - cap_x0 < page_w * 0.55:
        if cap_x0 < page_w * 0.40:
            return (page_rect.x0 + col_margin, page_w * 0.49)
        else:
            return (page_w * 0.51, page_rect.x1 - col_margin)
    return (page_rect.x0 + col_margin, page_rect.x1 - col_margin)


def find_figure_rect_on_page(page: pymupdf.Page, caption_block: tuple,
                             prev_caption_bottom: float | None,
                             header_margin: float = 45.0) -> pymupdf.Rect:
    """Return the page region above a caption that should contain the figure."""
    cap_x0, cap_y0, cap_x1, cap_y1, _, _, _ = caption_block
    page_rect = page.rect

    # Upper boundary: just below the previous caption on this page,
    # or below the page header.
    if prev_caption_bottom is not None and prev_caption_bottom + 10 < cap_y0:
        top = prev_caption_bottom + 10
    else:
        top = header_margin

    # Horizontal bounds: prefer visual-element inference; fall back to caption column.
    x_range = estimate_figure_x_range(page, top, cap_y0)
    if x_range is not None:
        x0, x1 = x_range
        margin = page_rect.width * 0.015
        x0 = max(page_rect.x0 + 3, x0 - margin)
        x1 = min(page_rect.x1 - 3, x1 + margin)
    else:
        x0, x1 = column_bounds_from_caption(page_rect, cap_x0, cap_x1)

    return pymupdf.Rect(x0, top, x1, cap_y0)


def find_bottom_figure_on_page(page: pymupdf.Page, x0: float, x1: float,
                               header_margin: float = 45.0,
                               footer_margin: float = 30.0) -> pymupdf.Rect | None:
    """Find a figure region at the bottom of the previous page that aligns
    horizontally with the current figure. Used for page-spanning figures."""
    page_rect = page.rect
    page_h = page_rect.height

    bboxes = get_visual_bboxes(page, min_area=500)
    merged = merge_bboxes(bboxes, x_gap=15, y_gap=15)

    # Candidates in the lower half of the page, avoiding header/footer.
    candidates = [
        m for m in merged
        if m.y0 > header_margin and m.y1 < page_h - footer_margin and m.y1 > page_h * 0.45
    ]
    if not candidates:
        return None

    # Prefer candidates that horizontally overlap the current figure.
    overlapping = [m for m in candidates if not (m.x1 < x0 or m.x0 > x1)]
    if overlapping:
        candidates = overlapping

    # Pick the lowest one (closest to page bottom).
    candidates.sort(key=lambda r: r.y1, reverse=True)
    best = candidates[0]

    # Grow upward to include any aligned visual elements on the same page.
    aligned = [
        m for m in merged
        if not (m.x1 < best.x0 or m.x0 > best.x1)
        and m.y0 > header_margin
        and m.y1 <= best.y1 + 15
    ]
    if aligned:
        best = aligned[0]

    # Ensure the rect reaches near the page bottom so we don't clip the figure.
    best = best | pymupdf.Rect(best.x0, best.y0, best.x1, page_h - footer_margin)
    return best


def collect_figure_regions(doc: pymupdf.Document, pno: int, caption_block: tuple,
                           prev_caption_bottom: float | None,
                           header_margin: float = 45.0) -> list[tuple[int, pymupdf.Rect]]:
    """Return [(page_index, rect), ...] for the figure belonging to caption_block.

    Handles single-page figures and figures that span from the previous page.
    """
    page = doc[pno - 1]
    current_rect = find_figure_rect_on_page(page, caption_block, prev_caption_bottom,
                                            header_margin)
    regions = [(pno - 1, current_rect)]

    page_h = page.rect.height
    cap_y0 = caption_block[1]

    # Heuristic for page-spanning figures:
    # - the current-page figure region does not start near the top, AND
    # - the caption is not at the very top of the page.
    if current_rect.y0 > page_h * 0.30 and cap_y0 > page_h * 0.35 and pno > 1:
        prev_page = doc[pno - 2]
        prev_rect = find_bottom_figure_on_page(prev_page, current_rect.x0, current_rect.x1,
                                               header_margin)
        if prev_rect is not None:
            regions.insert(0, (pno - 2, prev_rect))

    return regions


def render_regions(doc: pymupdf.Document, regions: list[tuple[int, pymupdf.Rect]],
                   zoom: float) -> Image.Image:
    """Render one or more page regions and stitch them vertically."""
    images: list[Image.Image] = []
    for page_idx, rect in regions:
        page = doc[page_idx]
        mat = pymupdf.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, clip=rect)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        images.append(img)

    if len(images) == 1:
        return images[0]

    total_h = sum(img.height for img in images)
    max_w = max(img.width for img in images)
    stitched = Image.new("RGB", (max_w, total_h), "white")
    y = 0
    for img in images:
        stitched.paste(img, (0, y))
        y += img.height
    return stitched


def extract_figures(doc: pymupdf.Document, out_dir: Path, dpi: int) -> list[dict]:
    fig_dir = out_dir / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    zoom = dpi / 72.0
    figures = []
    seen: dict[tuple[str, str], int] = {}
    all_captions: dict[int, list] = {}

    # Pass 1: locate captions per page
    for pno, page in enumerate(doc, 1):
        blocks = page.get_text("blocks")
        caps = []
        for b in blocks:
            if len(b) >= 5 and b[6] == 0:
                text = b[4].strip().replace("\n", " ")
                cls = classify_caption(text)
                if cls and len(text) < 5000:
                    caps.append((b, cls[0], cls[1]))
        caps.sort(key=lambda c: c[0][1])  # sort by y0
        all_captions[pno] = caps

    # Pass 2: render figure crops
    for pno, page in enumerate(doc, 1):
        caps = all_captions.get(pno, [])
        prev_bottom = None
        for (block, num, kind) in caps:
            key = (kind, num)
            if key in seen:
                prev_bottom = block[3]
                continue

            regions = collect_figure_regions(doc, pno, block, prev_bottom)
            if not regions:
                prev_bottom = block[3]
                continue

            try:
                img = render_regions(doc, regions, zoom)
            except Exception as exc:
                print(f"  [warn] failed to render {kind}:{num}: {exc}", file=sys.stderr)
                prev_bottom = block[3]
                continue

            if img.width < 40 or img.height < 40:
                prev_bottom = block[3]
                continue

            prefix = {"main": "fig", "ext": "extfig", "sup": "supfig"}[kind]
            fname = f"{prefix}{num}.png"
            fpath = fig_dir / fname
            img.save(fpath, "PNG")

            figures.append({
                "num": num,
                "kind": kind,
                "file": f"figures/{fname}",
                "page": pno,
                "caption": block[4].strip(),
            })
            seen[key] = len(figures)
            prev_bottom = block[3]
            print(f"  [ok] {kind}:{num} -> {fname} (page {pno}, {img.width}x{img.height})")

    return figures


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract text+figures from paper PDF")
    ap.add_argument("pdf", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--dpi", type=int, default=300)
    args = ap.parse_args()

    if args.pdf.suffix.lower() not in SUPPORTED_EXT:
        print(f"Unsupported file: {args.pdf} (only PDF supported)", file=sys.stderr)
        return 2
    if not args.pdf.exists():
        print(f"PDF not found: {args.pdf}", file=sys.stderr)
        return 2

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"Opening {args.pdf} ...")
    doc = pymupdf.open(args.pdf)
    print(f"  pages: {doc.page_count}")

    print("Extracting text ...")
    extract_text(doc, out_dir)
    print("Extracting figures ...")
    figures = extract_figures(doc, out_dir, args.dpi)
    (out_dir / "figures.json").write_text(
        json.dumps(figures, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    main_figs = [f for f in figures if f["kind"] == "main"]
    ext_figs = [f for f in figures if f["kind"] == "ext"]
    sup_figs = [f for f in figures if f["kind"] == "sup"]
    print("\n==== SUMMARY ====")
    print(f"  main figures : {len(main_figs)}")
    print(f"  extended data: {len(ext_figs)}")
    print(f"  supplementary: {len(sup_figs)}")
    print(f"  text         : {out_dir / 'paper_text.txt'}")
    print(f"  figures.json : {out_dir / 'figures.json'}")
    doc.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
