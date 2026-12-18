import { render } from '@testing-library/react'
import { EnonceQuiz, sansFigure, TexteCours, TexteMath } from './TexteMath'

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

  it('affiche une figure du site avec sa description, et aucune image extérieure', () => {
    const { container, getByRole } = render(<TexteMath texte={'Soit $A$.\n![Le point A et l’axe (d)](symetrie-axiale)\nFin'} />)
    expect(getByRole('img', { name: 'Le point A et l’axe (d)' })).toHaveAttribute('src', '/figures/symetrie-axiale.svg')
    expect(container.textContent).not.toMatch(/[[\]\n]/)
    expect(render(<TexteMath texte="![x](https://exemple.test/x.png)" />).container.querySelector('img')).toBeNull()
  })
})

describe('tableaux', () => {
  const hauteur = (cellule: string) => {
    const texte = `$$\\begin{array}{|c|} \\hline ${cellule} \\\\ \\hline 1 \\\\ \\hline \\end{array}$$`
    const { container } = render(<TexteMath texte={texte} />)
    expect(container.querySelector('.katex-error')).toBeNull()
    expect(container.querySelectorAll('.hline')).toHaveLength(3)
    return parseFloat(container.querySelector<HTMLElement>('.katex .strut')!.style.height)
  }

  it('agrandit les lignes seulement quand il y a des fractions', () => {
    expect(hauteur('2')).toBeLessThan(3)
    expect(hauteur('\\dfrac{1}{2}')).toBeGreaterThan(4.5)
  })
})

describe('EnonceQuiz', () => {
  it('affiche la figure d’une question, et la retire dans les listes', () => {
    const texte = 'Que vaut $AA$ ?\n![Un segment](quiz-segment)'
    expect(render(<EnonceQuiz texte={texte} />).getByRole('img', { name: 'Un segment' })).toBeInTheDocument()
    expect(sansFigure(texte)).toBe('Que vaut $AA$ ?')
  })

  it.each(['Quelle fraction vaut 0,5 ?', 'Combien vaut 2^3 ?'])('garde les espaces de « %s »', (texte) => {
    const { container } = render(<EnonceQuiz texte={texte} />)
    expect(formules(container)).toBe(0)
    expect(container.textContent).toBe(texte)
  })

  it.each(['\\frac{1}{2}', 'x^2'])('affiche le LaTeX seul « %s » en formule', (texte) => {
    expect(formules(render(<EnonceQuiz texte={texte} />).container)).toBe(1)
  })
})

describe('TexteCours', () => {
  it('met en forme titres, listes, mots importants et formules', () => {
    const { container } = render(<TexteCours texte={'## 1. Titre\nUn **mot** et $x^2$.\n\n- un\n- deux\n\n$$y$$'} />)
    expect(container.querySelector('h2')?.textContent).toBe('1. Titre')
    expect(container.querySelector('b')?.textContent).toBe('mot')
    expect(container.querySelectorAll('li')).toHaveLength(2)
    expect(formules(container)).toBe(2)
    expect(container.textContent).not.toMatch(/\*\*|##/)
  })

  it('affiche une figure entre deux paragraphes', () => {
    const { getByRole } = render(<TexteCours texte={'Un **mot**.\n\n![Un cercle](cercle)\n\nSuite'} />)
    expect(getByRole('img', { name: 'Un cercle' })).toBeInTheDocument()
  })

  it('garde un texte ordinaire et ses retours à la ligne', () => {
    const { container } = render(<TexteCours texte={'Ligne 1\nLigne 2\n<b>non</b>'} />)
    expect(container.textContent).toBe('Ligne 1\nLigne 2\n<b>non</b>')
  })
})
