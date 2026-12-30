/** The year, one week at a time. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useEffect, useState } from 'react';
import { count, day, moment, NAMES, percent, type State } from './story';
import { LIVE, type Lane, type Replay } from './types';
import { Legend, WeekChart, type Line } from './WeekChart';

/** 2 April 2012: growth is plain, and the policies have started to part. */
const FIRST_STOP = 13;
const STEP_MS = 700;
const TONE: Record<State, string> = { quiet: 'good', alarm: 'bad', tried: 'warn', none: '' };
const STATE: Record<State, string> = {
  quiet: 'No alarm',
  alarm: 'Alarm',
  tried: 'New version tested',
  none: 'Not watched',
};

export function ReplayView({ replay }: { replay: Replay }) {
  const [at, setAt] = useState(FIRST_STOP);
  const [lane, setLane] = useState<Lane>('alarm');
  const [playing, setPlaying] = useState(false);
  const last = replay.weeks.length - 1;
  const run = replay.runs[lane];
  const now = moment(replay, lane, at);

  useEffect(() => {
    if (!playing) return;
    if (at === last) return setPlaying(false);
    const timer = setTimeout(() => setAt(at + 1), STEP_MS);
    return () => clearTimeout(timer);
  }, [playing, at, last]);

  const go = (week: number) => {
    setPlaying(false);
    setAt(Math.min(last, Math.max(0, week)));
  };
  const play = () => {
    if (at === last) setAt(0);
    setPlaying(!playing);
  };

  const rentals: Line[] = [
    { name: 'Real rentals', values: replay.rentals },
    { name: 'Forecast', values: run.predicted, main: true, dashed: true },
  ];
  const errors: Line[] = [
    ...(lane === 'never' ? [] : [{ name: NAMES.never, values: replay.runs.never.error, dashed: true }]),
    { name: NAMES[lane], values: run.error, main: true },
  ];

  return (
    <div className="stack">
      <div className="panel controls">
        <label>
          Policy
          <select value={lane} onChange={(event) => setLane(event.target.value as Lane)}>
            {LIVE.map((name) => (
              <option key={name} value={name}>
                {NAMES[name]}
              </option>
            ))}
          </select>
        </label>
        <label>
          Week of {day(replay.weeks[at])}
          <input
            type="range"
            min={0}
            max={last}
            value={at}
            onChange={(event) => go(Number(event.target.value))}
            aria-valuetext={`Week of ${day(replay.weeks[at])}, ${count(replay.rentals[at])} rentals`}
          />
        </label>
        <div className="row">
          <button type="button" onClick={() => go(at - 1)} disabled={at === 0}>
            Back
          </button>
          <button type="button" onClick={() => go(at + 1)} disabled={at === last}>
            Next
          </button>
          <button type="button" className="main play" onClick={play}>
            {playing ? 'Pause' : 'Play'}
          </button>
        </div>
      </div>

      <div className="panel stack">
        <dl className="facts">
          <Fact name="Real rentals" value={count(replay.rentals[at])} />
          <Fact name="Forecast" value={count(run.predicted[at])} />
          <Fact name="Error this week" value={percent(now.error)} />
          <Fact name="Error so far" value={percent(now.soFar)} />
          <Fact name="Live version" value={now.version ? String(now.version) : 'None'} />
        </dl>
        <p className={`note ${TONE[now.state]}`}>
          <strong>That Monday.</strong> {now.words}
        </p>
      </div>

      <section className="panel stack" aria-labelledby="rentals-title">
        <h2 id="rentals-title">Rentals each week, real and forecast</h2>
        <Legend lines={rentals} />
        <WeekChart
          weeks={replay.weeks}
          lines={rentals}
          top={60_000}
          ticks={[0, 20_000, 40_000, 60_000]}
          write={(value) => (value ? `${value / 1000}k` : '0')}
          label={`Real and forecast rentals each week under the policy: ${NAMES[lane]}`}
          at={at}
          pick={go}
        />
      </section>

      <section className="panel stack" aria-labelledby="errors-title">
        <h2 id="errors-title">Error each week</h2>
        <p>
          All misses of the week added up, as a share of its rentals. The scale ends at 60%, and larger values are
          written above it.
        </p>
        <Legend lines={errors} events={!!run.versions} />
        <WeekChart
          weeks={replay.weeks}
          lines={errors}
          top={0.6}
          ticks={[0, 0.2, 0.4, 0.6]}
          write={percent}
          label={`Weekly error under the policy: ${NAMES[lane]}. The table below gives the numbers for the chosen week.`}
          run={run}
          at={at}
          pick={go}
        />
      </section>

      <section className="panel stack" aria-labelledby="week-title">
        <h2 id="week-title">All policies in the week of {day(replay.weeks[at])}</h2>
        <div className="scroll">
          <table className="wide">
            <thead>
              <tr>
                <th scope="col">Policy</th>
                <th scope="col">Error this week</th>
                <th scope="col">Error so far</th>
                <th scope="col">Live version</th>
                <th scope="col">That Monday</th>
              </tr>
            </thead>
            <tbody>
              {LIVE.map((name) => {
                const { error, soFar, version, state, words } = moment(replay, name, at);
                return (
                  <tr key={name} className={name === lane ? 'chosen' : undefined}>
                    <th scope="row">{NAMES[name]}</th>
                    <td>{percent(error)}</td>
                    <td>{percent(soFar)}</td>
                    <td>{version ?? 'None'}</td>
                    <td>
                      <span className={`status ${TONE[state]}`}>{STATE[state]}</span>
                      {state !== 'quiet' && <span className="small detail">{withoutLabel(words)}</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

/** The label already says that it is an alarm. */
const withoutLabel = (words: string) =>
  words.replace(/^Alarm: (.)(.*) Nobody/, (_, first, rest) => `${first.toUpperCase()}${rest} Nobody`);

const Fact = ({ name, value }: { name: string; value: string }) => (
  <div>
    <dt>{name}</dt>
    <dd>{value}</dd>
  </div>
);
