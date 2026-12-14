// Génère src/shared/api/contrat.ts : pour chaque type de src/shared/api/types.ts qui porte le
// nom d'un schéma du backend, une vérification de compatibilité évaluée par `tsc`.
// Usage : npm run api:contrat (après `npm run api:types`).
import { readFileSync, writeFileSync } from 'node:fs'

const types = readFileSync('src/shared/api/types.ts', 'utf8')
const { components } = JSON.parse(readFileSync('../backend_mathevia/docs/openapi.json', 'utf8'))
const noms = [...types.matchAll(/^export (?:interface|type) (\w+)/gm)].map((m) => m[1])
const communs = noms.filter((n) => n in components.schemas)
const envoye = (n) => n.endsWith('Formulaire') || n === 'EnfantRattache'

const entete = `// Fichier généré par \`npm run api:contrat\` : ne pas le modifier à la main.
//
// Les types de types.ts sont écrits à la main ; ce fichier vérifie, à la compilation, qu'ils
// suivent le contrat du backend (schema.d.ts, généré depuis docs/openapi.json) :
// - réponses et énumérations : ce que renvoie l'API doit entrer dans le type du front ;
// - formulaires envoyés (\`*Formulaire\`, \`EnfantRattache\`) : ce qu'envoie le front doit être
//   accepté par l'API.
// Un écart (champ renommé, supprimé, valeur d'énumération nouvelle) fait échouer \`npm run typecheck\`.
import type { components } from './schema'
import type * as T from './types'

type S = components['schemas']
type Conforme<A, B> = [A] extends [B] ? true : false
/**
 * FastAPI renvoie tous les champs d'une réponse, même ceux qui valent \`null\` par défaut ;
 * le schéma généré les marque pourtant facultatifs. On les rend donc présents.
 */
type Complet<T> = T extends (infer U)[] ? Complet<U>[] : T extends object ? { [K in keyof T]-?: Complet<T[K]> } : T
type Verifier<V extends true> = V
`
const lignes = communs.map((n) => {
  const [a, b] = envoye(n) ? [`T.${n}`, `S['${n}']`] : [`Complet<S['${n}']>`, `T.${n}`]
  return `export type Verifie_${n} = Verifier<Conforme<${a}, ${b}>>`
})
writeFileSync('src/shared/api/contrat.ts', `${entete}\n${lignes.join('\n')}\n`)
console.log(`src/shared/api/contrat.ts : ${communs.length} vérifications.`)
