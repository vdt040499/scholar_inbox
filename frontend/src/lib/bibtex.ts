import type { PaperOut } from '../api/types'

/** Purely client-side BibTeX export — no backend endpoint. Author field is omitted:
 * this demo never crawls authors (see README), so it's a known limitation vs. the real product.
 */
export function buildBibtex(paper: { arxiv_id: string; title: string }): string {
  const yearMatch = paper.arxiv_id.match(/^(\d{2})(\d{2})\./)
  const year = yearMatch ? `20${yearMatch[1]}` : 'unknown'
  const key = `arxiv${paper.arxiv_id.replace(/\./g, '')}`

  return [
    `@misc{${key},`,
    `  title        = {${paper.title}},`,
    `  author       = {}, % not available in this demo`,
    `  year         = {${year}},`,
    `  eprint       = {${paper.arxiv_id}},`,
    `  archivePrefix = {arXiv},`,
    `  url          = {https://arxiv.org/abs/${paper.arxiv_id}}`,
    `}`,
  ].join('\n')
}

export function bibtexFilename(paper: PaperOut): string {
  return `${paper.arxiv_id}.bib`
}
