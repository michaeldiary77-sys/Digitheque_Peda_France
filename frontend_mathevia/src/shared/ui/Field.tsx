import { forwardRef, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'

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
  value: string[]
  onChange: (value: string[]) => void
  hint?: string
  error?: string
}

/** Choix multiple : une liste de cases à cocher, valeur = tableau des options cochées. */
export function MultiChoice({ legend, options, value, onChange, hint, error }: MultiChoiceProps) {
  const toggle = (o: string) => onChange(value.includes(o) ? value.filter((v) => v !== o) : [...value, o])
  return (
    <fieldset className="m-0 min-w-0 border-0 p-0">
      <legend className="mb-2 p-0 text-sm font-bold">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((o) => (
          <label key={o} className={choiceClass}>
            <input type="checkbox" className="mt-1 h-[18px] w-[18px] accent-brand" checked={value.includes(o)} onChange={() => toggle(o)} />
            {o}
          </label>
        ))}
      </div>
      {hint && <p className="mt-1.5 text-sm text-muted">{hint}</p>}
      {error && <p role="alert" className="mt-1.5 text-sm font-semibold text-danger-ink">{error}</p>}
    </fieldset>
  )
}
