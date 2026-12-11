import { calculerAge, cycleDuNiveau } from './niveaux'

describe('niveaux et âge', () => {
  it('déduit le cycle du niveau', () => {
    expect(cycleDuNiveau('CE2')).toBe('Cycle 2')
    expect(cycleDuNiveau('6e')).toBe('Cycle 3')
    expect(cycleDuNiveau('4e')).toBe('Cycle 4')
    expect(cycleDuNiveau('Terminale')).toBe('Lycée')
    expect(cycleDuNiveau('Post-bac')).toBe('Supérieur')
  })
  it("calcule l'âge en tenant compte de l'anniversaire", () => {
    const ref = new Date('2026-12-04')
    expect(calculerAge(new Date('2012-12-05'), ref)).toBe(13)
    expect(calculerAge(new Date('2012-12-04'), ref)).toBe(14)
  })
})
