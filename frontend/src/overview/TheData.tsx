import type { CSSProperties } from 'react'
import { ASTROCYTOMA, GLIOBLASTOMA, OLIGODENDROGLIOMA } from './tumorTypes.ts'

// Scans with a usable type label, per hospital.
const TYPES = [
  { name: GLIOBLASTOMA, ucsf: 374, utsw: 364 },
  { name: ASTROCYTOMA, ucsf: 90, utsw: 78 },
  { name: OLIGODENDROGLIOMA, ucsf: 13, utsw: 63 },
]
const MOST = Math.max(...TYPES.flatMap(({ ucsf, utsw }) => [ucsf, utsw]))

/** One in five scans of each type, from each hospital, waits for the final test. */
const heldBack = (scans: number) => Math.round(scans * 0.2)

function HospitalBar({ hospital, scans }: { hospital: 'UCSF' | 'UTSW'; scans: number }) {
  const width: CSSProperties = { width: `${(scans / MOST) * 100}%` }
  return (
    <div className="hospital">
      <span>{hospital}</span>
      <div aria-hidden="true">
        <div className={`bar ${hospital.toLowerCase()}`} style={width} />
      </div>
      <span>{scans}</span>
    </div>
  )
}

function FinalTestTable() {
  return (
    <table>
      <thead>
        <tr>
          <th scope="col">Tumor type</th>
          <th scope="col">UCSF</th>
          <th scope="col">UTSW</th>
          <th scope="col">Total</th>
        </tr>
      </thead>
      <tbody>
        {TYPES.map(({ name, ucsf, utsw }) => (
          <tr key={name}>
            <th scope="row">{name}</th>
            <td>{heldBack(ucsf)}</td>
            <td>{heldBack(utsw)}</td>
            <td>{heldBack(ucsf) + heldBack(utsw)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export function TheData() {
  return (
    <section className="soft" id="data" aria-labelledby="data-title">
      <div className="wrap band">
        <h2 id="data-title">What the models will learn from</h2>
        <p className="lead">
          1,126 scans from two US hospitals, UCSF and UTSW. Each has four MRI types and a tumor
          outline, and tissue tests supply the type labels.
        </p>
        <div className="duo">
          <div>
            <h3>Three in four labelled scans are glioblastoma</h3>
            <p className="note">
              Always guessing it would score 75%, so we will score each type separately. Stripes
              mark the 20% to be locked away for the final test.
            </p>
            {TYPES.map(({ name, ucsf, utsw }) => (
              <div className="type-bars" key={name}>
                <h4>{name}</h4>
                <HospitalBar hospital="UCSF" scans={ucsf} />
                <HospitalBar hospital="UTSW" scans={utsw} />
              </div>
            ))}
          </div>
          <div>
            <h3>Locked away for the final test</h3>
            <p className="note">The models won’t see these patients until the very end.</p>
            <FinalTestTable />
            <p className="note">
              Planned counts. A patient’s scans always stay in the same group. Another 24 UCSF and
              120 UTSW scans have no usable type label, so they will only help train the outline
              model.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
