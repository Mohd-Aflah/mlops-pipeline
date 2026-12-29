/** The chosen week, one dock per policy, with its light. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { count, day, moment, NAMES, percent, type Light } from './story';
import { LIVE, type Replay } from './types';

const LIGHTS: Record<Light, string> = {
  quiet: 'Green light, quiet',
  alarm: 'Red light, alarm',
  tried: 'Yellow light, new version tested',
  none: 'No light',
};

export function Docks({ replay, at }: { replay: Replay; at: number }) {
  return (
    <div className="docks">
      <h3>
        Week of {day(replay.weeks[at])}, {count(replay.rentals[at])} rentals
      </h3>
      <table>
        <thead>
          <tr>
            <th scope="col">Policy</th>
            <th scope="col">Error this week</th>
            <th scope="col">Error so far</th>
            <th scope="col">Live</th>
            <th scope="col">That Monday</th>
          </tr>
        </thead>
        <tbody>
          {LIVE.map((lane) => {
            const now = moment(replay, lane, at);
            return (
              <tr key={lane}>
                <th scope="row">
                  <i className={`light ${now.light}`} role="img" aria-label={LIGHTS[now.light]} />
                  {NAMES[lane]}
                </th>
                <td data-label="This week">{percent(now.error)}</td>
                <td data-label="So far">{percent(now.soFar)}</td>
                <td data-label="Live">{now.version ? `Version ${now.version}` : 'None'}</td>
                <td className="words">{now.words}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
