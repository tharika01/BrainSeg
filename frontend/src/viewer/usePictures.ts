import type { Scan, ScanType } from '../api/types.ts'
import { type Download, useDownload } from './useDownload.ts'
import { useDrawing, useHeadView } from './useHeadView.ts'

export interface Files {
  scans: Scan[]
  /** Null until the tumor has been found, and when there is none. */
  outlineUrl: string | null
}

/** Something that couldn't be loaded, and how to ask for it again. */
export interface Problem {
  isRetrying: boolean
  onRetry: () => void
}

type Drawing = ReturnType<typeof useDrawing>
type Loading = ReturnType<typeof useHeadView>['loading']

/** Ask again for whatever is missing: the code that draws, the scan, or both. */
function retry(loading: Loading, scan: Download, hasNoScan: boolean): Problem {
  return {
    isRetrying: loading.isAsking || scan.isAsking,
    onRetry() {
      if (loading.hasFailed) {
        loading.tryAgain()
      }
      if (hasNoScan) {
        scan.tryAgain()
      }
    },
  }
}

/** Whether this scan is the one drawn, with no outline over it that belongs to another analysis. */
function isDrawn(drawn: Drawing, scan: Download, outline: Download) {
  // After a rerun, the last outline stays drawn until the scan has been drawn without it.
  const hasOldOutline = drawn?.outline !== undefined && drawn.outline !== outline.file
  return scan.file !== undefined && drawn?.scan === scan.file && !hasOldOutline
}

function scanState(drawn: Drawing, scan: Download, outline: Download, loading: Loading) {
  const isLatest = isDrawn(drawn, scan, outline)
  const isUnreadable = isLatest && drawn?.isUnreadable === true
  const hasNoScan = scan.hasFailed || isUnreadable
  return {
    isShown: isLatest && !isUnreadable,
    problem: loading.hasFailed || hasNoScan ? retry(loading, scan, hasNoScan) : undefined,
  }
}

function outlineState(drawn: Drawing, outline: Download) {
  const isLatest = outline.file !== undefined && drawn?.outline === outline.file
  const isUnreadable = isLatest && drawn.hasOutline === false
  const problem: Problem = { isRetrying: outline.isAsking, onRetry: outline.tryAgain }
  return {
    isShown: isLatest && drawn.hasOutline === true,
    problem: outline.hasFailed || isUnreadable ? problem : undefined,
  }
}

/** Fetch the chosen scan and the outline, draw them, and say what is on screen. */
export function usePictures(
  { scans, outlineUrl }: Files,
  chosen: ScanType,
  onUnavailable: () => void,
) {
  const scan = useDownload(scans.find(({ scan_type: type }) => type === chosen)?.file_url ?? null)
  const outline = useDownload(outlineUrl)
  const { place, view, loading } = useHeadView(onUnavailable)
  const drawn = useDrawing(view, scan.file, outline.file)
  const shownScan = scanState(drawn, scan, outline, loading)
  const shownOutline = outlineState(drawn, outline)

  return {
    place,
    view,
    isShown: shownScan.isShown,
    hasOutline: shownScan.isShown && shownOutline.isShown,
    widest: drawn?.widest,
    scanProblem: shownScan.problem,
    outlineProblem: shownOutline.problem,
  }
}
