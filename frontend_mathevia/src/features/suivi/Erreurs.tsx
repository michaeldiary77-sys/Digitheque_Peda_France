import { Link } from 'react-router-dom'
import { EnonceQuiz, sansFigure } from '@/shared/components/TexteMath'
import type { ErreursClasseVue, ErreursEleveVue, NatureErreur } from '@/shared/api/types'

const NATURES: Record<NatureErreur, { titre: string; conseil: string }> = {
  SIGNE: { titre: 'Signe inversé', conseil: 'Le nombre est bon, mais pas son signe. Vérifier le signe avant de valider.' },
  VIRGULE: { titre: 'Virgule mal placée', conseil: 'Les chiffres sont bons, mais le résultat est 10, 100 ou 1 000 fois trop grand ou trop petit. Vérifier avec un ordre de grandeur.' },
  INCOMPLETE: { titre: 'Réponse incomplète', conseil: 'Plusieurs réponses étaient attendues. Examiner chaque proposition avant de valider.' },
}

const ligne = 'rounded-lg border border-line p-3'
const pluriel = (n: number, mot: string) => `${n} ${mot}${n > 1 ? 's' : ''}`

/** Erreurs d'un élève qui reviennent ; `refaire` : l'élève lui-même, avec un lien vers le quiz. */
export function ErreursEleve({ erreurs, refaire = false }: { erreurs: ErreursEleveVue; refaire?: boolean }) {
  if (!erreurs.habitudes.length && !erreurs.questions.length)
    return <p className="text-muted">Aucune erreur ne revient dans les quiz des 90 derniers jours.</p>
  return (
    <ul className="flex flex-col gap-2.5">
      {erreurs.habitudes.map((h) => (
        <li key={h.nature} className={`${ligne} bg-danger/10`}>
          <p className="font-bold">{NATURES[h.nature].titre} <span className="font-normal text-muted">dans {h.questions} questions</span></p>
          <p className="mt-1 text-sm">{NATURES[h.nature].conseil}</p>
          <ul className="mt-2 flex flex-col gap-1 text-sm text-muted">
            {h.exemples.map((e, i) => <li key={i}><EnonceQuiz texte={sansFigure(e.enonce)} /> → réponse donnée : <b><EnonceQuiz texte={e.reponse} /></b></li>)}
          </ul>
        </li>
      ))}
      {erreurs.questions.map((q, i) => (
        <li key={i} className={ligne}>
          <p className="font-semibold"><EnonceQuiz texte={sansFigure(q.enonce)} /></p>
          <p className="mt-1 text-sm text-muted">
            Ratée {q.fautes} fois · {q.quiz}. {q.meme_reponse ? 'Toujours la même réponse' : 'Dernière réponse'} : <b><EnonceQuiz texte={q.reponse} /></b>
          </p>
          {refaire && q.id_ressource && <Link className="mt-1 inline-block text-sm" to={`/app/ressources/${q.id_ressource}`}>Refaire ce quiz</Link>}
        </li>
      ))}
    </ul>
  )
}

/** Questions ratées par plusieurs élèves d'une classe. */
export function ErreursClasse({ erreurs }: { erreurs: ErreursClasseVue }) {
  if (!erreurs.habitudes.length && !erreurs.questions.length)
    return <p className="text-muted">Aucune erreur commune à plusieurs élèves dans les quiz des 90 derniers jours.</p>
  return (
    <>
      {erreurs.habitudes.length > 0 && (
        <p className="mb-3 text-muted">
          Erreurs répétées : {erreurs.habitudes.map((h) => `${NATURES[h.nature].titre.toLowerCase()} (${pluriel(h.eleves, 'élève')})`).join(', ')}.
        </p>
      )}
      <ul className="flex flex-col gap-2.5">
        {erreurs.questions.map((q, i) => (
          <li key={i} className={ligne}>
            <p className="flex flex-wrap gap-2">
              <span className="min-w-[160px] flex-1 font-semibold"><EnonceQuiz texte={sansFigure(q.enonce)} /></span>
              <b className="text-danger-ink">{q.eleves} élèves sur {q.reponses}</b>
            </p>
            <p className="mt-1 text-sm text-muted">
              {q.quiz}
              {q.reponse_frequente !== null && <>. Même réponse fausse chez {q.eleves_frequente} élèves : <b><EnonceQuiz texte={q.reponse_frequente} /></b></>}
            </p>
          </li>
        ))}
      </ul>
    </>
  )
}
