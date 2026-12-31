const LIMITS = [
  {
    title: 'It can’t tell you a brain is healthy',
    text: '“No tumor region detected” only means the model didn’t find one. It could have missed something.',
  },
  {
    title: 'It only knows three tumor types',
    text: 'It learns only from patients with gliomas. Shown a different kind of brain tumor, it could still pick one of its three types and be wrong.',
  },
  {
    title: 'It won’t always give an answer',
    text: 'If the models disagree or aren’t confident, the result is “Uncertain”. That is safer than a guess.',
  },
  {
    title: 'It can’t replace a doctor',
    text: 'This is a student project, not a medical device. A tissue test is how doctors confirm the tumor type.',
  },
]

export function Limits() {
  return (
    <section className="soft" id="limits" aria-labelledby="limits-title">
      <div className="wrap band">
        <h2 id="limits-title">What BrainSeg can’t do</h2>
        <p className="lead">
          Every medical AI has limits. These are the ones to know before trusting a result.
        </p>
        <div className="limits">
          {LIMITS.map(({ title, text }) => (
            <div key={title}>
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
