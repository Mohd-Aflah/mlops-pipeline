/** What runs each Monday, and the service in front of it. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { count } from './story';
import type { Report } from './types';

export function Pipeline({ report: { data, speed, tuning } }: { report: Report }) {
  return (
    <div className="stack">
      <section className="panel stack" aria-labelledby="monday-title">
        <h2 id="monday-title">Each Monday</h2>
        <ol className="steps">
          <li>
            <strong>Check the data.</strong> {data.checks.filter((check) => !check.warning).length} checks must pass or
            nothing runs. {data.checks.filter((check) => check.warning).length} more only warn.
          </li>
          <li>
            <strong>Watch the live version.</strong> Its finished weeks are scored and the alarm decides.
          </li>
          <li>
            <strong>Train a new version</strong> on everything except the newest{' '}
            {tuning.chosen.test_weeks === 1 ? 'week' : `${tuning.chosen.test_weeks} weeks`}.
          </li>
          <li>
            <strong>Test it against the live one</strong> on the part neither has seen. It must cut the error by at
            least 2%, or it is refused.
          </li>
          <li>
            <strong>Promote it.</strong> The file that was tested is the file that ships. Its card records the data
            hash, the code commit, the settings, the scores and its own hash.
          </li>
          <li>
            <strong>Serve it.</strong> The service notices the new version, checks its hash and switches. If the file is
            bad, the old version keeps serving. One command goes back a version.
          </li>
        </ol>
      </section>

      <section className="panel stack" aria-labelledby="checks-title">
        <h2 id="checks-title">Data checks on {count(data.hours)} hours of real records</h2>
        <div className="scroll">
          <table className="wide">
            <thead>
              <tr>
                <th scope="col">Check</th>
                <th scope="col">Found</th>
                <th scope="col">Result</th>
                <th scope="col">On failure</th>
              </tr>
            </thead>
            <tbody>
              {data.checks.map((check) => (
                <tr key={check.name}>
                  <th scope="row">{check.name}</th>
                  <td>{check.found}</td>
                  <td>
                    <span className={`status ${check.passed ? 'good' : 'warn'}`}>
                      {check.passed ? 'Passed' : 'Warning'}
                    </span>
                  </td>
                  <td>{check.warning ? 'Warn' : 'Stop'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel stack" aria-labelledby="service-title">
        <h2 id="service-title">The forecast service</h2>
        <p>
          The service runs in a container ({count(speed.image_bytes / 1e6)} MB unpacked) that is built, given a damaged
          model and rolled back on every push. It was timed on a free GitHub runner ({speed.processor}), with the caller
          on the same machine.
        </p>
        <div className="scroll">
          <table className="wide">
            <thead>
              <tr>
                <th scope="col">Callers at once</th>
                <th scope="col">Forecasts asked</th>
                <th scope="col">Half within</th>
                <th scope="col">95% within</th>
                <th scope="col">99% within</th>
                <th scope="col">Per second</th>
              </tr>
            </thead>
            <tbody>
              {speed.results.map((result) => (
                <tr key={result.callers}>
                  <th scope="row">{result.callers}</th>
                  <td>{count(result.requests)}</td>
                  <td>{result.p50_ms.toFixed(1)} ms</td>
                  <td>{result.p95_ms.toFixed(1)} ms</td>
                  <td>{result.p99_ms.toFixed(1)} ms</td>
                  <td>{count(result.per_second)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
