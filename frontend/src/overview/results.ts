import { ASTROCYTOMA, GLIOBLASTOMA, OLIGODENDROGLIOMA } from './tumorTypes.ts'

/** A share of patients named correctly, in percent, with its likely range (95%). */
interface Score {
  percent: number
  low: number
  high: number
}

interface Result {
  title: string
  about: string
  /** In the same order as MODEL_NAMES. */
  scores: [Score, Score, Score]
}

export const MODEL_NAMES = ['Measurements', 'DenseNet-121', 'ResNet-18'] as const

const score = (percent: number, low: number, high: number): Score => ({ percent, low, high })

/** Measured in experiments 004 and 005, on development patients only. Copy new ones from there. */
export const RESULTS: Result[] = [
  {
    title: 'Average of the three types',
    about: '774 patients. Guessing scores 33%.',
    scores: [score(69, 64, 74), score(67, 62, 72), score(58, 53, 63)],
  },
  {
    title: GLIOBLASTOMA,
    about: '585 patients',
    scores: [score(90, 87, 92), score(92, 89, 94), score(92, 89, 94)],
  },
  {
    title: ASTROCYTOMA,
    about: '129 patients',
    scores: [score(68, 60, 76), score(67, 59, 75), score(57, 49, 66)],
  },
  {
    title: OLIGODENDROGLIOMA,
    about: '60 patients',
    scores: [score(50, 38, 62), score(42, 30, 54), score(25, 16, 37)],
  },
]
