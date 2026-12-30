/** Every version the replay trained, and the rules of the registry. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useState } from 'react';
import { day, decisions, NAMES, retrainings } from './story';
import type { Policy, Replay } from './types';

const RETRAINS: Policy[] = ['alarm', 'monthly', 'monthly_untested'];

export function Registry({ replay }: { replay: Replay }) {
  const [policy, setPolicy] = useState<Policy>('alarm');
  const run = replay.runs[policy];
  const { tried, live } = retrainings(run);
  return (
    <div className="stack">
      <section className="panel stack" aria-labelledby="versions-title">
        <h2 id="versions-title">Versions trained in 2012</h2>
        <label className="narrow">
          Policy
          <select value={policy} onChange={(event) => setPolicy(event.target.value as Policy)}>
            {RETRAINS.map((name) => (
              <option key={name} value={name}>
                {NAMES[name]}
              </option>
            ))}
          </select>
        </label>
        <p>
          After the first version, {tried} were trained and {live} of them went live.
        </p>
        <div className="scroll">
          <table className="wide">
            <thead>
              <tr>
                <th scope="col">Version</th>
                <th scope="col">Monday</th>
                <th scope="col">Why it was trained</th>
                <th scope="col">Its test error</th>
                <th scope="col">Live version&rsquo;s error</th>
                <th scope="col">Decision</th>
                <th scope="col">Weeks live</th>
              </tr>
            </thead>
            <tbody>
              {decisions(run).map((decision) => (
                <tr key={decision.version}>
                  <th scope="row">{decision.version}</th>
                  <td>{day(decision.week)}</td>
                  <td>{decision.cause}</td>
                  <td>{decision.test?.own ?? 'Not tested'}</td>
                  <td>{decision.test?.live ?? 'Not tested'}</td>
                  <td>
                    <span className={`status ${decision.promoted ? 'good' : 'bad'}`}>
                      {decision.promoted ? 'Went live' : 'Refused'}
                    </span>
                  </td>
                  <td>{decision.weeksLive}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="thirds">
        <section className="panel stack" aria-labelledby="promotion-title">
          <h2 id="promotion-title">Going live</h2>
          <p>
            A new version is trained on everything except the newest week. Then both versions forecast that week. The
            new one must cut the live one&rsquo;s error by at least 2%. The file that was tested is the file that ships,
            and refused versions are kept for the record.
          </p>
        </section>
        <section className="panel stack" aria-labelledby="card-title">
          <h2 id="card-title">What a card holds</h2>
          <p>
            The weeks trained on, the data hash, the code commit, the settings, the test scores, the range of weather
            seen, and the hash of the model file. The hash is checked before every load.
          </p>
        </section>
        <section className="panel stack" aria-labelledby="back-title">
          <h2 id="back-title">Going back</h2>
          <p>
            <code>bikeops rollback</code> returns to the version that was live before. It checks that version&rsquo;s
            hash first, and changes nothing if the file is bad. The running service follows within seconds.
          </p>
        </section>
      </div>
    </div>
  );
}
