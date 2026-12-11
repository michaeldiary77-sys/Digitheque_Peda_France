import { ROLES, ROLE_HOME, ROLE_LABELS, ROLES_LIBRES } from './roles'

describe('rôles', () => {
  it('chaque rôle a un libellé et une page d\'accueil', () => {
    for (const r of ROLES) {
      expect(ROLE_LABELS[r]).toBeTruthy()
      expect(ROLE_HOME[r]).toMatch(/^\/app\//)
    }
  })
  it("limite le choix libre à l'inscription à 4 rôles (C65)", () => {
    expect(ROLES_LIBRES).toEqual(['APPRENANT', 'PARENT', 'ENSEIGNANT_FORMATEUR', 'TUTEUR'])
  })
})
