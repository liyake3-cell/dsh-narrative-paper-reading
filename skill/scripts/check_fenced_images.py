# -*- coding: utf-8 -*-
r"""
check_fenced_images.py — 扫描「![figN](...)」被 ``` 代码围栏包住的笔记文件

【根因】Markdown 渲染器（IMA、Tripora、VSCode、GitHub）会把代码块里的内容原样显示。
若把图片 markdown 写进 ``` 围栏（"image block" 写法的常见错误），就会出现
「图区域是 base64 乱码 / 纯文本 ![figN](...)」的表象——本质是渲染器拒绝把代码块当图片。

【使用】
    # 扫描整个笔记目录
    python check_fenced_images.py [ROOT]                # 默认扫描当前工作目录

    # 单个文件快速检查（返回码：0=干净，1=有围栏内图片）
    python check_fenced_images.py --file path/to/note.md
"""
import os, re, sys
FENCE = re.compile(r"^\s*(```|~~~)\s*$")
IMG = re.compile(r"\s*!\[fig\d+\]\(")


def stat(text):
    """返回 (围栏内图片数, 正常段落图片数)"""
    in_f = nf = nn = 0
    for ln in text.split("\n"):
        if FENCE.match(ln):
            in_f ^= 1
            continue
        if IMG.match(ln):
            if in_f:
                nf += 1
            else:
                nn += 1
    return nf, nn


def scan_dir(root):
    rows = []
    for dp, _, fs in os.walk(root):
        for f in fs:
            if not f.lower().endswith(".md"):
                continue
            try:
                t = open(os.path.join(dp, f), encoding="utf-8").read()
            except Exception:
                continue
            nf, nn = stat(t)
            if nf or nn:
                rows.append((os.path.relpath(os.path.join(dp, f), root), nf, nn,
                             os.path.getsize(os.path.join(dp, f))))
    rows.sort(key=lambda r: (-r[1], r[0]))
    bad = [r for r in rows if r[1]]
    print(f"{'文件':<76} {'围栏内':>6} {'正常':>5} {'大小':>10}")
    print("-" * 104)
    for rel, nf, nn, sz in rows:
        mark = "  <== 图片不会渲染" if nf else ""
        print(f"{rel:<76} {nf:>6} {nn:>5} {sz:>10,}{mark}")
    print()
    print(f"含图片的笔记 {len(rows)} 个；图片被围栏包住的有 {len(bad)} 个")
    return 0 if not bad else 1


def scan_file(path):
    t = open(path, encoding="utf-8").read()
    nf, nn = stat(t)
    rel = os.path.basename(path)
    print(f"{rel}  围栏内={nf}  正常段落={nn}")
    if nf:
        print(f"  <== 存在 {nf} 张图片被 ``` 围栏包住，不会渲染。拆围栏后再上传。")
        return 1
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        rc = scan_dir(".")
    elif args[0] == "--file" and len(args) > 1:
        rc = scan_file(args[1])
    else:
        rc = scan_dir(args[0])
    sys.exit(rc)
