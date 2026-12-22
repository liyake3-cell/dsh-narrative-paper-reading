# Narrative paper reading / 文献叙事化精读

A DeepSeek Harness plugin that contributes one skill: **`narrative-paper-reading`**. It turns one paper into a structured, narrative Chinese deep-read — 8–12 numbered sections, 4000–8000 characters — with the paper's own result figures embedded at the matching positions of the text and described panel by panel.

把一篇论文写成 **8–12 节、4000–8000 字**的中文深度精读笔记，并在正文对应位置嵌入论文自身的结果图（逐面板描述）。

## What it adds / 提供的技能

The skill enters the agent's skill catalog as `narrative-paper-reading`. Trigger it by naming it or by asking in plain language:

- "精读这篇文献" / "解读一下这篇论文" / "按 XX 风格写文献笔记"
- "带上文章里的结果图"

Accepted input: a local PDF path, a DOI, an arXiv id, or a web page. Output: a Markdown note whose figures sit next to the results they belong to.

## How it works / 工作机制

- The Host half registers a skill provider; the instruction body is read from `skill/SKILL.md` on every load, so editing that file takes effect without reinstalling.
- `skill/` is the skill's resource base: `references/style_guide.md` is the writing template, and `scripts/` holds the Python helpers the skill tells the agent to run.
- Nothing is sent anywhere. The plugin has no network code, no Configuration, and no dependencies outside Node's standard library.

## Bundled scripts / 附带脚本

| Script | Purpose | Needs |
|---|---|---|
| `scripts/extract_paper.py` | Split a PDF into full text plus main / extended / supplementary figures | Python + PyMuPDF (`pip install pymupdf`) |
| `scripts/make_b64_version.py` | Produce a base64-inlined copy of a note: PNG→JPEG, downsample oversize figures, verify image counts match | Python + Pillow (`pip install pillow`) |
| `scripts/check_fenced_images.py` | Report images trapped inside code fences, which renders as literal text | Python standard library only |

Install the two Python packages only when you actually run those scripts:

```sh
pip install pymupdf pillow
```

## Install / 安装

```sh
dsh plugin add dsh-narrative-paper-reading
```

Or in the app: **Plugins → Add plugin** and paste the repository URL.

After installing, the skill appears in the catalog; the row can be enabled or disabled like any plugin.

## Optional: writing to an IMA knowledge base / 可选的 IMA 知识库同步

The skill's last step can upload a finished note to an IMA knowledge base, but only when **you** have installed the IMA skill, issued IMA credentials at `~/.config/ima/{client_id,api_key}`, and supplied your own knowledge-base id. The plugin ships no knowledge-base id and never writes to anyone else's. Without that setup the step is skipped and the rest of the workflow is unaffected.

## Limits / 说明

- The workflow relies on publisher pages and figure CDNs being reachable from your machine; blocked or paywalled sources fall back per the skill's own instructions (web text only, or an institutional repository).
- Figure extraction from a PDF is heuristic. The skill requires visual verification of every figure and forbids delivering a truncated one, but the result depends on the PDF it is given.
- The scripts are invoked by the agent, not executed by the plugin itself.

## License / 许可

MIT
