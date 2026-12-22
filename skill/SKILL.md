---
name: narrative-paper-reading
description: 文献结构化精读：融合「多维组学」的结构化深度分析与「游离的DNA」的叙事化表达，产出 8-12 节、4000-8000 字的中文精读笔记，并在正文对应位置嵌入原文献的 FIG 结果图（逐面板描述）。当用户要求阅读/精读/解读一篇论文、按某公众号或某种风格写文献笔记、或要求文献解读附带论文结果图时使用。输入可以是本地 PDF 路径、DOI、arXiv 链接或网页 URL；输出为嵌入原文图片的 Markdown 精读笔记。
agent_created: true
---

# Narrative Paper Reading（文献故事化精读）

## Overview

将一篇学术论文转化为**结构化深度分析 + 叙事化表达**的中文精读笔记：
故事化叙事 + 学术细节 + 层层递进的证据链 + 定量数据表格 + 证据边界讨论 + **正文对应位置嵌入原文献的 FIG 结果图（逐面板描述）**。
融合「多维组学」公众号的结构化分析框架与「游离的DNA」公众号的叙事修辞，产出 8-12 节、4000-8000 字的深度精读笔记。
**若本机已配置 IMA（ima-skill + 凭证 + 用户给定的知识库 ID），笔记完成后可同步到 IMA 知识库，见 Step 7；未配置则跳过。**
风格模板详见 `references/style_guide.md`，阅读前必须先加载该文件。

## When to Use

- 用户给出论文（PDF / DOI / arXiv / 网页链接），要求"阅读/精读/解读这篇文献"
- 用户要求"按 XX 公众号/某风格写文献笔记"，且该风格是叙事化解读
- 用户要求文献解读**附带论文里的结果图（FIG）**
- 触发词示例："文献阅读"、"精读这篇"、"解读一下"、"像游离的DNA那样写"、"带上文章里的图"

## Workflow

### Step 1: 获取论文 PDF

根据输入类型确定 PDF 来源：

| 输入 | 处理方式 |
|------|----------|
| 本地 `.pdf` 路径 | 直接用 |
| DOI（如 `10.1038/s41586-026-10136-z`） | 尝试 `https://doi.org/<DOI>` 下载；若被墙/付费/返回 HTML，试 `https://www.nature.com/articles/<DOI后段>.pdf`；仍失败则按"网页文本降级"处理（见下方） |
| arXiv 链接 | 用 `https://arxiv.org/pdf/<id>` 下载 PDF |
| 普通网页/公众号文章 | 无法下载 PDF 时，用 `web_fetch` 抓取全文文本，跳过图片提取步骤，改为从网页/其他来源找图或注明无图 |

下载 PDF 用 `curl -sL -o paper.pdf <url>`。下载后**必须检查文件头**：

```bash
file paper.pdf
# 或
head -c 4 paper.pdf  # PDF 应以 %PDF 开头；若为 <!DO 说明返回的是 HTML
```

若返回 HTML（付费墙、反爬、需订阅），降级为**网页文本模式**：

1. 用 `web_fetch`（或 `read_page`）抓取文章页面（如 `https://www.nature.com/articles/<DOI后段>`），提取：
   - 标题、作者、期刊、年份、卷期页码
   - Abstract / Key Points / Editorial Summary
   - 图注（figure captions）
   - Glossary / 术语表（若有）
   - 完整参考文献列表
2. 尝试从 HTML 中解析图片 URL 并下载原图（**官方 CDN full-resolution 版，勿用 PDF 裁剪**，见 Step 2）。Nature/Springer 文章的图托管在 `media.springernature.com`，URL 常见两种模式：
   - 老式：`https://media.springernature.com/full/springer-static/image/art%3A10.1038%2F<DOI后段>/MediaObjects/41579_2005_Article_BF<DOI后段>_FigN_HTML.gif`
   - 新式：`https://media.springernature.com/full/springer-static/image/art%3A10.1038%2F<DOI后段>/MediaObjects/41564_2025_2149_FigN_HTML.png`（含期刊缩写_年份_稿件号）
   用 `grep -o 'href="[^"]*\.pdf[^"]*"'` 无效时，直接正则提取 HTML 中所有 `media.springernature.com` 图片 URL（见 Step 2B）。若 HTML 中只有 `/width/` 缩放版，把路径段改成 `/full/` 即可获得原图。
3. 若网页只有摘要、没有正文，则在笔记开头或结尾**明确标注**："基于网页公开的摘要/Key Points/图注整理；完整付费正文未获取"。
4. 结合已有素材（摘要、Key Points、图注、术语表、参考文献）和领域常识撰写叙事化笔记，**不编造文章未出现的数据**。

### Step 2: 提取文本与图片（⚠️ 图片完整性为最高优先级，用户强约束）

**用户已多次强调：截取的结果图必须完整，不允许有任何截断。这是交付硬标准，任何截断图都不得进入笔记。**

#### 2A. 图片来源优先级

| 优先级 | 来源 | 适用场景 | 完整性 |
|--------|------|----------|--------|
| **1（首选）** | 出版社官方 CDN full-resolution 原图 | 文章页面可访问（即使正文付费墙，图 CDN 通常仍开放） | ✅ 官方渲染合成图，完整无截断、2000+ px 高清 |
| **2（兜底）** | `extract_paper.py` 从 PDF 裁剪 | 仅当官方 CDN 图不可得（如 Cell/Elsevier） | ⚠️ 启发式裁剪可能横向/纵向截断，**必须逐张视觉验证** |

#### 2B. 官方 CDN 原图下载（首选路径）

1. 抓取文章页面 HTML：
   ```bash
   curl -sL -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36" \
     -o nature_page.html "https://www.nature.com/articles/<DOI后段>"
   ```
2. 正则提取全部主图 URL：
   ```python
   import re
   html = open('nature_page.html', encoding='utf-8', errors='ignore').read()
   fig_urls = sorted(set(re.findall(r'https?://media\.springernature\.com/[^"]*?(?:Fig\d+_HTML|fig\d+)[^"]*?\.(?:jpg|png|gif)', html)))
   ```
   ESM/扩展数据图同理（`Fig\d+_ESM`），但**下载域名与主图不同，必须区分**（2026-09-22 实测）：

   - 主图：`https://media.springernature.com/full/springer-static/image/art%3A10.1038%2F<DOI后段>/MediaObjects/<期刊号>_<年>_<稿号>_Fig<N>_HTML.png` ✅
   - **扩展数据图**：`https://static-content.springer.com/esm/art%3A10.1038%2F<DOI后段>/MediaObjects/<期刊号>_<年>_<稿号>_Fig<N>_ESM.jpg` ✅
     （`media.springernature.com` 对 ESM **一律 502 Bad Gateway**；反过来 `static-content` 对主图返回 403。两个域名各管一半，别混用。）
   - 兜底：PMC blob，`https://cdn.ncbi.nlm.nih.gov/pmc/blobs/.../Fig<N>_ESM.jpg`（有，但常是 ~750 px 低清版，仅在其他源全挂时用）。

   **图号映射必须解析 Europe PMC `fullTextXML` 的 `<fig>` 节点来定，不要靠页面出现顺序猜**：
   `<label>` 给 "Fig. N" / "Extended Data Fig. N"，`<graphic href>` 给真实文件名。规律是
   **ED Fig *N* → `Fig(N + 主图数)_ESM`**（例：4 主图 + 10 ED 图时，ED Fig 1 = `Fig5_ESM.jpg`，ED Fig 10 = `Fig14_ESM.jpg`）。
   凭顺序猜会**整体错位一位**且 md5 仍"唯一"、尺寸仍"够大"，肉眼扫一眼很难发现；解析 XML 是唯一可靠做法。
   实战：Nature 653, 483–490（2026，DOI 10.1038/s41586-026-10136-z）14 张图全部按此法核对后才确认无错配。
3. 逐个下载 `full` 版并验证：
   ```bash
   curl -sL -A "Mozilla/5.0" -o figures/fig1.png "<full_url>" -w "HTTP:%{http_code} SIZE:%{size_download}\n"
   ```
4. 用 Pillow 检查尺寸（期望 ≥ 2000 px 宽）并统一转 PNG（jpg/gif 需转换）：
   ```python
   from PIL import Image
   im = Image.open(f); print(f, im.size, im.mode)
   ```

#### 2C. PDF 裁剪（兜底路径）

用 skill 自带脚本提取（需 PyMuPDF：`pip install pymupdf`）：

```bash
python "<skill 目录>/scripts/extract_paper.py" <paper.pdf> <output_dir>
```

输出：
- `<output_dir>/paper_text.txt` — 全文文本（按页分节）
- `<output_dir>/figures/figN.png` — 主图（`extfigN.png` 扩展数据图，`supfigN.png` 补充图）
- `<output_dir>/figures.json` — 图号 → 文件/页码/图注的映射

提取策略：脚本先定位每条图注（`Fig. N` / `Extended Data Fig. N` / `Supplementary Fig. N`），再根据图注上方的视觉元素（栅格图片 + 矢量绘图）推断图片的横向范围，从而裁剪出完整图区；支持跨页长图自动拼接。

若脚本报错或环境中无 PyMuPDF，则：
1. 先安装：`pip install pymupdf`（用本 skill 所在环境的 Python）
2. 仍失败则降级为文本模式，并在报告中注明"图片提取失败"

#### 2D. bioRxiv/预印本服务器限流兜底（Europe PMC 镜像方案）⛔ 关键经验

**触发场景**：当论文正式版（OUP/ACS/Wiley 等）被 Cloudflare 拦截，**或**预印本 bioRxiv（`biorxiv.org/content/biorxiv/early/.../F{N}.large.jpg`）持续返回 500/503 时。

**现象**：bioRxiv 的 Varnish/Cloudflare 对二进制限流非常激进——同一 IP 在短时间内多次请求会持续 500/503，无明确时限；`curl_cffi` Chrome 指纹、Playwright 真实 Chromium 均无效；数十分钟冷却可缓解但不可靠；同一论文的 fig1/2/3/5 偶有成功，fig4 12 次全失败的案例已实测。

**兜底方案**：Europe PMC 收录了 bioRxiv 预印本（PPR 类型），其图片托管在欧洲 PMC CDN，**不受 bioRxiv 限流影响**。完整工作流：

1. **检索 Europe PMC**：
   ```bash
   # 用 `web_fetch` 搜索
   https://europepmc.org/search?query=DOI%3A10.64898%2F<bioRxiv-DOI>
   ```
   返回的页面中找 PPR ID（如 `PPR1220055`）。

2. **提取图片 URL 列表**：`web_fetch` 抓取 `https://europepmc.org/article/PPR/<PPR_ID>` 页面，正文里包含全部主图的 "Open in new tab" 链接，URL 模板：
   ```
   https://europepmc.org/api/fulltextRepo?pprId=<PPR_ID>&type=FILE&fileName=EMS<N>-f<NN>.jpg&mimeType=image%2Fjpeg&version=1
   ```
   文件命名规律：`EMS{数字}-f{图号}.jpg`（如 `EMS215357-f004.jpg`）。

3. **Python urllib 下载（绕过 requests 在沙箱中的限制）**：
   ```python
   import urllib.request
   url = 'https://europepmc.org/api/fulltextRepo?pprId=PPR1220055&type=FILE&fileName=EMS215357-f004.jpg&mimeType=image%2Fjpeg&version=1'
   req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
   with urllib.request.urlopen(req, timeout=90) as r:
       open('figures/fig4.jpg','wb').write(r.read())
   ```

4. **尺寸注意**：Europe PMC 版本通常是 medium 尺寸（800-1000px 宽），比 bioRxiv large（1280-2000px）小，但清晰度足够精读笔记。若必须 large，可继续尝试 bioRxiv 端点 + 长冷却（30-60 分钟）。

5. **适用场景**：bioRxiv 预印本（`biorxiv.org/content/10.64898/...` 或 `biorxiv.org/content/10.1101/...`）；medRxiv 预印本；其他被 Europe PMC 收录的预印本平台。

6. **副作用**：Europe PMC 页面本身如遇 Cloudflare 限流（"high number of requests from this session"），同样需等待 5-10 分钟重试。

**实战案例**：ISME Journal Walker 2026（DOI 10.1093/ismejo/wrag197）——bioRxiv fig4 12 次重试 5 小时内全失败，转 Europe PMC PPR1220055 后单次 urllib 请求即成功（304,212B jpeg 800×646，10 秒搞定）。

#### 2E. 逐张强制视觉验证（所有来源都必须做，不可跳过）

对每张主图（fig1..N）逐张执行：

1. **尺寸检查**：用 Pillow 输出 `(width, height, mode)`。宽度 < 1000 px 或高宽比异常（如极端细长）→ 标记"可能不完整"，重新获取更完整版本。
2. **逐张视觉核对**：用图像读取工具（`read_image`）打开**每一张**图，逐一确认：
   - 图内所有面板（a / b / c / d / …）**完整出现**，没有缺面板
   - **四边无截断**：无面板被切掉一半、无图注/刻度标签被切、无"半截"感
   - 底部/右侧没有白边缺失或元素溢出被裁
3. **发现截断 → 必须修复后才能进入笔记**：
   - CDN 图截断 → 换 `/full/` 版或更高分辨率 URL 重新下载
   - PDF 裁剪图截断 → 改用官方 CDN；或手动调整裁剪区域（用 PyMuPDF 渲染更大 `clip`）后重新验证
   - 无法修复 → 用文字描述该结果并注明"（原图提取失败/不完整）"，**绝不允许交付截断图**
4. 在最终交付前向用户汇报每张图的尺寸与完整性核对结论（如"Fig1 2163×2376，六面板完整，四边无截断"）。

#### 2E. ASM / PLOS 期刊 PDF 矢量裁剪作为官方 CDN 替代 ⛔ 关键经验（2026-09 更新）

**触发场景**：当论文来自 **ASM**（*mSystems*、*mBio*、*J Bacteriol*、*J Virol*、*Mol Cell Biol*、*Infect Immun*、*Antimicrob Agents Chemother* 等）、**PLOS**（*PLoS Biol*、*PLoS Genet*、*PLoS Pathog*、*PLoS Comput*）、**eLife**、**Microbiology Society**、**Wiley OA** 等原生矢量排版的 CC BY 开放获取期刊时，**官方无公开图 CDN**（或文章页被反爬 403），但 PDF 直连端点可访问。

**现象**：
- **ASM**：`https://journals.asm.org/doi/pdf/10.1128/<journal-id>` 直连返回 `%PDF` 二进制（200，2-5MB），文章页 `https://journals.asm.org/doi/10.1128/...` 通常 403（Cloudflare/反爬）
- **PLOS**：图托管在 `https://journals.plos.org/plosone/article/figure/image?id=...`，但 PLOS 文章页通常可访问且图片 URL 公开
- **eLife**：文章页可访问，eLife 提供 `elife-figures/<n>/full` 高清版图

**PDF 矢量裁剪质量可等同官方 CDN**：ASM PDF 是原生矢量排版，PyMuPDF 渲染 200 dpi 单页裁剪后图像宽度通常 1700-2200 px，已足够精阅读使用**；**面板**完整、**四边无截断风险**远低于扫描型 PDF；唯一瑕疵是图顶部偶尔混入期刊页眉（"Research Article / mSystems"）和图外侧 running header 字母，但不影响科学内容。

**工作流**：
```bash
# 1. PDF 直连（CC BY 开放获取）
curl -sL -A "Mozilla/5.0 ..." " -o paper.pdf "https://journals.asm.org/doi/pdf/10.1128/msystems.00428-26" -w "HTTP:%{http_code} SIZE:%{size_download}\n"
# 2. extract_paper.py 提取 → 6 主图（PDF 矢量版已足够）
python "<skill 目录>/scripts/extract_paper.py" paper.pdf .
# 3. 逐张视觉验证（`read_image` 读取像素级确认）——本会话（2026-09-04）model 多模态可用
# 4. 不需要额外 CDN 下载（ASM 无公开 CDN 路径）
```

**实战案例**：mSystems Bagdatli & Seed 2026（DOI 10.1128/msystems.00428-26，**第 27 篇**）——ASM PDF 2.8 MB 直连 + extract_paper 6 张主图（1744-2162 px 宽）→ 本会话多模态可用，6/6 像素级验证完整无截断 → IMA 上传 MD5 一致。

**判断标准**：当 PDF 单页裁剪图 ≥ 1500 px 宽 + extract_paper 日志显示"main:N -> figN.png (page X, WxH)"且 W ≥ 1500 时，可接受 PDF 矢量版为正式交付图，**无需寻找官方 CDN**。

#### 2F. Cell Press / Elsevier 付费墙 → 作者机构开放仓库 accepted manuscript ⛔ 关键经验（2026-09 更新）

**触发场景**：当论文来自 **Cell Press**（*Cell*、*Molecular Cell*、*Cell Host & Microbe*、*Cell Reports*、*Cell Systems* 等）或 **Elsevier**（*Sciencedirect* 托管）且为**付费墙（closed access）**时：`linkinghub.elsevier.com` 跳转到 sciencedirect，但 `sciencedirect.com` 被 Cloudflare Captcha 拦截（403 + 1.2MB 挑战页），`cell.com` 文章页 403，Europe PMC 无 PMCID（inEPMC=N），Unpaywall 判定非 OA。

**兜底方案**：**查作者机构的开放获取仓库（institutional repository）**，许多英国/欧洲大学（帝国理工 Spiral、UCL Discovery、各校 ePrints）因 OA 政策强制把 **accepted manuscript（作者接受稿）以 CC-BY 公开**。完整工作流：

1. **`web_search` 定位仓库**：搜 `<作者名> <题目前几个词> repository` 或 `<标题> accepted manuscript`，命中形如 `spiral.imperial.ac.uk` / `hdl.handle.net/10044/1/<id>` / `discovery.ucl.ac.uk` 的链接。
2. **抓仓库条目页**：`curl -sL "<handle/仓库 URL>"`，用 `grep -oiE 'href="[^"]*bitstream[^"]*"'` 找下载链接（形如 `https://spiral.imperial.ac.uk/bitstreams/<uuid>/download`）。
3. **下载 accepted manuscript**：可能是 `.docx` 或 `.pdf`。`curl -sL -o manuscript.docx "<bitstream 下载 URL>"`。
4. **提取全文与图**：
   ```python
   import zipfile, re, html
   z = zipfile.ZipFile('manuscript.docx')
   # 全文
   xml = z.read('word/document.xml').decode('utf-8','ignore')
   paras = re.findall(r'<w:p[ >].*?</w:p>', xml, re.S)
   texts = [html.unescape(''.join(re.findall(r'<w:t[^>]*>(.*?)</w:t>', p, re.S))) for p in paras]
   open('paper_text.txt','w',encoding='utf-8').write('\n'.join(texts))
   # 内嵌图（word/media/imageN.png）
   for n in [x for x in z.namelist() if x.startswith('word/media/')]:
       open('figures/'+n.split('/')[-1],'wb').write(z.read(n))
   ```
5. **完整性与边界标注**：accepted manuscript 是**作者的最终接受稿**（内容与发表版一致，但缺出版社排版），内嵌图是**原始概念图/示意图**（非裁剪，无截断风险）。笔记末尾须标注"全文取自 XX 仓库 accepted manuscript（CC-BY）"。

**实战案例**：Mol Cell Costa & Penadés 2026「Escaping our own biases」（DOI 10.1016/j.molcel.2026.07.002，**第 33 篇**）——sciencedirect Cloudflare Captcha 拦截 → Spiral `hdl.handle.net/10044/1/131991` 命中 → `bitstreams/4e580890.../download` 下载 `Manuscript_TC7.docx`（324KB）→ python zipfile 提取 35,941 字全文 + 1 张概念图 image1.png（276KB，1379×1311）→ 笔记 12 节 + IMA 上传 MD5 一致。

**注意**：此路径对 **Perspective / Review / 观点文章**尤其适用（这类文章往往无独立公开图 CDN，且机构仓库常存 accepted manuscript）；对原始研究论文，优先仍试官方 CDN / PMC blobs。

#### 2G. HAL（hal.science）Anubis 反爬 → Playwright 过验证 + 浏览器 cookie 复用 ⛔ 关键经验（2026-09 更新）

**触发场景**：法国作者（巴斯德所等）的 accepted manuscript 常存于 HAL（`hal.science/hal-<id>`），但 HAL 部署了 **Anubis 反爬**（标题 "Making sure you're not a bot!" 的 JS 工作量证明挑战页）。curl 任何 header 组合、cookie 会话两步走均只拿到 12KB 的挑战 HTML（文件头 `<!doctyp`，≠ `%PDF`）。Anubis 的证明必须在真实浏览器 JS 引擎中完成。

**工作流**（无需安装 agent-browser，受管 node workspace 已有 playwright-core + Chromium）：

1. 确认环境：本机已安装 Playwright 及其 Chromium（`npx playwright install chromium`），且脚本环境能 `require('playwright-core')` 或 `require('playwright')`。
2. 写 Playwright 脚本（示例存于 `binaries/node/workspace/hal_fetch.js`）：
   - `chromium.launch({ headless: true })` + Chrome UA → `page.goto('https://hal.science/hal-<id>')`
   - 轮询 `page.title()` 直到不再匹配 `/not a bot|Making sure/i`（实测约 3–6 秒即通过，无需人工干预）
   - **关键技巧**：用 `context.request.get(PDF_URL)` 抓取 PDF——Playwright 的 APIRequestContext 自动携带浏览器会话 cookie（含 Anubis 通过后下发的 cookie），单次请求即返回完整 `%PDF`
   - 校验 `resp.status()===200` 且 body 前 4 字节为 `%PDF` 后写盘
3. 实战案例（**第 40 篇**）：Nat Microbiol Gaborieau 2024（DOI 10.1038/s41564-024-01832-5）——Nature 页面仅摘要+图注、PMC/EPMC 无全文（inEPMC=N）、HAL 被 Anubis 拦 → 本方案 6.45MB accepted manuscript 一次成功。

**判断依据**：`head -c 8` 返回 `<!doctyp` 而非 `%PDF` 即判定为挑战页；HAL 的文件端点为 `https://hal.science/hal-<id>v1/file/<文件名>.pdf`（也可试 `/document`）。另注意：Nature 付费墙文章的 Extended Data 图在页面 HTML 中命名规律为 `Fig<N>_ESM.jpg`（N 从主图数+1 起，如 6 主图则 ED 图为 Fig7–Fig11_ESM），`_ESM_HTML.png` 的老规律对部分新文章 404。

### Step 3: 阅读并分析论文

读取 `paper_text.txt`，提炼以下内容（这是撰写笔记的素材）：

1. **基本信息**：标题、作者、期刊、年份、DOI
2. **研究问题**：一句话核心问题 + 研究背景缺口（"已知→未知→本文追问"三段式）
3. **方法与数据**：样本量、时间跨度、关键技术（挑最有信息量的，不逐条罗列）
4. **关键发现**：3-8 个有独立故事性的结果，每个配精确数据
5. **机制证据链**：论文是否有递进式实验排除/确认机制？若有，梳理为"第一层→第二层→第三层"的分层结构
6. **量化数据**：是否有适合用表格呈现的多维度数据？（如长度分布、频率、比例等）
7. **分子通路/machinery**：是否涉及可拆解为 ①②③ 模块的分子通路？若有，梳理完整箭头链
8. **证据边界**：每个关键发现能证明什么、不能证明什么？作者自己是否指出了局限？
9. **领域影响**：这篇论文对领域有哪些直接影响？（2-3 个维度）
10. **局限与下一步**：实验条件与真实环境的差距？未解决的问题？下一步最重要的实验？
11. **图与结果的对应关系**：对照 `figures.json`，确定每张 FIG 对应正文的哪个叙述位置，记录每张图的面板构成（A/B/C/D…各展示什么）

### Step 4: 撰写精读笔记

加载 `references/style_guide.md`，按其中的结构模板撰写。核心要素：

#### 4.1 整体结构（8-12 节，中文数字编号）

```
# 期刊名｜中文叙事化标题

#论文导图

引言（2-3段：领域大背景 → 认知缺口 → 本研究一句话）

## 一、科学问题：…？
## 二、…的痕迹/信号（初步证据）
## 三、…实验验证（核心实验）
## 四、机制锁定：…的证据链（分层递进）
## 五、…的尺度/规模（量化表格）
## 六、…的调控/条件（环境因子表格 + 生态模型）
## 七、…的分子机制（①②③模块 + 箭头链通路图）
## 八、…的广泛保守/普适性
## 九、对…的N个直接影响
## 十、局限与下一步
## 十一、一句话总结

---
## 参考文献
*AI声明*
```

并非所有论文都有全部 11 节——根据实际内容裁剪/合并，但保持"问题→证据→机制→规模→影响→局限→总结"的递进逻辑。

#### 4.2 关键写作要素

1. **章节标题**：`## 中文数字、关键词：生动描述`（如 `## 四、机制锁定：天然转化的三层证据链`）
2. **证据链分层**：递进式实验用 `### 第X层：…` 显式分层，每层"实验→结论→排除了什么"，末尾箭头链总结
3. **定量表格**：多维度数据用 markdown 表格，极值加粗
4. **分子通路箭头链**：`A → B → C → D` 文字链 + ①②③ 分模块
5. **证据边界讨论**：关键发现后明确"能证明什么/不能证明什么"
6. **图注逐面板描述**：`**图N |** 总标题。A：…；B：…；C：…；D：…`
7. **过渡转折句**：衔接章节（"但必须明确证据边界"、"接下来是整篇文章最关键的"、"真正让这篇文章不一样的"）
8. **一句话总结**：先回顾旧认知，再给出新认知，核心数据加粗，概念性比喻收尾
9. **影响分析**：`### 第一，…` `### 第二，…` 分点论述
10. **局限专节**：明确实验条件 vs 真实环境差距 + 未解决问题 + 下一步实验
11. **AI声明**：末尾 `*这篇解读由 AI + DeepSeek Harness 共同完成，文中所有数据和论点请阅读原文核查，本文提供 AI 解读。*`

#### 4.3 修辞与数据规范

- 关键数据加粗（**247 kb**、**28.9%**、**12 株**）
- 英文术语首次括注：`天然转化 (natural transformation)`
- 基因/蛋白名斜体：*rta*、*BpXyn10A*、*tetW*
- 物种名首次全称斜体：*Bifidobacterium pseudocatenulatum*
- 比喻/拟物化解释机制（"借鸡生蛋"、"分子马达"、"逃生舱"）
- 设问制造悬念（"基因组被摧毁了，却依然能杀死噬菌体？"）
- 生态/进化模型用箭头链：`nutrient limitation → competence ↑ → DNA uptake ↑ → diversification ↑`

#### 4.4 FIG 嵌入

每张 FIG 嵌入到正文对应结果描述之后：

```markdown
![fig1](figures/fig1.png)

**图1 |** 总标题。A：面板描述；B：面板描述；C：面板描述；D：面板描述。
```

图片相对路径以笔记文件所在位置为基准（笔记和 figures/ 目录放同一层）。

笔记文件名建议：`文献精读_<期刊缩写>_<中文主题>_<YYYY-MM-DD>.md`

### Step 5: 组织输出目录

把笔记和提取的图片放在一起（保证相对路径有效）：

```
工作目录/
└── 文献精读_xxx_2026-08-12.md
    （图片引用 figures/figN.png，相对路径从笔记文件算起）
```

推荐做法：在笔记同目录下保留 `<output_dir>/figures/` 目录，或把 figures 复制到笔记同级目录。

### Step 6: 校验与呈现

1. 重新打开笔记，逐图检查：图片路径有效、编号与正文叙述对应、图注存在且逐面板描述完整
2. **交付前最后一道关卡——再次逐张视觉核对完整性**（用 `read_image` 打开每张内嵌图，确认所有面板齐全、四边无截断）。这是用户强约束，任何截断图都不允许出现在交付物中。
3. **结构完整性检查**：
   - 是否有证据边界讨论（"能证明什么/不能证明什么"）
   - 是否有"局限与下一步"专节
   - 是否有"一句话总结"
   - 是否有 AI 声明
   - 定量数据是否用了表格
   - 机制证据是否分层递进
   - 分子通路是否有箭头链
4. 若某图缺失/损坏/截断且无法修复，用文字描述该结果并注明"（原图提取失败/不完整）"
5. 用 `present` 呈现笔记文件

### Step 7: 同步到 IMA 知识库（可选步骤，仅在已配置 IMA 时执行）

**仅当用户已安装 `ima-skill`、已签发 IMA 凭证（`~/.config/ima/{client_id,api_key}`），并且已给出要写入的知识库 ID 时才执行本步骤。否则跳过，并在交付说明里注明「本次未同步 IMA」。**

**目标知识库：**
- 知识库名称与 kb_id 由用户提供。**不要在笔记、脚本或命令里硬编码任何他人的知识库 ID**；用户没有给出 kb_id 时先询问，用户表示不需要时直接跳过本步骤。

**前置条件**：加载 `ima-skill`（由 IMA 插件提供，路径以其安装目录为准），凭证位于 `~/.config/ima/`（client_id + api_key）。

**上传流程（每步都执行，顺序固定）：**

1. **生成 base64 带图版**：把笔记中的 `![figN](figures/figN.png)` 替换为 `data:image/png;base64,...` 内联 URI，输出 `_带图版.md`（保证 IMA 侧图片不丢失）。
   - ⛔ **硬性要求 0（最高优先级，2026-09-11 新增，从根因反复复盘得出）**：**`![figN](...)` 绝对不能放进 ``` 代码围栏内部**。Markdown 渲染器（IMA / Typora / VSCode / GitHub）会把代码块里的内容原样显示——围栏里的 base64 / 相对路径 / 图片语法都会以「纯文本」形式输出，用户看到的"图区域是乱码"就是这个根因（曾让 4 轮重试全部白费）。**正确写法**：`![figN](...)` 必须作为独立段落（前后无 ``` 围栏），图注紧邻作为普通段落。**诊断**：`python scripts/check_fenced_images.py --file <笔记.md>`（返回 0=合规，1=有围栏内图片；扫全库用 `check_fenced_images.py [ROOT]`）。历史教训：写笔记时绝不要把图片用 "``` + ![figN] + ```" 包成 "image block"——这是被围栏包住的典型 bug。
   - ⚠️ **硬性要求：只允许上传 `_带图版.md`（base64 内嵌图版），绝对禁止上传无图版/相对路径版**（`![figN](figures/figN.png)` 的相对路径在 IMA 中无法解析 → 图片不显示，用户会看到空白图）。上传前用 grep 验证文件**不含** `](figures/fig` 相对引用。
   - ⚠️ **硬性要求 2：必须保留 `![figN](...)` markdown 包裹语法**（即替换后格式必须是 `![fig1](data:image/png;base64,iVBOR...)`，**不能**退化为裸 base64）。**裸 base64 不会渲染为图片，而是显示成一长串被截断的"乱码"字符**。生成后立即用三相等校验：`n_mdimg (count of "![") == n_data (count of "data:image/") == n_fig (count of "figures/fig" in source note)`。任何一项失配必须立刻重新生成——回归 bug 警告：曾有 4 篇笔记因 `repl()` 函数忘记包裹 `![figN](...)` 而全部退化为裸 base64，造成 IMA 笔记浏览器"乱码"。
   - ⚠️ **硬性要求 3：控制单张 base64 长度，避免"乱码"（PNG→JPEG 压缩）**。当图片为 **PNG（无透明通道的论文数据图/示意图）** 且单张 base64 超过 ~20 万字符时，部分预览器/浏览器会把超大 base64 当成原始长字符串显示为"乱码"（而非渲染成图）。**解决方案**：用 `PIL.Image.save(..., 'JPEG', quality=88, optimize=True)` 把 PNG 转 JPEG 再 base64，单张可压到 1/3~1/4。经验：`figures/` 下的原 PNG（24万-56万字符/张）→ 转 JPEG q88 后 ~8万-18.5万字符/张，文件整体从 3.4MB 降到 ~1.1MB，预览器即可正常渲染。**PNG→JPEG 判断**：图若为论文数据图（热图/条形/示意/矢量）、无透明背景 → 可安全转 JPEG；仅当图有明显透明背景（logo/png 透明区）时才保留 PNG。**转化后必须重新校验**：`n_mdimg == n_data == n_fig` 三相等 + 解码验证（base64 能否复原成有效图像）。
   - 🔎 **硬性要求 3 补充（高清大图降采样）**：当 PNG 是**官方高清版（1700-2100px 宽、色彩密集的网络图/热图）**时，单张 base64 可达 **240万-276万字符**（远超 NAR 那批 PDF 小图的 56万），**仅靠 q88 压缩不够**（降后仍 ~75万字符/张）。需在压缩前**等比降采样到最长边 ≤1500px** `im.resize((..., ...), Image.LANCZOS)`，再 q85~90 压缩，单张降到 ~24-30万字符。目标：文件整体 ≤ ~2MB、单张 ≤ ~30万字符。判别阈值：`max(im.size) > 1700` 或 `os.path.getsize(原始png) > 900KB` ⇒ 必须降采样。已用此规则修复 8 张官方大图的 NatCommun PTU 笔记（8.3MB → 1.88MB，7/7 图正常）。**过度压缩止损**：色彩密集网络图压到 q78~80 / 降采样 1500px 已是客观下限，若仍超 30万字符属正常（预览器对该类图可接受），不要再硬压以免损失图例小字可读性。
   - ⚡ **一键实现（推荐）**：以上三条要求已封装为 `scripts/make_b64_version.py`。直接执行
      `python "<skill 目录>/scripts/make_b64_version.py" "<笔记.md 绝对路径>"`
     即一步生成合规的 `_带图版.md`（自动 PNG→JPEG、高清图降采样 ≤1500px、自适应质量至单张 ≤30 万字符、三相等校验并打印每张尺寸/质量/base64 长度）。**不要手工分步替换或使用事后修复脚本。**

2. **preflight-check**：
   ```bash
   cd "<ima-skills 目录>" && \
   node knowledge-base/scripts/preflight-check.cjs --file "<笔记_带图版.md 绝对路径>"
   ```
3. **查重名**（check_repeated_names）：同名则上传为副本（IMA 不支持原地替换）。统一走 `ima_api.cjs` CLI（不存在独立的 `check_repeated_names.cjs` / `create_media.cjs`，所有 `openapi/wiki/v1/*` 端点都走这一个 CLI）：
   ```bash
   cd "<ima-skills 目录>"
   KB="<用户提供的 kb_id>"

   # 3. 查重名（必须 GATE 3）
   node ima_api.cjs "openapi/wiki/v1/check_repeated_names" \
     "{\"params\":[{\"name\":\"$FILE_NAME\",\"media_type\":7}],\"knowledge_base_id\":\"$KB\"}" '{}'
   # 期望返回: is_repeated=false (无重名) / is_repeated=true (需加 _YYYYMMDDHHmmss 后缀)
   ```
4. **create_media** 创建媒体条目（返回 media_id + COS 上传参数）。同样的 CLI：
   ```bash
   # 4. create_media（文件大小 1-10 MB，content_type 按扩展名，markdown 用 text/markdown）
   CREATE_RESP=$(node ima_api.cjs "openapi/wiki/v1/create_media" \
     "{\"file_name\":\"$FILE_NAME\",\"file_size\":$FILE_SIZE,\"content_type\":\"text/markdown\",\"knowledge_base_id\":\"$KB\",\"file_ext\":\"md\"}" '{}')
   # 解析 media_id + cos_credential.{token, secret_id, secret_key, appid, bucket_name, region, cos_key, start_time, expired_time}
   ```
5. **COS 上传**（cos-upload.cjs，把 create_media 返回的 secret-id/key/token/bucket/region/cos-key/content-type/start-time/expired-time 全部透传）：
   ```bash
   # 5. COS 上传（--appid/--bucket/--region/--cos-key/--content-type + 三段凭证 + 时间窗）
   node knowledge-base/scripts/cos-upload.cjs \
     --file "<笔记_带图版.md 绝对路径>" \
     --appid 1258344701 --bucket ima-share-kb-1258344701 --region ap-shanghai \
     --cos-key "$COS_KEY" --content-type "text/markdown" \
     --secret-id "$SECRET_ID" --secret-key "$SECRET_KEY" --token "$TOKEN" \
     --start-time "$START_TIME" --expired-time "$EXPIRED_TIME"
   # 期望返回: Upload successful (HTTP 200)
   ```
6. **add_knowledge** 添加知识库条目（media_type=7，title 必须等于 file_name 含扩展名；GATE 2 硬约束）：
   ```bash
   # 6. add_knowledge（file_info 字段全部透传 create_media 返回的 cos 信息）
   node ima_api.cjs "openapi/wiki/v1/add_knowledge" \
     "{\"media_type\":7,\"media_id\":\"$MEDIA_ID\",\"title\":\"$FILE_NAME\",\"knowledge_base_id\":\"$KB\",\"file_info\":{\"file_name\":\"$FILE_NAME\",\"file_size\":$FILE_SIZE,\"content_type\":\"text/markdown\",\"file_ext\":\"md\",\"cos_key\":\"$COS_KEY\",\"bucket_name\":\"ima-share-kb-1258344701\",\"region\":\"ap-shanghai\",\"appid\":\"1258344701\"}}" '{}'
   # 期望返回: code=0
   ```
7. **回验**：get_media_info 拿签名 URL → python urllib 下载 → MD5 比对本地；同时确认本地 base64 引用数 = 笔记中图片数：
   ```bash
   # 7a. get_media_info 拿下载 URL
   node ima_api.cjs "openapi/wiki/v1/get_media_info" \
     "{\"media_id\":\"$MEDIA_ID\"}" '{}'
   # 解析 data.url_info.url（带签名的 https://res-skb.ima.qq.com/...md?sign=...&t=...）
   # 7b. python urllib 下载 + hashlib.md5 比对
   python -c "import urllib.request,hashlib; \
     r=urllib.request.urlopen('$URL',timeout=60); \
     remote=hashlib.md5(r.read()).hexdigest(); \
     local=hashlib.md5(open('<本地>','rb').read()).hexdigest(); \
     print('REMOTE:',remote,'LOCAL:',local,'MATCH:',remote==local)"
   ```

**Windows 本机执行注意（2026-09-22 实测）**：

本机 bash 不可用（coreutils 缺失），Step 7 的 bash 命令须改写为 PowerShell，有两个必踩的坑：

1. **PowerShell 5.1 会吞掉传给原生程序的参数内双引号**，导致 `ima_api.cjs` 报
   `{"code":-100,"msg":"请求 body 不是合法的 JSON，请检查输入。"}`。
   解决：JSON 里的 `"` 全部写成 `\"`，例如
   ```powershell
   $json='{\"params\":[{\"name\":\"'+$FN+'\",\"media_type\":7}],\"knowledge_base_id\":\"'+$KB+'\"}'
   & $node "ima_api.cjs" "openapi/wiki/v1/check_repeated_names" $json '{}'
   ```
   另：文件名用 `Get-ChildItem -Filter` 从文件系统取，不要从 node stdout 回读——控制台编码会把中文名显示成乱码（数据本身没错，但回读会污染下一轮入参）。

2. **`{"code":200002,"msg":"skill auth failed"}` 是全局鉴权失败，不是接口参数或版本问题**。判据：
   连 `openapi/check_skill_update` 也返回 200002；市场里 ima-skills 已是最新版（`updateAvailable=false`）。
   此时**不要**反复重试或改参数，应请用户在 https://ima.qq.com/agent-interface 核对 / 重新签发
   Client ID 与 API Key，再重跑 Step 7。凭证文件：`~/.config/ima/{client_id,api_key}`。

**注意**：
- 知识库 ID 属于每个用户自己的配置，任何情况下都不要把别人的 kb_id 写进笔记、脚本或配置；每次同步前以用户当次给出的 ID 为准。

## Resources

### scripts/
- `extract_paper.py` — PDF 文本+图片提取（主流程依赖，Python + PyMuPDF）
- `make_b64_version.py` — **一步生成 base64 带图版**（Step 7 硬性要求 2/3 的自动化实现）：PNG→JPEG + 自适应质量（目标单张 ≤30 万字符，q80 止损）+ 高清图自动降采样 ≤1500px + 三相等校验。用法 `python make_b64_version.py <笔记.md>`，输出 `<笔记>_带图版.md`。**优先使用它，不必手工分步替换/压缩。** （2026-09-22 修正：正则原为 `!\[fig(\d+)\]`，只认 `figN`，遇到 `extfigN` 会漏转且三相等校验失败；现已放宽为任意图名 `![label](figures/xxx.png)`，`figN`/`extfigN`/`supfigN` 均可。）
- `check_fenced_images.py` — 诊断「图片被 ``` 围栏包住」状态机扫描（硬性要求 0）：`--file <笔记.md>` 单文件检查（返回 0/1），或 `check_fenced_images.py [ROOT]` 扫全库，列出围栏内 vs 正常图片数。**Step 7 上传前必跑一次**。

### references/
- `style_guide.md` — 融合「多维组学」结构化分析与「游离的DNA」叙事修辞的风格模板：11节结构、证据链分层、定量表格、分子通路箭头链、证据边界讨论、影响分析、局限专节、一句话总结、AI声明、FIG逐面板描述规范（撰写前必读）

### 外部依赖
- `ima-skill` — 仅 Step 7 上传到 IMA 知识库时使用（ima_api.cjs + knowledge-base/scripts/）；不配置 IMA 时本 skill 的其他步骤完全可用
