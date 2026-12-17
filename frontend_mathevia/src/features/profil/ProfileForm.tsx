import { useMemo } from 'react'
import { Controller, get, useFieldArray, useForm, type FieldValues } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { CheckboxCard, Field, Input, MultiChoice, Select, Textarea } from '@/shared/ui/Field'
import { Chip } from '@/shared/ui/Chip'
import { calculerAge, cycleDuNiveau, type Niveau } from '@/shared/lib/niveaux'
import type { Role } from '@/shared/lib/roles'
import { LIENS_PARENTE, PROFILE_FORMS, libelleOption, notionsDuNiveau, type FieldDef } from './config'
import { LIEN_PARENTE_LABELS } from '@/shared/lib/libelles'
import { buildProfileSchema } from './schema'

interface Props {
  role: Role
  userEmail?: string
  onSubmit: (values: FieldValues) => Promise<void>
}

function defaultsFor(fields: FieldDef[]): FieldValues {
  const d: FieldValues = {}
  for (const f of fields) {
    if (f.type === 'multi') d[f.key] = []
    else if (f.type === 'checkbox') d[f.key] = false
    else if (f.type === 'children') d[f.key] = [{ lien_parente: '', email: '', attestation_autorite_parentale: false }]
    else if (!['readonly', 'cycle'].includes(f.type)) d[f.key] = ''
  }
  return d
}

/** Formulaire de profil d'un rôle, généré depuis config.ts, validé par schema.ts. */
export function ProfileForm({ role, userEmail, onSubmit }: Props) {
  const def = PROFILE_FORMS[role]
  const schema = useMemo(() => buildProfileSchema(role, userEmail), [role, userEmail])
  const { register, handleSubmit, control, watch, formState } = useForm<FieldValues>({
    resolver: zodResolver(schema),
    defaultValues: defaultsFor(def.fields),
  })
  const enfants = useFieldArray({ control, name: 'enfants' })
  const { errors, isSubmitting, submitCount } = formState
  const err = (path: string) => (get(errors, path) as { message?: string } | undefined)?.message

  const dn = watch('date_naissance') as string | undefined
  const niveau = watch('niveau') as string | undefined
  const mineur = !!dn && !Number.isNaN(new Date(dn).getTime()) && calculerAge(new Date(dn)) < 15

  const surErreur = () => requestAnimationFrame(() => document.querySelector('[role=alert]')?.scrollIntoView({ block: 'center' }))

  /** Le niveau a pu changer après le choix des notions : on n'envoie que celles de son programme. */
  const envoyer = (v: FieldValues) =>
    onSubmit(v.notions_a_renforcer ? { ...v, notions_a_renforcer: (v.notions_a_renforcer as string[]).filter((n) => notionsDuNiveau(v.niveau).includes(n)) } : v)

  function renderField(f: FieldDef) {
    const id = `f_${f.key.replaceAll('.', '_')}`
    const label = f.label + (f.required || f.type === 'checkbox' ? '' : ' (facultatif)')
    switch (f.type) {
      case 'readonly':
        return <p key={f.key}><b>{f.label} : </b>{f.text} <span className="text-sm text-muted">(lecture seule)</span></p>
      case 'cycle':
        return <p key={f.key}><b>{f.label} : </b><Chip>{niveau ? cycleDuNiveau(niveau as Niveau) : '—'}</Chip></p>
      case 'multi': {
        const options = f.key === 'notions_a_renforcer' ? notionsDuNiveau(niveau) : (f.options ?? [])
        return (
          <Controller
            key={f.key}
            control={control}
            name={f.key}
            render={({ field }) => (
              <MultiChoice
                legend={label}
                options={options.map((o) => libelleOption(f, o))}
                value={((field.value as string[]) ?? []).filter((o) => options.includes(o)).map((o) => libelleOption(f, o))}
                onChange={(libelles) => field.onChange(options.filter((o) => libelles.includes(libelleOption(f, o))))}
                hint={f.hint}
                error={err(f.key)}
              />
            )}
          />
        )
      }
      case 'checkbox':
        return (
          <CheckboxCard key={f.key} error={err(f.key)} {...register(f.key)}>
            {f.text}{f.required ? '' : ' (facultatif)'}
          </CheckboxCard>
        )
      case 'select':
        return (
          <Field key={f.key} label={label} htmlFor={id} hint={f.hint} error={err(f.key)}>
            <Select id={id} {...register(f.key)}>
              <option value="">Choisir</option>
              {(f.options ?? []).map((o) => <option key={o} value={o}>{libelleOption(f, o)}</option>)}
            </Select>
          </Field>
        )
      case 'textarea':
        return (
          <Field key={f.key} label={label} htmlFor={id} hint={f.hint} error={err(f.key)}>
            <Textarea id={id} rows={4} {...register(f.key)} />
          </Field>
        )
      case 'parentEmail':
        return mineur ? (
          <Field key={f.key} label={f.label} htmlFor={id} hint={f.hint} error={err('email_parent')}>
            <Input id={id} type="email" {...register('email_parent')} />
          </Field>
        ) : null
      case 'children':
        return (
          <fieldset key={f.key} className="m-0 min-w-0 border-0 p-0">
            <legend className="mb-2 p-0 text-sm font-bold">{f.label}</legend>
            <div className="flex flex-col gap-3">
              {enfants.fields.map((item, i) => (
                <Card key={item.id} className="!p-4">
                  <p className="mb-3 font-extrabold">Enfant {i + 1}</p>
                  <div className="flex flex-col gap-3">
                    <Field label="Lien avec l'enfant" htmlFor={`kl${i}`} error={err(`enfants.${i}.lien_parente`)}>
                      <Select id={`kl${i}`} {...register(`enfants.${i}.lien_parente`)}>
                        <option value="">Choisir</option>
                        {LIENS_PARENTE.map((o) => <option key={o} value={o}>{LIEN_PARENTE_LABELS[o]}</option>)}
                      </Select>
                    </Field>
                    <Field label="E-mail du compte de l'enfant" htmlFor={`ke${i}`} error={err(`enfants.${i}.email`)}>
                      <Input id={`ke${i}`} type="email" {...register(`enfants.${i}.email`)} />
                    </Field>
                    <CheckboxCard error={err(`enfants.${i}.attestation_autorite_parentale`)} {...register(`enfants.${i}.attestation_autorite_parentale`)}>
                      Je certifie être titulaire de l'autorité parentale sur cet enfant ou habilité à agir pour lui.
                    </CheckboxCard>
                    {i > 0 && <p><Button variant="secondary" size="sm" onClick={() => enfants.remove(i)}>Retirer cet enfant</Button></p>}
                  </div>
                </Card>
              ))}
            </div>
            {err(f.key) && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{err(f.key)}</p>}
            <p className="mt-3"><Button variant="secondary" size="sm" onClick={() => enfants.append({ lien_parente: '', email: '', attestation_autorite_parentale: false })}>Ajouter un autre enfant</Button></p>
          </fieldset>
        )
      default:
        return (
          <Field key={f.key} label={label} htmlFor={id} hint={f.hint} error={err(f.key)}>
            <Input
              id={id}
              type={f.type}
              inputMode={f.type === 'number' ? 'numeric' : undefined}
              max={f.type === 'date' ? new Date().toISOString().slice(0, 10) : undefined}
              min={f.type === 'number' ? f.min : undefined}
              maxLength={f.type === 'number' ? undefined : f.max}
              {...register(f.key)}
            />
          </Field>
        )
    }
  }

  return (
    <form onSubmit={handleSubmit(envoyer, surErreur)} noValidate className="flex flex-col gap-[18px]">
      {def.fields.map(renderField)}
      {submitCount > 0 && Object.keys(errors).length > 0 && (
        <p role="alert" className="text-sm font-semibold text-danger-ink">Corrigez les champs signalés avant d'enregistrer.</p>
      )}
      <div><Button type="submit" disabled={isSubmitting}>Enregistrer mon profil</Button></div>
    </form>
  )
}
