import { Link, type LinkProps } from 'react-router-dom'
import type { ButtonHTMLAttributes } from 'react'

type Variant = 'primary' | 'secondary' | 'ghost'
type Size = 'md' | 'sm'

const base = 'inline-flex min-h-[44px] items-center justify-center rounded-[10px] border-2 font-bold no-underline disabled:cursor-not-allowed disabled:opacity-50'
const variants: Record<Variant, string> = {
  primary: 'border-brand bg-brand text-brand-ink hover:bg-brand/90 hover:text-brand-ink',
  secondary: 'border-brand bg-surface text-brand hover:bg-tint hover:text-brand',
  ghost: 'border-transparent bg-transparent text-brand hover:underline',
}
const sizes: Record<Size, string> = { md: 'px-5 py-3 text-[15px]', sm: 'min-h-[40px] px-3.5 py-2 text-sm' }

export function buttonClasses(variant: Variant = 'primary', size: Size = 'md', extra = '') {
  return `${base} ${variants[variant]} ${sizes[size]} ${extra}`
}

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size }
export function Button({ variant = 'primary', size = 'md', className = '', type = 'button', ...props }: ButtonProps) {
  return <button type={type} className={buttonClasses(variant, size, className)} {...props} />
}

type ButtonLinkProps = LinkProps & { variant?: Variant; size?: Size }
export function ButtonLink({ variant = 'primary', size = 'md', className = '', ...props }: ButtonLinkProps) {
  return <Link className={buttonClasses(variant, size, className)} {...props} />
}
