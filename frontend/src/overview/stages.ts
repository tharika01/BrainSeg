import type { BrainView } from '../brain3d/view.ts'
import { type SampleScan, tumorVolumeMl } from '../scan/sampleScan.ts'

export interface Stage {
  name: string
  text: string
  view: BrainView
}

/** The hero's four steps. Without a scan they still explain, but give no measurement. */
export function heroStages(scan?: SampleScan): Stage[] {
  const measured = scan ? `: ${tumorVolumeMl(scan).toFixed(0)} ml here` : ''
  // Cuts the brain at the slice through the middle of the tumor.
  const cut = scan ? (scan.tumorCenter[2] + 1) / scan.size[2] : 0.5

  return [
    {
      name: 'Read the scan',
      text: 'Four MRI scans stack into one 3D picture of the brain.',
      view: { cut: 1, glass: 0, tumor: 0, zoom: 1 },
    },
    {
      name: 'Find the tumor',
      text: 'A model will check every point and outline what looks abnormal.',
      view: { cut, glass: 0, tumor: 1, zoom: 1 },
    },
    {
      name: 'See it in 3D',
      text: `The outline becomes a shape we can measure${measured}.`,
      view: { cut: 1, glass: 1, tumor: 1, zoom: 1 },
    },
    {
      name: 'Identify the type',
      text: 'Two more models will study just this area and compare it with known tumors.',
      view: { cut: 1, glass: 1, tumor: 1, zoom: 1.9 },
    },
  ]
}
