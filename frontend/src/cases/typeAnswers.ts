import type { ModelAnswer } from '../api/types.ts'

type TumorType = Exclude<keyof ModelAnswer, 'model'>

export const MODEL_NAMES: Record<ModelAnswer['model'], string> = {
  radiomics: 'Radiomics',
  densenet: 'DenseNet-121',
}

/** The three types in the order every list shows them. */
export const TYPES: { type: TumorType; name: string }[] = [
  { type: 'glioblastoma', name: 'Glioblastoma' },
  { type: 'astrocytoma', name: 'Astrocytoma' },
  { type: 'oligodendroglioma', name: 'Oligodendroglioma' },
]

/** The type a model is surest of. The API decides the result: this only names what it compared. */
export function likeliestType(answer: ModelAnswer): TumorType {
  const surest = Math.max(...TYPES.map(({ type }) => answer[type]))
  return TYPES.find(({ type }) => answer[type] === surest)?.type ?? 'glioblastoma'
}
