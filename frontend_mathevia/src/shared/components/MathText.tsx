import katex from 'katex'
import { useMemo } from 'react'

/** Tableau à traits contenant des fractions : lignes plus hautes, sinon les fractions touchent les traits. */
function aerer(latex: string): string {
  if (!/\\hline/.test(latex) || !/\\d?frac/.test(latex)) return latex
  return `\\def\\arraystretch{2.2}${latex.replace(/\\\\\s*\\hline/g, '\\\\[0.2em] \\hline')}`
}

/** Affiche une formule LaTeX (énoncés, corrections, réponses de l'assistant). */
export function MathText({ latex, display = false }: { latex: string; display?: boolean }) {
  const html = useMemo(
    () => katex.renderToString(aerer(latex), { displayMode: display, throwOnError: false, output: 'html' }),
    [latex, display],
  )
  return <span dangerouslySetInnerHTML={{ __html: html }} />
}
