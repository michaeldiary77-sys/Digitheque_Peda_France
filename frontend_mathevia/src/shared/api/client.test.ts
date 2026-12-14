import { ApiError, toDecision } from './client'

describe('toDecision', () => {
  it("convertit un refus 403 de l'API en décision d'accès", () => {
    const e = new ApiError(403, { motifRefus: 'QUOTA_ATTEINT', message: 'Quota atteint.' }, 'QUOTA_ATTEINT', 'Quota atteint.')
    expect(toDecision(e)).toEqual({ autorise: false, message: 'Quota atteint.', motifRefus: 'QUOTA_ATTEINT', code: 'QUOTA_ATTEINT' })
  })
  it('ignore les autres erreurs', () => {
    expect(toDecision(new ApiError(500, null))).toBeNull()
    expect(toDecision(new Error('x'))).toBeNull()
  })
})
