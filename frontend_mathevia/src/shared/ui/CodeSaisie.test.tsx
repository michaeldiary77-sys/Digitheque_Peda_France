import { fireEvent, render, screen } from '@testing-library/react'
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

it('coller le code remplace tout, même depuis la dernière case ou avec du texte autour', async () => {
  const user = userEvent.setup()
  render(<Saisie />)
  const cases = screen.getAllByRole('textbox')
  await user.type(cases[0], '111111')
  expect(cases[5]).toHaveFocus()
  await user.paste('482913')
  expect(screen.getByRole('status')).toHaveTextContent(/^482913$/)
  await user.click(cases[2])
  await user.paste('Votre code de vérification est : 507264\n\nIl est valable 15 minutes.')
  expect(screen.getByRole('status')).toHaveTextContent(/^507264$/)
  await user.paste(' 130 975 ')
  expect(screen.getByRole('status')).toHaveTextContent(/^130975$/)
})

it('corriger un chiffre au milieu ne décale pas les autres', async () => {
  const user = userEvent.setup()
  render(<Saisie />)
  const cases = screen.getAllByRole('textbox') as HTMLInputElement[]
  await user.type(cases[0], '129456')
  await user.click(cases[2])
  await user.keyboard('{Backspace}')
  expect(cases.map((c) => c.value)).toEqual(['1', '2', '', '4', '5', '6'])
  await user.keyboard('3')
  expect(screen.getByRole('status')).toHaveTextContent(/^123456$/)
})

it('remplissage automatique du téléphone dans une case déjà remplie', () => {
  render(<Saisie />)
  const cases = screen.getAllByRole('textbox')
  fireEvent.change(cases[0], { target: { value: '1' } })
  fireEvent.change(cases[0], { target: { value: '314159' } })
  expect(screen.getByRole('status')).toHaveTextContent(/^314159$/)
})
