import { EnonceQuiz } from '@/shared/components/TexteMath'
import type { QuestionPosee } from '@/shared/api/types'

/** Réponses d'un QCM ; `choix` : positions cochées, à partir de 0. */
export function ChoixQcm({ question, choix, onChange }: { question: QuestionPosee; choix: number[]; onChange: (choix: number[]) => void }) {
  const basculer = (k: number) =>
    onChange(!question.plusieurs_reponses ? [k] : choix.includes(k) ? choix.filter((x) => x !== k) : [...choix, k])
  return (
    <div className="flex flex-col gap-3">
      {question.options?.map((o, k) => (
        <label key={k} className="flex cursor-pointer items-center gap-3.5 rounded-xl border-2 border-line bg-surface px-[18px] py-4 text-lg font-semibold has-[:checked]:border-brand has-[:checked]:bg-tint">
          <input
            type={question.plusieurs_reponses ? 'checkbox' : 'radio'}
            name="reponse"
            className="h-5 w-5 accent-brand"
            checked={choix.includes(k)}
            onChange={() => basculer(k)}
          />
          <span className="text-brand">{'ABCDEFGH'[k]}.</span> <EnonceQuiz texte={o} />
        </label>
      ))}
    </div>
  )
}
