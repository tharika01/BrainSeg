import { ASTROCYTOMA, GLIOBLASTOMA, OLIGODENDROGLIOMA } from '../tumorTypes.ts'

/** A share of patients named correctly, in percent, with its likely range (95%). */
export interface Score {
  percent: number
  low: number
  high: number
}

export const MODEL_NAMES = ['Measurements', 'DenseNet-121', 'ResNet-18'] as const
export type ModelName = (typeof MODEL_NAMES)[number]

interface ScoreGroup {
  title: string
  about: string
  scores: Record<ModelName, Score>
}

const score = (percent: number, low: number, high: number): Score => ({ percent, low, high })

/** Measured in experiments 004 and 005, on development patients only. Copy new ones from there. */
export const SCORE_GROUPS: ScoreGroup[] = [
  {
    title: 'Average of the three types',
    about: '774 patients. Guessing scores 33%.',
    scores: {
      Measurements: score(69, 64, 74),
      'DenseNet-121': score(67, 62, 72),
      'ResNet-18': score(58, 53, 63),
    },
  },
  {
    title: GLIOBLASTOMA,
    about: '585 patients',
    scores: {
      Measurements: score(90, 87, 92),
      'DenseNet-121': score(92, 89, 94),
      'ResNet-18': score(92, 89, 94),
    },
  },
  {
    title: ASTROCYTOMA,
    about: '129 patients',
    scores: {
      Measurements: score(68, 60, 76),
      'DenseNet-121': score(67, 59, 75),
      'ResNet-18': score(57, 49, 66),
    },
  },
  {
    title: OLIGODENDROGLIOMA,
    about: '60 patients',
    scores: {
      Measurements: score(50, 38, 62),
      'DenseNet-121': score(42, 30, 54),
      'ResNet-18': score(25, 16, 37),
    },
  },
]

/** DenseNet-121 on UTSW's patients, from experiment 006. The average of the three types. */
export const NEW_HOSPITAL = {
  patients: 403,
  learnedFromBoth: score(66, 60, 72),
  learnedFromOther: score(53, 49, 58),
}
