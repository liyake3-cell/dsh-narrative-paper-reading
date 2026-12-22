# -*- coding: utf-8 -*-
"""一步生成 base64 带图版笔记（Step 7 硬性要求 2/3 的自动化实现）。

把笔记中的 ![figN](figures/figN.png) / ![extfigN](figures/extfigN.png) 等任意图名
替换为 ![label](data:image/jpeg;base64,...)，
保留 markdown 图片包裹语法，同时完成压缩与校验。

策略：
- 无透明通道的论文数据图 -> JPEG（透明背景自动铺白底）
- 高清大图（max(w,h) > 1700 或原始 PNG > 900KB）先等比降采样到最长边 <= 1500px
- 自适应质量：从 q88 起每 2 档下调，直到单张 base64 <= TARGET(300000 字符)，
  q80 为可读性止损下限（色彩密集网络图压到 q80 仍略超 30 万属正常，勿再硬压）
- 生成后做三相等校验：n_mdimg("![") == n_data("data:image/") == n_fig("](figures/fig")

用法：
    python make_b64_version.py <笔记.md 绝对路径>
输出：
    <笔记>_带图版.md（同目录）
"""
import base64, io, os, re, sys
from PIL import Image

TARGET = 300000          # 单张 base64 字符数上限
Q_FLOOR = 80             # 质量止损下限（q80，勿更低）
MAX_EDGE = 1500          # 降采样后最长边
DOWN_THRESHOLD_PX = 1700
DOWN_THRESHOLD_KB = 900


def main(src):
    out_path = src[:-3] + "_带图版.md"
    base = os.path.dirname(src)
    text = open(src, encoding="utf-8").read()
    pattern = re.compile(r"!\[([^\]\s]+)\]\((figures/[^)\s]+\.png)\)")
    stats = []

    def repl(m):
        label, rel = m.group(1), m.group(2)
        path = os.path.join(base, rel)
        im = Image.open(path)
        w, h = im.size
        orig = os.path.getsize(path)
        need_down = (max(w, h) > DOWN_THRESHOLD_PX) or (orig > DOWN_THRESHOLD_KB * 1024)
        if im.mode in ("RGBA", "P", "LA", "PA"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        if need_down:
            s = float(MAX_EDGE) / max(w, h)
            im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
        q, b64 = 88, ""
        for q in (88, 86, 84, 82, Q_FLOOR):
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=q, optimize=True)
            b64 = base64.b64encode(buf.getvalue()).decode()
            if len(b64) <= TARGET:
                break
        stats.append((label, f"{w}x{h}", f"{orig/1024:.0f}KB",
                      "down" if need_down else "keep",
                      f"{im.size[0]}x{im.size[1]}", f"q{q}", len(b64)))
        return f"![{label}](data:image/jpeg;base64,{b64})"

    out = pattern.sub(repl, text)

    n_mdimg, n_data = out.count("!["), out.count("data:image/")
    n_fig = text.count("](figures/")
    ok = (n_mdimg == n_data == n_fig) and n_fig > 0
    open(out_path, "w", encoding="utf-8").write(out)

    print(f"n_mdimg={n_mdimg} n_data={n_data} n_fig={n_fig} -> {'OK' if ok else 'MISMATCH!'}")
    for s in stats:
        print(f"  {s[0]}: {s[1]} {s[2]} {s[3]} -> {s[4]} {s[5]} b64={s[6]:,}")
    print(f"output: {out_path}")
    print(f"file size: {os.path.getsize(out_path)/1024/1024:.2f} MB")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
