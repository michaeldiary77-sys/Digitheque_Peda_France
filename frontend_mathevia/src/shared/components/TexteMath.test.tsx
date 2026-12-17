import { render } from '@testing-library/react'
import { EnonceQuiz, TexteMath } from './TexteMath'

const formules = (c: HTMLElement) => c.querySelectorAll('.katex').length

describe('TexteMath', () => {
  it('affiche le texte tel quel et les formules entre dollars', () => {
    const { container } = render(<TexteMath texte={'Calcule $\\frac{1}{2}$ de 10.\nPuis $$x^2$$'} />)
    expect(formules(container)).toBe(2)
    expect(container.querySelectorAll('.katex-display')).toHaveLength(1)
    expect(container.textContent).toContain('de 10.')
  })

  it("n'interprète ni le HTML ni un dollar isolé", () => {
    const { container } = render(<TexteMath texte={'<img src=x onerror=alert(1)> coûte 5 $'} />)
    expect(container.querySelector('img')).toBeNull()
    expect(container.textContent).toBe('<img src=x onerror=alert(1)> coûte 5 $')
  })
})

describe('EnonceQuiz', () => {
  it.each(['Quelle fraction vaut 0,5 ?', 'Combien vaut 2^3 ?'])('garde les espaces de « %s »', (texte) => {
    const { container } = render(<EnonceQuiz texte={texte} />)
    expect(formules(container)).toBe(0)
    expect(container.textContent).toBe(texte)
  })

  it.each(['\\frac{1}{2}', 'x^2'])('affiche le LaTeX seul « %s » en formule', (texte) => {
    expect(formules(render(<EnonceQuiz texte={texte} />).container)).toBe(1)
  })
})
