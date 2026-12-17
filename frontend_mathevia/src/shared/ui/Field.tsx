import { forwardRef, useState, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'

interface FieldProps {
  label: string
  error?: string
  hint?: string
  children: ReactNode
  htmlFor: string
}

export function Field({ label, error, hint, children, htmlFor }: FieldProps) {
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={htmlFor} className="text-sm font-bold">{label}</label>
      {children}
      {hint && <p className="text-sm text-muted">{hint}</p>}
      {error && <p role="alert" className="text-sm font-semibold text-danger-ink">{error}</p>}
    </div>
  )
}

export const controlClass = 'w-full rounded-[10px] border-[1.5px] border-[#8FA3CC] bg-surface px-3.5 py-3 text-[15px]'

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(props, ref) {
  return <input ref={ref} className={controlClass} {...props} />
})

/** Mot de passe avec un bouton « œil » pour l'afficher ou le masquer. */
export const PasswordInput = forwardRef<HTMLInputElement, Omit<InputHTMLAttributes<HTMLInputElement>, 'type'>>(function PasswordInput(props, ref) {
  const [visible, setVisible] = useState(false)
  return (
    <div className="relative">
      <input ref={ref} type={visible ? 'text' : 'password'} className={`${controlClass} pr-12`} {...props} />
      <button
        type="button"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
        aria-pressed={visible}
        title={visible ? 'Masquer le mot de passe' : 'Afficher le mot de passe'}
        className="absolute inset-y-0 right-0 flex w-12 items-center justify-center rounded-r-[10px] text-muted hover:text-brand"
      >
        <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
          <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" />
          <circle cx="12" cy="12" r="3" />
          {visible && <path d="M3 3l18 18" />}
        </svg>
      </button>
    </div>
  )
})

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function Select(props, ref) {
  return <select ref={ref} className={controlClass} {...props} />
})

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea(props, ref) {
  return <textarea ref={ref} className={controlClass} {...props} />
})

const choiceClass =
  'flex min-h-[44px] cursor-pointer items-start gap-2 rounded-[10px] border-[1.5px] border-line bg-surface px-3 py-2 text-[15px] font-medium has-[:checked]:border-brand has-[:checked]:bg-tint'

/** Case à cocher présentée comme une carte (engagements, attestations). */
export const CheckboxCard = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { error?: string; children: ReactNode }>(
  function CheckboxCard({ children, error, ...props }, ref) {
    return (
      <div className="flex flex-col gap-1.5">
        <label className={choiceClass}>
          <input ref={ref} type="checkbox" className="mt-1 h-[18px] w-[18px] flex-none accent-brand" {...props} />
          <span>{children}</span>
        </label>
        {error && <p role="alert" className="text-sm font-semibold text-danger-ink">{error}</p>}
      </div>
    )
  },
)

interface MultiChoiceProps {
  legend: string
  options: readonly string[]
  /** Libellé affiché pour chaque valeur (par défaut la valeur elle-même). */
  labels?: Record<string, string>
  value: string[]
  onChange: (value: string[]) => void
  hint?: string
  error?: string
}

/** Choix multiple : une liste de cases à cocher, valeur = tableau des options cochées. */
export function MultiChoice({ legend, options, labels, value, onChange, hint, error }: MultiChoiceProps) {
  const toggle = (o: string) => onChange(value.includes(o) ? value.filter((v) => v !== o) : [...value, o])
  return (
    <fieldset className="m-0 min-w-0 border-0 p-0">
      <legend className="mb-2 p-0 text-sm font-bold">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => (
          <label key={o} className={choiceClass}>
            <input type="checkbox" className="mt-1 h-[18px] w-[18px] accent-brand" checked={value.includes(o)} onChange={() => toggle(o)} />
            {labels?.[o] ?? o}
          </label>
        ))}
      </div>
      {hint && <p className="mt-1.5 text-sm text-muted">{hint}</p>}
      {error && <p role="alert" className="mt-1.5 text-sm font-semibold text-danger-ink">{error}</p>}
    </fieldset>
  )
}
