import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { ConfidentialitePage } from './ConfidentialitePage'

describe('ConfidentialitePage', () => {
  it('affiche les règles sans connexion', () => {
    render(<MemoryRouter><ConfidentialitePage /></MemoryRouter>)
    expect(screen.getByRole('heading', { name: 'Règles de confidentialité' })).toBeInTheDocument()
    expect(screen.getByText(/API Gmail/)).toBeInTheDocument()
  })
})
