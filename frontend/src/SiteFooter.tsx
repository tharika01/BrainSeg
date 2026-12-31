export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="wrap">
        The scan and tumor outline on the Overview are real: patient 0103 from{' '}
        <a href="https://doi.org/10.7937/tcia.bdgf-8v37">UCSF-PDGM</a>,{' '}
        <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>, cropped, with
        brightness adjusted. The outline is the dataset’s own, not the work of a BrainSeg model. Not
        for medical use.
      </div>
    </footer>
  )
}
