/**
 * Host half of the narrative-paper-reading bundle.
 *
 * Contributes one skill to the skill registry: the bundled SKILL.md body plus a
 * resource base pointing at `skill/`, so a loaded skill can reach the style
 * guide and the Python helpers that ship beside it.
 *
 * The body is read on every load rather than cached, so editing the file on disk
 * takes effect without reinstalling the bundle.
 */

import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const SKILL_NAME = 'narrative-paper-reading'
const SKILL_BODY_URL = new URL('./skill/SKILL.md', import.meta.url)
const RESOURCE_BASE = {
  kind: 'directory',
  path: fileURLToPath(new URL('./skill/', import.meta.url)),
}
const INVOCATION = { modelInvocable: true, userInvocable: true }

const DESCRIPTION =
  '文献结构化精读：融合「多维组学」的结构化深度分析与「游离的DNA」的叙事化表达，' +
  '产出 8-12 节、4000-8000 字的中文精读笔记，并在正文对应位置嵌入原文献的 FIG 结果图（逐面板描述）。' +
  '当用户要求阅读/精读/解读一篇论文、按某公众号或某种风格写文献笔记、或要求文献解读附带论文结果图时使用。' +
  '输入可以是本地 PDF 路径、DOI、arXiv 链接或网页 URL；输出为嵌入原文图片的 Markdown 精读笔记。'

const WHEN_TO_USE =
  'The user hands over a paper as a local PDF, DOI, arXiv id or web link and asks to read, go through, ' +
  'or explain it; or asks for literature notes in a narrative style; or asks that the notes carry the ' +
  "paper's own result figures."

const CANDIDATE = {
  name: SKILL_NAME,
  description: DESCRIPTION,
  whenToUse: WHEN_TO_USE,
  invocation: INVOCATION,
  provider: SKILL_NAME,
  source: 'bundled',
  resourceBase: RESOURCE_BASE,
  rank: 600,
  locator: SKILL_BODY_URL,
}

/** Drop a leading YAML frontmatter block, keeping the Markdown body. */
function stripFrontmatter(markdown) {
  const text = markdown.replace(/^\uFEFF/, '')
  if (!text.startsWith('---')) return text
  const closing = text.indexOf('\n---', 3)
  if (closing === -1) return text
  const bodyStart = text.indexOf('\n', closing + 4)
  return bodyStart === -1 ? '' : text.slice(bodyStart + 1)
}

const provider = {
  name: SKILL_NAME,
  list: () => Promise.resolve([CANDIDATE]),
  async get() {
    return {
      name: CANDIDATE.name,
      description: CANDIDATE.description,
      whenToUse: CANDIDATE.whenToUse,
      invocation: CANDIDATE.invocation,
      provider: CANDIDATE.provider,
      source: CANDIDATE.source,
      resourceBase: RESOURCE_BASE,
      content: stripFrontmatter(await readFile(SKILL_BODY_URL, 'utf8')),
    }
  },
}

/** Cordis plugin name. */
export const name = 'narrative-paper-reading'
/** Service required to contribute the skill. */
export const inject = ['skills']

/** Register the bundled skill provider on `ctx.skills`. */
export function apply(ctx) {
  ctx.skills.registerProvider(() => provider)
}
