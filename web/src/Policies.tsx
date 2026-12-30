/** The whole year for each policy. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { compare, count, NAMES, percent, range, retrainings } from './story';
import type { Policy, Report } from './types';
import { Legend, WeekChart } from './WeekChart';

const ORDER: Policy[] = ['never', 'last_week', 'alarm', 'monthly', 'level', 'monthly_untested'];
const WIDEST = 0.4;

export function Policies({ report: { replay } }: { report: Report }) {
  const tested = retrainings(replay.runs.monthly);
  return (
    <div className="stack">
      <section className="panel stack" aria-labelledby="year-title">
        <h2 id="year-title">Error over the whole year</h2>
        <p>
          All misses added up over {count(replay.hours)} hours, as a share of the{' '}
          {count(replay.rentals.reduce((sum, r) => sum + r, 0))} rentals. Brackets and lines hold the 95% range, found
          by drawing runs of four weeks again and again.
        </p>
        <div className="scroll" tabIndex={0} role="region" aria-label="Error of each policy">
          <table className="wide">
            <thead>
              <tr>
                <th scope="col">Policy</th>
                <th scope="col">Error</th>
                <th scope="col">
                  <span className="scale">
                    <span>0%</span>
                    <span>{percent(WIDEST)}</span>
                  </span>
                </th>
                <th scope="col">New versions</th>
                <th scope="col">Error with no weather inputs</th>
              </tr>
            </thead>
            <tbody>
              {ORDER.map((name) => {
                const [error, low, high] = replay.errors[name];
                const { tried, live } = retrainings(replay.runs[name]);
                const bare = replay.without_weather.errors[name];
                return (
                  <tr key={name}>
                    <th scope="row">{NAMES[name]}</th>
                    <td>
                      {percent(error, 1)} <small className="quiet">({range(replay.errors[name])})</small>
                    </td>
                    <td>
                      <span className="gauge" aria-hidden="true">
                        <i style={{ left: `${(low / WIDEST) * 100}%`, width: `${((high - low) / WIDEST) * 100}%` }} />
                        <b style={{ left: `${(error / WIDEST) * 100}%` }} />
                      </span>
                    </td>
                    <td>{tried ? `${tried} trained, ${live} went live` : 'None'}</td>
                    <td>
                      {percent(bare[0], 1)} <small className="quiet">({range(bare)})</small>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel stack" aria-labelledby="weekly-title">
        <h2 id="weekly-title">Error each week</h2>
        <p>The scale ends at 60%, and larger values are written above it.</p>
        <Legend lines={[{ name: 'Error of the week', values: [], main: true }]} events />
        <div className="cols">
          {ORDER.map((name) => (
            <figure key={name}>
              <figcaption>{NAMES[name]}</figcaption>
              <WeekChart
                weeks={replay.weeks}
                lines={[{ name: NAMES[name], values: replay.runs[name].error, main: true }]}
                top={0.6}
                ticks={[0, 0.3, 0.6]}
                write={percent}
                height={96}
                label={`Weekly error through 2012 under the policy: ${NAMES[name]}`}
                run={replay.runs[name]}
              />
            </figure>
          ))}
        </div>
      </section>

      <section className="panel stack" aria-labelledby="findings-title">
        <h2 id="findings-title">What the year shows</h2>
        <p>Differences below are in percentage points of error on the same weeks, with their 95% range.</p>
        <ul className="findings">
          <li>
            <strong>A model left alone goes stale.</strong> Its error was {compare(replay, 'never', 'monthly')} than
            with retraining every four weeks. It was even {compare(replay, 'never', 'last_week')} than copying last
            week.
          </li>
          <li>
            <strong>The alarm did not beat the calendar:</strong> {compare(replay, 'alarm', 'monthly')}.
          </li>
          <li>
            <strong>Correcting the total did as well as retraining:</strong> {compare(replay, 'level', 'monthly')}. It
            scales the old model&rsquo;s forecasts by how far their total was off over the last four weeks. Most of what
            went stale was the size of demand, not its pattern.
          </li>
          <li>
            <strong>Testing each version did not lower the error:</strong>{' '}
            {compare(replay, 'monthly', 'monthly_untested')} against sending every version live. The test refused{' '}
            {tested.tried - tested.live} of {tested.tried}. It also holds back the newest week, so live models are a
            week older. It is insurance against a bad version, and this year had none.
          </li>
          <li>
            <strong>Weather does much of the work.</strong> The replay uses the weather that really came, as a perfect
            weather forecast would. With no weather at all, retraining every four weeks against copying last week showed{' '}
            {compare(replay.without_weather, 'monthly', 'last_week')}.
          </li>
        </ul>
      </section>
    </div>
  );
}
