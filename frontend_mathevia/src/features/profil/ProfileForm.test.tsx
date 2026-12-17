import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ProfileForm } from './ProfileForm'

describe('ProfileForm', () => {
  it("affiche les erreurs d'un formulaire Parent envoyé à vide", async () => {
    const onSubmit = vi.fn()
    render(<ProfileForm role="PARENT" onSubmit={onSubmit} />)
    await userEvent.click(screen.getByRole('button', { name: 'Enregistrer mon profil' }))
    await waitFor(() => expect(screen.getAllByRole('alert').length).toBeGreaterThan(0))
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it("Parent : permet d'ajouter puis de retirer un enfant", async () => {
    render(<ProfileForm role="PARENT" onSubmit={vi.fn()} />)
    expect(screen.getByText('Enfant 1')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Ajouter un autre enfant' }))
    expect(screen.getByText('Enfant 2')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Retirer cet enfant' }))
    expect(screen.queryByText('Enfant 2')).not.toBeInTheDocument()
  })

  it("Apprenant : le champ « e-mail du parent » n'apparaît qu'avant 15 ans, le cycle suit le niveau", async () => {
    render(<ProfileForm role="APPRENANT" onSubmit={vi.fn()} />)
    expect(screen.queryByLabelText(/E-mail du parent/)).not.toBeInTheDocument()
    const annee = new Date().getFullYear() - 12
    await userEvent.type(screen.getByLabelText('Date de naissance'), `${annee}-06-15`)
    expect(await screen.findByLabelText(/E-mail du parent/)).toBeInTheDocument()
    await userEvent.selectOptions(screen.getByLabelText('Niveau scolaire'), '4E')
    expect(screen.getByText('Cycle 4')).toBeInTheDocument()
  })

  it('Apprenant : les notions proposées et envoyées sont celles du niveau choisi', async () => {
    const onSubmit = vi.fn()
    render(<ProfileForm role="APPRENANT" onSubmit={onSubmit} />)
    await userEvent.type(screen.getByLabelText('Date de naissance'), `${new Date().getFullYear() - 17}-06-15`)
    await userEvent.selectOptions(screen.getByLabelText('Niveau scolaire'), '4E')
    await userEvent.click(screen.getByText('Translation'))
    await userEvent.click(screen.getByText('Statistiques'))
    await userEvent.selectOptions(screen.getByLabelText('Niveau scolaire'), '2NDE')
    expect(screen.queryByText('Translation')).not.toBeInTheDocument()
    expect(screen.getByText('Second degré')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Enregistrer mon profil' }))
    await waitFor(() => expect(onSubmit).toHaveBeenCalled())
    expect(onSubmit.mock.calls[0][0].notions_a_renforcer).toEqual(['statistiques'])
  })

  it('Enseignant : la discipline est en lecture seule', () => {
    render(<ProfileForm role="ENSEIGNANT_FORMATEUR" onSubmit={vi.fn()} />)
    expect(screen.getByText('Mathématiques')).toBeInTheDocument()
  })
})
