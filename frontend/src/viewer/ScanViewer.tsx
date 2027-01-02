import { type RefObject, useEffect, useState } from 'react'
import type { ScanType } from '../api/types.ts'
import { FilmNote } from './FilmNote.tsx'
import { type OutlineLook, OutlineTools, ScanButtons } from './ScanTools.tsx'
import { nameOf } from './scanOrder.ts'
import { TurnPad } from './TurnPad.tsx'
import { canDrawIn3D } from './useHeadView.ts'
import { useFullScreen } from './useFullScreen.ts'
import { type Files, usePictures } from './usePictures.ts'
import { arrange, type Axis, CUTS, placeOf, sliceIn, type ViewName, VIEWS } from './views.ts'
import type { Spot } from './widestSpot.ts'
import './viewer.css'

const MIDDLE: Spot = [0.5, 0.5, 0.5]

interface ViewsProps {
  place: RefObject<HTMLDivElement | null>
  /** What a screen reader says the pictures are. */
  description: string
  isShown: boolean
  /** What to say while there is no picture. */
  waiting: string
  large: ViewName
  onEnlarge: (name: ViewName) => void
  onTurn: (sideways: number, upwards: number) => void
}

const labelOf = (wanted: ViewName) => VIEWS.find(({ name }) => name === wanted)?.label

/** The four pictures are one drawing, with their names laid over it. */
function Views({ place, description, isShown, waiting, large, onEnlarge, onTurn }: ViewsProps) {
  const [, ...others] = arrange(large)
  return (
    <div className="four-views">
      {/* Hidden until the chosen scan is the one drawn, so no scan shows under another's name. */}
      <div ref={place} className={isShown ? 'scan-drawing' : 'scan-drawing hidden'} />
      {large === '3d' ? (
        <TurnPad onTurn={onTurn} />
      ) : (
        <div className="one-view large">
          <span>{labelOf(large)}</span>
        </div>
      )}
      {/* Keyed by place, so the keyboard focus stays where someone pressed. */}
      {others.map((name, row) => (
        <button
          // oxlint-disable-next-line react/no-array-index-key -- the three places never change, only what they show
          key={row}
          type="button"
          className={`one-view small-${row + 1}`}
          title="Show larger"
          onClick={() => onEnlarge(name)}
        >
          <span>{labelOf(name)}</span>
          <span className="only-heard">, show larger</span>
        </button>
      ))}
      <p className="only-heard">{isShown && description}</p>
      <output className="film-loading">{!isShown && waiting}</output>
    </div>
  )
}

interface SliderProps {
  large: ViewName
  /** From 0 to 1, in the direction this view moves through. */
  place: number
  onMove: (place: number) => void
}

function SliceSlider({ large, place, onMove }: SliderProps) {
  const cut = CUTS[large]
  const slice = sliceIn(cut, place)
  return (
    <label className="slice-slider">
      Slice
      <input
        type="range"
        min={1}
        max={cut.slices}
        value={slice}
        aria-valuetext={`${slice} of ${cut.slices}, counted from ${cut.countedFrom}`}
        onChange={(event) => onMove(placeOf(cut, event.target.valueAsNumber))}
      />
    </label>
  )
}

/** Keep the drawing at the chosen slices, view and strength. None of them asks the API anything. */
function useControls({ view, widest }: ReturnType<typeof usePictures>) {
  const [look, setLook] = useState<OutlineLook>({ isOn: true, percent: 100 })
  const [large, setLarge] = useState<ViewName>('above')
  // By direction, because each large view moves through only one of the three.
  const [chosen, setChosen] = useState<Partial<Record<Axis, number>>>({})

  // Until someone moves the slider, show the slices with the most tumor in them. Otherwise the
  // outline could appear where nobody is looking.
  const start = widest ?? MIDDLE
  const [x, y, height] = [chosen[0] ?? start[0], chosen[1] ?? start[1], chosen[2] ?? start[2]]
  useEffect(() => view?.goTo([x, y, height]), [view, x, y, height])
  useEffect(() => view?.enlarge(large), [view, large])
  const strength = look.isOn ? look.percent / 100 : 0
  useEffect(() => view?.setStrength(strength), [view, strength])

  return {
    look,
    setLook,
    large,
    setLarge,
    place: [x, y, height][CUTS[large].axis] ?? 0,
    move: (place: number) => setChosen({ ...chosen, [CUTS[large].axis]: place }),
    isOutlineSeen: strength > 0,
  }
}

/** What couldn't be loaded, if anything. */
function Problems({ scanProblem, outlineProblem }: ReturnType<typeof usePictures>) {
  return (
    <>
      {scanProblem && <FilmNote message="We couldn’t load the scan." problem={scanProblem} />}
      {outlineProblem && (
        <FilmNote message="We couldn’t load the outline." problem={outlineProblem} />
      )}
    </>
  )
}

interface ViewerProps extends Files {
  fullScreen: Omit<ReturnType<typeof useFullScreen>, 'element'>
  onUnavailable: () => void
}

function Viewer({ fullScreen, onUnavailable, ...files }: ViewerProps) {
  const [chosen, setChosen] = useState<ScanType>('t1_contrast')
  const pictures = usePictures(files, chosen, onUnavailable)
  const { view, hasOutline } = pictures
  const controls = useControls(pictures)

  const name = nameOf(chosen)
  const withOutline = hasOutline && controls.isOutlineSeen ? ', with the tumor outline' : ''
  return (
    <>
      <div className="film-tools">
        <ScanButtons chosen={chosen} onChoose={setChosen} />
        {hasOutline && <OutlineTools look={controls.look} onChange={controls.setLook} />}
        <button type="button" className="full-screen" onClick={fullScreen.toggle}>
          {fullScreen.isFull ? 'Exit full screen' : 'Full screen'}
        </button>
      </div>
      <Views
        place={pictures.place}
        description={`Pictures of the ${name} scan${withOutline}.`}
        isShown={pictures.isShown}
        waiting={pictures.scanProblem ? '' : `Loading ${name}…`}
        large={controls.large}
        onEnlarge={controls.setLarge}
        onTurn={(sideways, upwards) => view?.turn(sideways, upwards)}
      />
      <SliceSlider large={controls.large} place={controls.place} onMove={controls.move} />
      {hasOutline && (
        <p className="outline-key">
          <i />
          Tumor outline
        </p>
      )}
      <Problems {...pictures} />
      {/* headView.ts draws it this way round. */}
      <p className="sides">
        From above and from the front, the patient’s left is on your right, as doctors see scans.
      </p>
    </>
  )
}

/** The scan in 3D with the tumor outline over it, or why this browser can't show them. */
export function ScanViewer(files: Files) {
  const [canDraw, setCanDraw] = useState(canDrawIn3D)
  const { element, ...fullScreen } = useFullScreen<HTMLElement>()
  return (
    <section
      ref={element}
      className={`scan-viewer ${fullScreen.isFull ? 'full' : ''}`}
      aria-label="Scan viewer"
    >
      {canDraw ? (
        <Viewer {...files} fullScreen={fullScreen} onUnavailable={() => setCanDraw(false)} />
      ) : (
        <p>
          This browser can’t show the scan in 3D. Everything else on this page still works. To see
          the scan, try another browser or computer.
        </p>
      )}
    </section>
  )
}
