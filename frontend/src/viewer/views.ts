export type ViewName = 'above' | 'front' | 'side' | '3d'

interface View {
  name: ViewName
  label: string
}

/** The four pictures of a head, in the order they are listed. */
export const VIEWS: View[] = [
  { name: 'above', label: 'From above' },
  { name: 'front', label: 'From the front' },
  { name: 'side', label: 'From the side' },
  { name: '3d', label: 'In 3D' },
]

/** The large picture's name, then the other three from top to bottom. */
export const arrange = (large: ViewName): ViewName[] => [
  large,
  ...VIEWS.map(({ name }) => name).filter((name) => name !== large),
]

/** Which number of a spot: toward the patient's right, front or top. */
export type Axis = 0 | 1 | 2

interface Cut {
  axis: Axis
  /** Every scan we accept has this many slices this way, 1 mm apart. */
  slices: number
  countedFrom: string
}

const UPWARDS: Cut = { axis: 2, slices: 155, countedFrom: 'the bottom of the head' }

/** How the slider cuts the head while this view is large. */
export const CUTS: Record<ViewName, Cut> = {
  above: UPWARDS,
  front: { axis: 1, slices: 240, countedFrom: 'the back of the head' },
  side: { axis: 0, slices: 240, countedFrom: 'the patient’s left' },
  // No slice shows in 3D, so the slider keeps moving the picture from above.
  '3d': UPWARDS,
}

// A slice is named by its number, and cut through its middle.
export const sliceIn = ({ slices }: Cut, place: number) => Math.round(place * slices + 0.5)
export const placeOf = ({ slices }: Cut, slice: number) => (slice - 0.5) / slices
