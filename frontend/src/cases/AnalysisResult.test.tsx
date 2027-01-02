import { act, cleanup, screen, within } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import type { Analysis, Case, Result } from '../api/types.ts'
import { analysisWith, fakeApi, reply, scanOf, WAITING_CASE } from './testing/fakeApi.ts'
import { showCasePage, stepRows } from './testing/renderCase.ts'

const NOT_A_DIAGNOSIS = 'This isn’t a diagnosis. A doctor must confirm it with a tissue test.'
const NAMED: Analysis = {
  ...analysisWith('done', 'done', 'done', 'done'),
  finished_at: '2027-01-02T09:32:00Z',
  volume_ml: 41.96,
  model_answers: [
    { model: 'radiomics', glioblastoma: 0.86, astrocytoma: 0.09, oligodendroglioma: 0.05 },
    { model: 'densenet', glioblastoma: 0.82, astrocytoma: 0.12, oligodendroglioma: 0.06 },
  ],
  result: 'glioblastoma',
  confidence: 0.82,
  size_limit_ml: 8.3,
  explanation: 'The words the API sent.',
}
const UNCERTAIN: Analysis = { ...NAMED, result: 'uncertain', confidence: null }
const DISAGREE: Analysis = {
  ...UNCERTAIN,
  uncertain_because: 'models_disagree',
  model_answers: [
    { model: 'radiomics', glioblastoma: 0.52, astrocytoma: 0.41, oligodendroglioma: 0.07 },
    { model: 'densenet', glioblastoma: 0.38, astrocytoma: 0.55, oligodendroglioma: 0.07 },
  ],
}
const NOT_SURE: Analysis = {
  ...UNCERTAIN,
  uncertain_because: 'not_sure_enough',
  model_answers: [
    { model: 'radiomics', glioblastoma: 0.33, astrocytoma: 0.55, oligodendroglioma: 0.12 },
    { model: 'densenet', glioblastoma: 0.4, astrocytoma: 0.48, oligodendroglioma: 0.12 },
  ],
}
const TOO_SMALL: Analysis = { ...UNCERTAIN, uncertain_because: 'too_small', volume_ml: 5.1 }

async function open(analysis: Analysis, changes: Partial<Case> = {}) {
  const shown: Case = { ...WAITING_CASE, status: 'done', analysis, ...changes }
  fakeApi().mockImplementation(() => reply(200, shown))
  showCasePage(shown.id)
  await screen.findByRole('list', { name: 'Steps' })
}

const resultWords = () => document.querySelector('.analysis-now')?.textContent

/** The part of a step's row that opens and closes. */
function detailsOf(name: string) {
  const details = screen.getByText(name, { selector: '.step-name' }).closest('details')
  if (!details) {
    throw new Error(`${name} doesn’t open`)
  }
  return details
}

/** What a model's list says, row by row. */
const rowsOf = (model: string) =>
  within(screen.getByRole('list', { name: `How sure ${model} is` }))
    .getAllByRole('listitem')
    .map((row) => row.textContent)

const press = (name: string) => act(() => detailsOf(name).querySelector('summary')?.click())

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

test.each<[Result, string]>([
  ['glioblastoma', 'Glioblastoma, IDH-wildtype'],
  ['astrocytoma', 'Astrocytoma, IDH-mutant'],
  ['oligodendroglioma', 'Oligodendroglioma'],
])('a named type has its confidence, size, explanation and release: %s', async (result, name) => {
  await open({ ...NAMED, result })

  expect(screen.getByRole('heading', { level: 2 }).textContent).toBe(name)
  expect(resultWords()).toBe(
    `${name}82% confident. About 42 ml in size.The words the API sent.${NOT_A_DIAGNOSIS}Result from release 1.`,
  )
  expect(stepRows()).toEqual([
    'Check scans All four line up',
    'Find tumor 42 ml outlined',
    'Identify type Both models agree',
  ])
})

test.each<[string, Analysis, string]>([
  ['the models disagree', DISAGREE, 'The models disagree'],
  ['not sure enough', NOT_SURE, 'Not sure enough'],
  ['too small', TOO_SMALL, 'Too small to name'],
])('an uncertain result gives its reason and no confidence: %s', async (_, analysis, row) => {
  await open(analysis)

  expect(resultWords()).toBe(
    `UncertainThe words the API sent.${NOT_A_DIAGNOSIS}Result from release 1.`,
  )
  expect(stepRows().at(-1)).toBe(`Identify type ${row}`)
})

test('a made-up result says so beside its release', async () => {
  await open({ ...NAMED, release: 0, made_up: 'everything' })

  expect(screen.getByText('Made-up values. Result from release 0.')).toBeTruthy()
  // Nothing in Check scans comes from a model.
  expect(detailsOf('Check scans').textContent).not.toContain('Made-up')
  expect(detailsOf('Find tumor').textContent).toContain('Made-up values.')
  expect(detailsOf('Identify type').textContent).toContain('Made-up values.')
})

test('a real outline with a made-up type says which is which', async () => {
  await open({ ...NAMED, release: -1, made_up: 'type' })

  expect(
    screen.getByText(
      'The outline is from a real model. The tumor type is made up. Result from the trial models.',
    ),
  ).toBeTruthy()
  expect(detailsOf('Find tumor').textContent).not.toContain('Made-up')
  expect(detailsOf('Identify type').textContent).toContain('Made-up values.')
})

test('finding nothing with the trial models has nothing made up', async () => {
  await open({ ...NAMED, result: 'no_tumor_detected', release: -1, made_up: 'type' })

  expect(screen.getByText('Result from the trial models.')).toBeTruthy()
})

test('steps open in place, several at once, and close again', async () => {
  await open(NAMED)
  expect(detailsOf('Check scans').open).toBe(false)

  press('Check scans')
  press('Identify type')
  expect(detailsOf('Check scans').open).toBe(true)
  expect(detailsOf('Find tumor').open).toBe(false)
  expect(detailsOf('Identify type').open).toBe(true)

  press('Check scans')
  expect(detailsOf('Check scans').open).toBe(false)
  expect(detailsOf('Identify type').open).toBe(true)
})

test('Identify type shows how sure each model is of every type', async () => {
  await open(NAMED)
  press('Identify type')

  expect(rowsOf('Radiomics')).toEqual([
    'Glioblastoma 86%',
    'Astrocytoma 9%',
    'Oligodendroglioma 5%',
  ])
  expect(rowsOf('DenseNet-121')).toEqual([
    'Glioblastoma 82%',
    'Astrocytoma 12%',
    'Oligodendroglioma 6%',
  ])
})

test.each<[Analysis, string]>([
  [
    DISAGREE,
    'Radiomics points to glioblastoma and DenseNet-121 points to astrocytoma, so the result is “Uncertain”.',
  ],
  [
    NOT_SURE,
    'Both point to astrocytoma, but not strongly enough to name it, so the result is “Uncertain”.',
  ],
])('Identify type says why no type was named, beside both answers', async (analysis, why) => {
  await open(analysis)
  press('Identify type')

  expect(screen.getByText(why)).toBeTruthy()
  expect(screen.getByRole('list', { name: 'How sure DenseNet-121 is' })).toBeTruthy()
})

test('a tumor too small to name gives the limit, and not answers that can’t be trusted', async () => {
  await open(TOO_SMALL)
  press('Identify type')

  expect(
    screen.getByText(
      'The outline is about 5 ml. The smallest tumor our models learned from was 8.3 ml, so their answers can’t be trusted here.',
    ),
  ).toBeTruthy()
  expect(screen.queryByText('How sure each model is')).toBeNull()
})

test('with no tumor region, the steps that ran open and the skipped one doesn’t', async () => {
  const nothing = analysisWith('done', 'done', 'skipped', 'done')
  await open({ ...nothing, result: 'no_tumor_detected' })
  press('Find tumor')

  expect(detailsOf('Find tumor').textContent).toContain('It can still miss one.')
  expect(screen.getByText('Identify type').closest('details')).toBeNull()
})

test('one sample scan is enough for the sample label beside the result', async () => {
  await open(NAMED, { scans: [{ ...scanOf('t1'), is_sample: true }, scanOf('t2')] })
  expect(screen.getByText('Sample patient.')).toBeTruthy()

  cleanup()
  await open(NAMED)
  expect(screen.queryByText('Sample patient.')).toBeNull()
})

test('between its two steps, Identify type is done and names nothing yet', async () => {
  const explaining = analysisWith('done', 'done', 'done', 'running')
  await open({ ...explaining, model_answers: NAMED.model_answers }, { status: 'analyzing' })

  expect(stepRows()).toContain('Identify type Done')
  expect(document.querySelector('details')).toBeNull()
})
