import { calculerAge, cycleDuNiveau } from './niveaux'

describe('niveaux et âge', () => {
  it('déduit le cycle du niveau', () => {
    expect(cycleDuNiveau('CE2')).toBe('Cycle 2')
    expect(cycleDuNiveau('6E')).toBe('Cycle 3')
    expect(cycleDuNiveau('4E')).toBe('Cycle 4')
    expect(cycleDuNiveau('TERMINALE')).toBe('Lycée')
    expect(cycleDuNiveau('POST_BAC')).toBe('Supérieur')
  })
  it("calcule l'âge en tenant compte de l'anniversaire", () => {
    const ref = new Date('2026-12-04')
    expect(calculerAge(new Date('2012-12-05'), ref)).toBe(13)
    expect(calculerAge(new Date('2012-12-04'), ref)).toBe(14)
  })
})
