import { Fragment } from 'react'
import { MathText } from './MathText'

const FORMULES = /(\$\$[^$]+\$\$|\$[^$\n]+\$)/

/** Texte ordinaire (retours à la ligne gardés) avec des formules entre `$…$`, ou `$$…$$` centrées. */
export function TexteMath({ texte }: { texte: string }) {
  return (
    <span className="whitespace-pre-line [overflow-wrap:anywhere]">
      {texte.split(FORMULES).map((morceau, i) => {
        if (i % 2 === 0) return <Fragment key={i}>{morceau}</Fragment>
        const centree = morceau.startsWith('$$')
        return <MathText key={i} latex={centree ? morceau.slice(2, -2) : morceau.slice(1, -1)} display={centree} />
      })}
    </span>
  )
}

/**
 * Énoncé, option ou explication d'un quiz. Les quiz du catalogue peuvent contenir du LaTeX seul,
 * sans `$` : il s'affiche en formule. Une phrase en français reste du texte.
 */
export function EnonceQuiz({ texte }: { texte: string }) {
  const latexSeul = !texte.includes('$') && (texte.includes('\\') || (texte.includes('^') && !/\p{L}{3,}/u.test(texte)))
  return latexSeul ? <MathText latex={texte} /> : <TexteMath texte={texte} />
}
