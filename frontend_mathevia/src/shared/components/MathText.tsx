import katex from 'katex'
import { useMemo } from 'react'

/** Affiche une formule LaTeX (énoncés, corrections, réponses de l'assistant). */
export function MathText({ latex, display = false }: { latex: string; display?: boolean }) {
  const html = useMemo(
    () => katex.renderToString(latex, { displayMode: display, throwOnError: false, output: 'html' }),
    [latex, display],
  )
  return <span dangerouslySetInnerHTML={{ __html: html }} />
}
