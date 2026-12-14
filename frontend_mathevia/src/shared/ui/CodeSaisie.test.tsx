import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { CodeSaisie } from './CodeSaisie'

function Saisie() {
  const [code, setCode] = useState('')
  return (
    <>
      <CodeSaisie libelle="Code reçu par e-mail" valeur={code} onChange={setCode} />
      <output>{code}</output>
    </>
  )
}

it('saisie case par case, retour arrière et chiffres seulement', async () => {
  const user = userEvent.setup()
  render(<Saisie />)
  const cases = screen.getAllByRole('textbox')
  expect(screen.getByRole('group', { name: 'Code reçu par e-mail' })).toBeInTheDocument()

  await user.type(cases[0], '12a3')
  expect(screen.getByRole('status')).toHaveTextContent('123') // la lettre est ignorée
  expect(cases[3]).toHaveFocus()

  await user.keyboard('{Backspace}') // case vide : efface la précédente et y revient
  expect(screen.getByRole('status')).toHaveTextContent(/^12$/)
  expect(cases[2]).toHaveFocus()
})
