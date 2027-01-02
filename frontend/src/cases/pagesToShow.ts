/** The first page, the last, and the ones around this page. Few enough to fit on a phone. */
export function pagesToShow(page: number, pages: number): number[] {
  const wanted = [1, page - 1, page, page + 1, pages]
  const inRange = wanted.filter((shown) => shown >= 1 && shown <= pages)
  return [...new Set(inRange)].toSorted((one, other) => one - other)
}
