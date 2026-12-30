/** What the alarm is worth. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { caught, percent } from './story';
import type { Report } from './types';

export function AlarmTest({ report: { replay, tuning } }: { report: Report }) {
  const { alarm } = tuning.chosen;
  const study = replay.alarm_2012;
  const changes = Object.entries(study.injected);
  return (
    <div className="stack">
      <section className="panel stack" aria-labelledby="rule-title">
        <h2 id="rule-title">When it rings</h2>
        <dl className="facts">
          <div>
            <dt>Weeks it looks at</dt>
            <dd>
              {alarm.weeks} <small>of the live version</small>
            </dd>
          </div>
          <div>
            <dt>Total rentals</dt>
            <dd>
              {percent(alarm.level)} <small>is the most they may be away from the forecast</small>
            </dd>
          </div>
          <div>
            <dt>Misses</dt>
            <dd>
              {percent(alarm.error)} <small>of rentals is the most they may reach</small>
            </dd>
          </div>
        </dl>
        <p>Passing one of the two limits is enough. Both were chosen on 2011 only.</p>
      </section>

      <section className="panel stack" aria-labelledby="quiet-title">
        <h2 id="quiet-title">When nothing is wrong</h2>
        <p>
          The alarm rang {study.false_alarms} times in {study.weeks_watched} weeks of 2012. For this test, each week was
          forecast by a model that had seen the weeks on both sides of it, so it could not be out of date.
        </p>
      </section>

      <section className="panel stack" aria-labelledby="changes-title">
        <h2 id="changes-title">When something is wrong</h2>
        <p>
          These changes are injected, not real. Each one was added to 2012 from {changes[0][1].starts} different
          starting weeks. A wait of 1 week means the first Monday after it began.
        </p>
        <div className="scroll">
          <table className="wide">
            <thead>
              <tr>
                <th scope="col">Injected change</th>
                <th scope="col">Usual wait</th>
                <th scope="col">Found within 4 weeks (95% range)</th>
                <th scope="col">
                  <span className="scale">
                    <span>0%</span>
                    <span>100%</span>
                  </span>
                </th>
              </tr>
            </thead>
            <tbody>
              {changes.map(([name, found]) => {
                const [share, low, high] = found.caught_in_4;
                return (
                  <tr key={name}>
                    <th scope="row">{name}</th>
                    <td>{found.median_wait === null ? 'Mostly missed' : weeks(found.median_wait)}</td>
                    <td>{caught(found)}</td>
                    <td>
                      <span className="gauge" aria-hidden="true">
                        <i style={{ left: `${low * 100}%`, width: `${(high - low) * 100}%` }} />
                        <b style={{ left: `${share * 100}%` }} />
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel stack" aria-labelledby="inputs-title">
        <h2 id="inputs-title">An alarm on the inputs would not have helped</h2>
        <p>
          A common alarm compares recent inputs with the training data and rings when their shift score (PSI) passes
          0.2. On the weather inputs it rang in {replay.input_shift_weeks} of {replay.weeks.length} weeks, because
          seasons change. It says nothing about demand.
        </p>
      </section>
    </div>
  );
}

const weeks = (n: number) => (n === 1 ? '1 week' : `${n} weeks`);
