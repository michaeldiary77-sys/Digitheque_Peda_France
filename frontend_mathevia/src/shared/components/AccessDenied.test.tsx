import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { AccessDenied } from './AccessDenied'

describe('AccessDenied', () => {
  it("affiche le message et l'action liée au motif", () => {
    render(
      <MemoryRouter>
        <AccessDenied decision={{ autorise: false, message: 'Quota atteint.', motifRefus: 'QUOTA_ATTEINT' }} />
      </MemoryRouter>,
    )
    expect(screen.getByText('Quota atteint.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: "Changer d'offre" })).toBeInTheDocument()
  })
})
