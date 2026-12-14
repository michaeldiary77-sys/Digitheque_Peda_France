import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Field, PasswordInput } from './Field'

it("le bouton œil affiche puis masque le mot de passe", async () => {
  const user = userEvent.setup()
  render(
    <Field label="Mot de passe" htmlFor="mdp">
      <PasswordInput id="mdp" />
    </Field>,
  )
  const champ = screen.getByLabelText('Mot de passe')
  await user.type(champ, 'secret-123')
  expect(champ).toHaveAttribute('type', 'password')

  await user.click(screen.getByRole('button', { name: 'Afficher le mot de passe' }))
  expect(champ).toHaveAttribute('type', 'text')
  expect(champ).toHaveValue('secret-123')

  await user.click(screen.getByRole('button', { name: 'Masquer le mot de passe' }))
  expect(champ).toHaveAttribute('type', 'password')
})
