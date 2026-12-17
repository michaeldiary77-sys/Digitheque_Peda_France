import { useRef, type ClipboardEvent, type KeyboardEvent } from 'react'

const LONGUEUR = 6

/**
 * Saisie d'un code à 6 chiffres : une grande case encadrée par chiffre. Le curseur avance
 * tout seul, Retour arrière recule. Coller le code (ou le remplissage automatique du téléphone)
 * remplace toutes les cases, quelle que soit celle où se trouve le curseur.
 * Une case vide au milieu est une espace dans `valeur` : les autres chiffres ne bougent pas.
 */
export function CodeSaisie({
  valeur,
  onChange,
  libelle,
  erreur,
  desactive,
}: {
  valeur: string
  onChange: (code: string) => void
  libelle: string
  erreur?: boolean
  desactive?: boolean
}) {
  const cases = useRef<(HTMLInputElement | null)[]>([])
  const chiffres = Array.from({ length: LONGUEUR }, (_, i) => (valeur[i] ?? '').trim())

  const aller = (i: number) => cases.current[Math.max(0, Math.min(LONGUEUR - 1, i))]?.focus()

  const enregistrer = (suite: string[]) => onChange(suite.map((c) => c || ' ').join('').trimEnd())

  /** Écrit des chiffres à partir de la case `depart` et place le curseur après. */
  function ecrire(depart: number, saisis: string) {
    const nouveaux = saisis.replace(/\D/g, '')
    if (!nouveaux) return
    const entier = saisis.match(/\d+/g)?.find((n) => n.length === LONGUEUR) ?? (nouveaux.length >= LONGUEUR ? nouveaux.slice(0, LONGUEUR) : undefined)
    if (entier) {
      onChange(entier)
      return aller(LONGUEUR - 1)
    }
    const suite = [...chiffres]
    for (let k = 0; k < nouveaux.length && depart + k < LONGUEUR; k++) suite[depart + k] = nouveaux[k]
    enregistrer(suite)
    aller(depart + nouveaux.length)
  }

  function touche(i: number, e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Backspace') {
      e.preventDefault()
      const suite = [...chiffres]
      if (suite[i]) suite[i] = ''
      else if (i > 0) {
        suite[i - 1] = ''
        aller(i - 1)
      }
      enregistrer(suite)
    } else if (e.key === 'ArrowLeft') aller(i - 1)
    else if (e.key === 'ArrowRight') aller(i + 1)
  }

  function coller(i: number, e: ClipboardEvent<HTMLInputElement>) {
    e.preventDefault()
    ecrire(i, e.clipboardData.getData('text'))
  }

  return (
    <fieldset className="rounded-2xl border-2 border-brand/40 bg-tint px-4 py-5 text-center">
      <legend className="px-2 text-lg font-extrabold text-brand">{libelle}</legend>
      <div className="flex justify-center gap-2 sm:gap-3">
        {chiffres.map((chiffre, i) => (
          <input
            key={i}
            ref={(el) => {
              cases.current[i] = el
            }}
            aria-label={`Chiffre ${i + 1} sur ${LONGUEUR}`}
            inputMode="numeric"
            autoComplete={i === 0 ? 'one-time-code' : 'off'}
            maxLength={LONGUEUR}
            value={chiffre}
            disabled={desactive}
            aria-invalid={erreur || undefined}
            onFocus={(e) => e.target.select()}
            onChange={(e) => ecrire(i, e.target.value.length < LONGUEUR ? e.target.value.replace(chiffre, '') || e.target.value : e.target.value)}
            onKeyDown={(e) => touche(i, e)}
            onPaste={(e) => coller(i, e)}
            className={`h-14 w-11 rounded-xl border-2 bg-surface text-center text-2xl font-extrabold text-ink shadow-sm outline-none transition focus:border-brand focus:ring-4 focus:ring-brand/25 sm:h-16 sm:w-12 sm:text-3xl ${
              erreur ? 'border-danger' : chiffre ? 'border-brand' : 'border-[#8FA3CC]'
            }`}
          />
        ))}
      </div>
    </fieldset>
  )
}
