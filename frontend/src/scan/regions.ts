type Rgb = [number, number, number]

export interface RegionColors {
  core: Rgb
  active: Rgb
  swelling: Rgb
}

/** Reads a six-digit hex color from tokens.css, for drawing where CSS can't reach. */
export function tokenColor(name: string): Rgb {
  const hex = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  const channel = (start: number) => Number.parseInt(hex.slice(start, start + 2), 16)
  return [channel(1), channel(3), channel(5)]
}

export function regionColors(): RegionColors {
  return {
    core: tokenColor('--region-core'),
    active: tokenColor('--region-active'),
    swelling: tokenColor('--region-swelling'),
  }
}
