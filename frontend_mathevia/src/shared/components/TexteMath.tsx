import { Fragment } from 'react'
import { MathText } from './MathText'

const FORMULES = /(\$\$[^$]+\$\$|\$[^$\n]+\$|\n?!\[[^\]\n]+\]\([a-z0-9-]+\)\n?)/
const FIGURE = /!\[([^\]]+)\]\(([a-z0-9-]+)\)/

/**
 * Texte ordinaire (retours à la ligne gardés) avec des formules entre `$…$`, ou `$$…$$` centrées.
 * `![description](nom)` affiche la figure `public/figures/nom.svg` : jamais une adresse extérieure.
 */
export function TexteMath({ texte }: { texte: string }) {
  return (
    <span className="whitespace-pre-line [overflow-wrap:anywhere]">
      {texte.split(FORMULES).map((morceau, i) => {
        if (i % 2 === 0) return <Fragment key={i}>{morceau}</Fragment>
        const figure = FIGURE.exec(morceau)
        if (figure) return <img key={i} src={`/figures/${figure[2]}.svg`} alt={figure[1]} className="mx-auto my-3 block h-auto max-w-full" />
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

/** Énoncé dans une liste ou un résumé : le texte seul, sans la figure. */
export const sansFigure = (texte: string) => texte.replace(/\n?!\[[^\]\n]+\]\([a-z0-9-]+\)/g, '')

/** Mots importants entre `**…**`, sans couper une formule. */
function Ligne({ texte }: { texte: string }) {
  return <>{texte.split(/\*\*([^*$]+)\*\*/).map((m, i) => (i % 2 ? <b key={i}>{m}</b> : m && <TexteMath key={i} texte={m} />))}</>
}

/** Texte d'un cours : `## Titre`, listes `- …`, `**mot important**` et formules. Le reste est du texte ordinaire. */
export function TexteCours({ texte }: { texte: string }) {
  const blocs: { genre: 'titre' | 'liste' | 'texte'; lignes: string[] }[] = []
  let suite = false
  for (const ligne of texte.split('\n')) {
    const genre = ligne.startsWith('## ') ? 'titre' : ligne.startsWith('- ') ? 'liste' : 'texte'
    const dernier = blocs[blocs.length - 1]
    if (!ligne.trim()) suite = false
    else if (suite && genre !== 'titre' && dernier?.genre === genre) dernier.lignes.push(ligne)
    else {
      blocs.push({ genre, lignes: [ligne] })
      suite = true
    }
  }
  return (
    <div className="flex flex-col gap-3 leading-relaxed">
      {blocs.map(({ genre, lignes }, i) => {
        if (genre === 'titre') return <h2 key={i} className="mt-3 text-xl font-extrabold first:mt-0"><Ligne texte={lignes[0].slice(3)} /></h2>
        if (genre === 'liste') return <ul key={i} className="flex list-disc flex-col gap-1.5 pl-6">{lignes.map((l, k) => <li key={k}><Ligne texte={l.slice(2)} /></li>)}</ul>
        return <div key={i} className="overflow-x-auto"><Ligne texte={lignes.join('\n')} /></div>
      })}
    </div>
  )
}
