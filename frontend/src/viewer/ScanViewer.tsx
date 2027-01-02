import { type RefObject, useEffect, useState } from 'react'
import type { ScanType } from '../api/types.ts'
import { FilmNote } from './FilmNote.tsx'
import { type OutlineLook, OutlineTools, ScanButtons } from './ScanTools.tsx'
import { nameOf } from './scanOrder.ts'
import { TurnPad } from './TurnPad.tsx'
import { canDrawIn3D } from './useHeadView.ts'
import { type Files, usePictures } from './usePictures.ts'
import './viewer.css'

// Every scan we accept has this many slices from bottom to top, 1 mm apart.
const SLICES = 155
const MIDDLE = 0.5
// A slice is named by its number, and cut through its middle.
const sliceAt = (height: number) => Math.round(height * SLICES + 0.5)
const heightOf = (slice: number) => (slice - 0.5) / SLICES

interface ViewsProps {
  place: RefObject<HTMLDivElement | null>
  /** What a screen reader says the pictures are. */
  description: string
  isShown: boolean
  /** What to say while there is no picture. */
  waiting: string
  onTurn: (sideways: number, upwards: number) => void
}

/** The four pictures are one drawing, with their names laid over it. */
function Views({ place, description, isShown, waiting, onTurn }: ViewsProps) {
  return (
    <div className="four-views">
      {/* Hidden until the chosen scan is the one drawn, so no scan shows under another's name. */}
      <div ref={place} className={isShown ? 'scan-drawing' : 'scan-drawing hidden'} />
      <div className="one-view">
        <span>From above</span>
      </div>
      <div className="one-view">
        <span>From the front</span>
      </div>
      <div className="one-view">
        <span>From the side</span>
      </div>
      <TurnPad onTurn={onTurn} />
      <p className="only-heard">{isShown && description}</p>
      <output className="film-loading">{!isShown && waiting}</output>
    </div>
  )
}

function SliceSlider({ slice, onMove }: { slice: number; onMove: (slice: number) => void }) {
  return (
    <label className="slice-slider">
      Slice
      <input
        type="range"
        min={1}
        max={SLICES}
        value={slice}
        aria-valuetext={`${slice} of ${SLICES}, counted from the bottom of the head`}
        onChange={(event) => onMove(event.target.valueAsNumber)}
      />
    </label>
  )
}

/** Keep the drawing at the chosen slice and outline strength. Neither asks the API anything. */
function useControls({ view, widest }: ReturnType<typeof usePictures>) {
  const [look, setLook] = useState<OutlineLook>({ isOn: true, percent: 100 })
  const [chosenSlice, setChosenSlice] = useState<number>()

  // Until someone moves the slider, show the slice with the most tumor in it. Otherwise the
  // outline could appear where nobody is looking.
  const [x, y, height] = widest ?? [MIDDLE, MIDDLE, MIDDLE]
  const slice = chosenSlice ?? sliceAt(height)
  useEffect(() => view?.goTo([x, y, heightOf(slice)]), [view, x, y, slice])
  const strength = look.isOn ? look.percent / 100 : 0
  useEffect(() => view?.setStrength(strength), [view, strength])

  return { look, setLook, slice, setSlice: setChosenSlice, isOutlineSeen: strength > 0 }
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

function Viewer({ onUnavailable, ...files }: Files & { onUnavailable: () => void }) {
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
      </div>
      <Views
        place={pictures.place}
        description={`Pictures of the ${name} scan${withOutline}.`}
        isShown={pictures.isShown}
        waiting={pictures.scanProblem ? '' : `Loading ${name}…`}
        onTurn={(sideways, upwards) => view?.turn(sideways, upwards)}
      />
      <SliceSlider slice={controls.slice} onMove={controls.setSlice} />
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
  return (
    <section className="scan-viewer" aria-label="Scan viewer">
      {canDraw ? (
        <Viewer {...files} onUnavailable={() => setCanDraw(false)} />
      ) : (
        <p>
          This browser can’t show the scan in 3D. Everything else on this page still works. To see
          the scan, try another browser or computer.
        </p>
      )}
    </section>
  )
}
