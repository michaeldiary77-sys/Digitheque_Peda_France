import { PROFILE_FORMS, type FieldDef } from './config'
import { buildProfileSchema } from './schema'
import { ROLES, type Role } from '@/shared/lib/roles'

/** Écrit une valeur dans un objet, y compris pour une clé pointée (`etablissement.nom`). */
function poser(cible: Record<string, unknown>, cle: string, valeur: unknown) {
  const parties = cle.split('.')
  let courant = cible
  for (const partie of parties.slice(0, -1)) {
    if (typeof courant[partie] !== 'object' || courant[partie] === null) courant[partie] = {}
    courant = courant[partie] as Record<string, unknown>
  }
  courant[parties[parties.length - 1]] = valeur
}

/** Fabrique des valeurs valides pour un formulaire, d'après sa définition. */
function valeursValides(role: Role): Record<string, unknown> {
  const v: Record<string, unknown> = {}
  const rempli = (f: FieldDef) => {
    switch (f.type) {
      case 'select': return f.options?.[0] ?? ''
      case 'multi': return [f.options?.[0] ?? '']
      case 'checkbox': return true
      case 'email': return 'contact@test.fr'
      case 'emails': return 'eleve@test.fr'
      case 'date': return '2000-01-01'
      case 'parentEmail': return 'parent@test.fr'
      case 'children': return [{ lien_parente: 'MERE', email: 'enfant@test.fr', attestation_autorite_parentale: true }]
      case 'tel': return ''
      case 'number': return ''
      default: return 'Exemple valide'
    }
  }
  for (const f of PROFILE_FORMS[role].fields) {
    if (['readonly', 'cycle'].includes(f.type)) continue
    const valeur = f.required || f.type === 'checkbox' ? rempli(f) : f.type === 'multi' ? [] : ''
    poser(v, f.key, valeur)
  }
  return v
}

/** Les rôles sans formulaire (profil créé hors application) n'ont rien à valider. */
const rolesAvecFormulaire = ROLES.filter((role) => PROFILE_FORMS[role].fields.length > 0)

describe('formulaires de profil (H26 v2)', () => {
  it.each(rolesAvecFormulaire)('%s : accepte des valeurs valides', (role) => {
    expect(buildProfileSchema(role).safeParse(valeursValides(role)).success).toBe(true)
  })

  it.each(rolesAvecFormulaire)('%s : refuse un formulaire vide', (role) => {
    const vide: Record<string, unknown> = {}
    for (const f of PROFILE_FORMS[role].fields) {
      let valeur: unknown = ''
      if (f.type === 'multi') valeur = []
      else if (f.type === 'checkbox') valeur = false
      else if (f.type === 'children') valeur = []
      else if (['readonly', 'cycle'].includes(f.type)) continue
      poser(vide, f.key, valeur)
    }
    const r = buildProfileSchema(role).safeParse(vide)
    // Chaque formulaire a au moins un champ obligatoire.
    expect(r.success).toBe(false)
  })

  it('Apprenant : date future refusée, âge hors de 5 à 100 ans refusé', () => {
    const s = buildProfileSchema('APPRENANT')
    const base = {
      date_naissance: '2000-01-01',
      niveau: '4E',
      etablissement_frequente: '',
      objectif: '',
      notions_a_renforcer: [],
      email_parent: '',
    }
    expect(s.safeParse({ ...base, date_naissance: '2999-01-01' }).success).toBe(false)
    expect(s.safeParse({ ...base, date_naissance: '1900-01-01' }).success).toBe(false)
    expect(s.safeParse(base).success).toBe(true)
  })

  it("Apprenant de moins de 15 ans : l'e-mail du parent est obligatoire et différent du sien (C8)", () => {
    const s = buildProfileSchema('APPRENANT', 'eleve@test.fr')
    const annee = new Date().getFullYear() - 12
    const base = { date_naissance: `${annee}-01-01`, niveau: '5E', etablissement_frequente: '', objectif: '', notions_a_renforcer: [] }
    expect(s.safeParse({ ...base, email_parent: '' }).success).toBe(false)
    expect(s.safeParse({ ...base, email_parent: 'eleve@test.fr' }).success).toBe(false)
    expect(s.safeParse({ ...base, email_parent: 'parent@test.fr' }).success).toBe(true)
  })

  it('Parent : refuse un enfant déjà rattaché et un compte inconnu', () => {
    const s = buildProfileSchema('PARENT')
    const e = (email: string) => ({ lien_parente: 'PERE', email, attestation_autorite_parentale: true })
    expect(s.safeParse({ enfants: [e('a@test.fr'), e('A@test.fr')], telephone: '' }).success).toBe(false)
    expect(s.safeParse({ enfants: [e('a@test.fr'), e('b@test.fr')], telephone: '+261340000000' }).success).toBe(true)
  })

  it('Téléphone : format international exigé', () => {
    const s = buildProfileSchema('PARENT')
    const ok = valeursValides('PARENT')
    expect(s.safeParse({ ...ok, telephone: '0340000000' }).success).toBe(false)
    expect(s.safeParse({ ...ok, telephone: '+261340000000' }).success).toBe(true)
  })

  it('Concepteur : présentation limitée à 500 caractères', () => {
    const s = buildProfileSchema('CONCEPTEUR')
    const ok = valeursValides('CONCEPTEUR')
    expect(s.safeParse({ ...ok, presentation: 'x'.repeat(501) }).success).toBe(false)
    expect(s.safeParse({ ...ok, presentation: 'x'.repeat(500) }).success).toBe(true)
  })
})
