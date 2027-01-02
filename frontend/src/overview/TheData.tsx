import type { CSSProperties } from 'react'
import { ASTROCYTOMA, GLIOBLASTOMA, OLIGODENDROGLIOMA } from '../tumorTypes.ts'

// Patients with a usable type label, per hospital. `make verify-data` checks the same counts.
const TYPES = [
  { name: GLIOBLASTOMA, ucsf: 368, utsw: 364 },
  { name: ASTROCYTOMA, ucsf: 84, utsw: 77 },
  { name: OLIGODENDROGLIOMA, ucsf: 13, utsw: 63 },
]
const MOST = Math.max(...TYPES.flatMap(({ ucsf, utsw }) => [ucsf, utsw]))

/** One in five patients of each type, from each hospital, waits for the final test. */
const heldBack = (patients: number) => Math.round(patients * 0.2)

function HospitalBar({ hospital, patients }: { hospital: 'UCSF' | 'UTSW'; patients: number }) {
  const width: CSSProperties = { width: `${(patients / MOST) * 100}%` }
  return (
    <div className="hospital">
      <span>{hospital}</span>
      <div aria-hidden="true">
        <div className={`bar ${hospital.toLowerCase()}`} style={width} />
      </div>
      <span>{patients}</span>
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
        <h2 id="data-title">What the models learned from</h2>
        <p className="lead">
          1,120 patients from two US hospitals, UCSF and UTSW, each with four MRI scans. Tissue
          tests gave 969 of them a usable type label: the models learned from 774, and 195 are
          locked away.
        </p>
        <div className="duo">
          <div>
            <h3>Three in four labelled patients have glioblastoma</h3>
            <p className="note">
              Always guessing it would score 75%, so we score each type separately. Stripes mark the
              20% locked away for the final test.
            </p>
            {TYPES.map(({ name, ucsf, utsw }) => (
              <div className="type-bars" key={name}>
                <h4>{name}</h4>
                <HospitalBar hospital="UCSF" patients={ucsf} />
                <HospitalBar hospital="UTSW" patients={utsw} />
              </div>
            ))}
          </div>
          <div>
            <h3>Locked away for the final test</h3>
            <p className="note">
              No type model has learned from or been scored on these patients. They are used once
              for each release.
            </p>
            <FinalTestTable />
            <p className="note">
              A patient’s scans always stay in the same group. Another 30 UCSF and 121 UTSW patients
              have no usable type label, so these models didn’t learn from them.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
