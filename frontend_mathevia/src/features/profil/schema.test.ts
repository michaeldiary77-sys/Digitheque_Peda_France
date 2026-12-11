import { PROFILE_FORMS, type FieldDef } from './config'
import { buildProfileSchema } from './schema'
import { ROLES, type Role } from '@/shared/lib/roles'

/** Fabrique des valeurs valides pour un formulaire, d'après sa définition. */
function valeursValides(role: Role): Record<string, unknown> {
  const v: Record<string, unknown> = {}
  const rempli = (f: FieldDef) => {
    switch (f.type) {
      case 'select': return f.options?.[1] ?? f.options?.[0] ?? ''
      case 'multi': return [f.options?.[0] ?? '']
      case 'checkbox': return true
      case 'email': return 'contact@test.fr'
      case 'emails': return 'eleve@test.fr'
      case 'date': return '2000-01-01'
      case 'children': return [{ lien: 'Mère', email: 'enfant@test.fr', att: true }]
      case 'tel': return ''
      case 'number': return ''
      default: return 'Exemple valide'
    }
  }
  for (const f of PROFILE_FORMS[role].fields) {
    if (['readonly', 'cycle', 'parentEmail'].includes(f.type)) continue
    v[f.key] = f.required || f.type === 'checkbox' ? rempli(f) : f.type === 'multi' ? [] : ''
  }
  return v
}

describe('formulaires de profil (H26 v2)', () => {
  it.each(ROLES)('%s : accepte des valeurs valides', (role) => {
    expect(buildProfileSchema(role).safeParse(valeursValides(role)).success).toBe(true)
  })

  it.each(ROLES)('%s : refuse un formulaire vide', (role) => {
    const vide: Record<string, unknown> = {}
    for (const f of PROFILE_FORMS[role].fields) {
      if (f.type === 'multi') vide[f.key] = []
      else if (f.type === 'checkbox') vide[f.key] = false
      else if (f.type === 'children') vide[f.key] = []
      else if (!['readonly', 'cycle'].includes(f.type)) vide[f.key] = ''
    }
    const r = buildProfileSchema(role).safeParse(vide)
    // Les rôles dont tous les champs sont facultatifs n'existent pas : chaque formulaire a au moins un champ obligatoire.
    expect(r.success).toBe(false)
  })

  it('Apprenant : date future refusée, âge hors de 5 à 100 ans refusé', () => {
    const s = buildProfileSchema('APPRENANT')
    const base = { nv: '4e', et: '', ob: '', no: [], pm: '' }
    expect(s.safeParse({ ...base, dn: '2999-01-01' }).success).toBe(false)
    expect(s.safeParse({ ...base, dn: '1900-01-01' }).success).toBe(false)
    expect(s.safeParse({ ...base, dn: '2000-01-01' }).success).toBe(true)
  })

  it("Apprenant de moins de 15 ans : l'e-mail du parent est obligatoire et différent du sien (C8)", () => {
    const s = buildProfileSchema('APPRENANT', 'eleve@test.fr')
    const annee = new Date().getFullYear() - 12
    const base = { dn: `${annee}-01-01`, nv: '5e', et: '', ob: '', no: [] }
    expect(s.safeParse({ ...base, pm: '' }).success).toBe(false)
    expect(s.safeParse({ ...base, pm: 'eleve@test.fr' }).success).toBe(false)
    expect(s.safeParse({ ...base, pm: 'parent@test.fr' }).success).toBe(true)
  })

  it('Parent : refuse un enfant déjà rattaché et un compte inconnu', () => {
    const s = buildProfileSchema('PARENT')
    const e = (email: string) => ({ lien: 'Père', email, att: true })
    expect(s.safeParse({ enfants: [e('a@test.fr'), e('A@test.fr')], tel: '' }).success).toBe(false)
    expect(s.safeParse({ enfants: [e('inconnu@test.fr')], tel: '' }).success).toBe(false)
    expect(s.safeParse({ enfants: [e('a@test.fr'), e('b@test.fr')], tel: '+261340000000' }).success).toBe(true)
  })

  it('Téléphone : format international exigé', () => {
    const s = buildProfileSchema('ADMINISTRATEUR')
    const ok = valeursValides('ADMINISTRATEUR')
    expect(s.safeParse({ ...ok, tp: '0340000000' }).success).toBe(false)
    expect(s.safeParse({ ...ok, tp: '+261340000000' }).success).toBe(true)
  })

  it('Concepteur : présentation limitée à 500 caractères', () => {
    const s = buildProfileSchema('CONCEPTEUR')
    const ok = valeursValides('CONCEPTEUR')
    expect(s.safeParse({ ...ok, pr: 'x'.repeat(501) }).success).toBe(false)
    expect(s.safeParse({ ...ok, pr: 'x'.repeat(500) }).success).toBe(true)
  })
})
