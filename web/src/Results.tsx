/** The whole year, and what the alarm is worth. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { caught, compare, count, NAMES, percent, range, retrainings } from './story';
import type { Policy, Report } from './types';

const ORDER: Policy[] = ['never', 'last_week', 'alarm', 'monthly', 'level', 'monthly_untested'];
const WIDEST = 0.4;

export function Year({ report: { replay } }: { report: Report }) {
  const tested = retrainings(replay.runs.monthly);
  return (
    <section>
      <h2>The whole year</h2>
      <p>
        All misses added up over {count(replay.hours)} hours, as a share of the{' '}
        {count(replay.rentals.reduce((sum, r) => sum + r, 0))} rentals. Brackets hold the 95% range, found by drawing
        runs of four weeks again and again.
      </p>
      <div className="wide">
        <table className="year">
          <thead>
            <tr>
              <th scope="col">Policy</th>
              <th scope="col">Error</th>
              <th scope="col" className="gauge-head">
                <span>0%</span>
                <span>{percent(WIDEST)}</span>
              </th>
              <th scope="col">New versions</th>
              <th scope="col">Without weather</th>
            </tr>
          </thead>
          <tbody>
            {ORDER.map((name) => {
              const [error, low, high] = replay.errors[name];
              const { tried, live } = retrainings(replay.runs[name]);
              return (
                <tr key={name}>
                  <th scope="row">{NAMES[name]}</th>
                  <td>
                    {percent(error, 1)} <small>({range(replay.errors[name])})</small>
                  </td>
                  <td>
                    <span className="gauge" aria-hidden="true">
                      <i style={{ left: `${(low / WIDEST) * 100}%`, width: `${((high - low) / WIDEST) * 100}%` }} />
                      <b style={{ left: `${(error / WIDEST) * 100}%` }} />
                    </span>
                  </td>
                  <td>{tried ? `${tried} trained, ${live} went live` : 'None'}</td>
                  <td>{percent(replay.without_weather.errors[name][0], 1)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p>Differences below are in percentage points of error on the same weeks, with their 95% range.</p>
      <ul className="findings">
        <li>
          <strong>A model left alone goes stale.</strong> Its error was {compare(replay, 'never', 'monthly')} than with
          retraining every four weeks. It was even {compare(replay, 'never', 'last_week')} than copying last week.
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
          {tested.tried - tested.live} of {tested.tried}. It also holds back the newest week, so live models are a week
          older. It is insurance against a bad version, and this year had none.
        </li>
        <li>
          <strong>Weather does much of the work.</strong> The replay uses the weather that really came, as a perfect
          weather forecast would. With no weather at all, retraining every four weeks against copying last week showed{' '}
          {compare(replay.without_weather, 'monthly', 'last_week')}.
        </li>
      </ul>
    </section>
  );
}

export function AlarmTest({ report: { replay, tuning } }: { report: Report }) {
  const { alarm } = tuning.chosen;
  const study = replay.alarm_2012;
  const changes = Object.entries(study.injected);
  return (
    <section>
      <h2>Can the alarm be trusted?</h2>
      <p>
        The alarm looks at the live version&rsquo;s last {alarm.weeks} weeks. It rings when total rentals are more than{' '}
        {percent(alarm.level)} away from the forecast, or when misses pass {percent(alarm.error)} of rentals. Both
        limits were chosen on 2011.
      </p>
      <p>
        <strong>When nothing is wrong:</strong> {study.false_alarms} false alarms in {study.weeks_watched} weeks of
        2012. For this test, each week was forecast by a model that had seen the weeks on both sides of it, so it could
        not be out of date.
      </p>
      <p>
        <strong>When something is wrong:</strong> the changes below are injected, not real. Each one was added to 2012
        from {changes[0][1].starts} different starting weeks. A wait of 1 week means the first Monday after it began.
      </p>
      <div className="wide">
        <table>
          <thead>
            <tr>
              <th scope="col">Injected change</th>
              <th scope="col">Usual wait</th>
              <th scope="col">Found within 4 weeks (95% range)</th>
            </tr>
          </thead>
          <tbody>
            {changes.map(([name, found]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>{found.median_wait === null ? 'Mostly missed' : weeks(found.median_wait)}</td>
                <td>{caught(found)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>
        <strong>An alarm on the inputs would not have helped.</strong> A common alarm compares recent inputs with the
        training data and rings when their shift score (PSI) passes 0.2. On the weather inputs it rang in{' '}
        {replay.input_shift_weeks} of {replay.weeks.length} weeks, because seasons change. It says nothing about demand.
      </p>
    </section>
  );
}

const weeks = (n: number) => (n === 1 ? '1 week' : `${n} weeks`);
