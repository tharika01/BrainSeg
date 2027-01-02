import { useSampleScan } from '../scan/useSampleScan.ts'
import { useTitle } from '../useTitle.ts'
import { Hero } from './Hero.tsx'
import { HowItWorks } from './HowItWorks.tsx'
import { JumpNav } from './JumpNav.tsx'
import { Limits } from './Limits.tsx'
import './overview.css'
import { TheData } from './TheData.tsx'
import { TheModels } from './TheModels.tsx'

export function OverviewPage() {
  const scan = useSampleScan()
  useTitle('BrainSeg')

  return (
    <div id="overview">
      <Hero scan={scan} />
      <JumpNav />
      <HowItWorks scan={scan} />
      <TheData />
      <TheModels />
      <Limits />
      <section className="wrap band" aria-labelledby="try-title">
        <h2 id="try-title">Try it on a scan</h2>
        <p className="lead">
          You can’t yet. Once the analysis is built, you will start it from Cases, with a sample
          patient to watch every step run.
        </p>
        <a className="button main-button" href="#cases">
          Go to Cases
        </a>
      </section>
    </div>
  )
}
