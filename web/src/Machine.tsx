/** What runs each Monday, and the service in front of it. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { count } from './story';
import type { Report } from './types';

export function Machine({ report: { data, speed, tuning } }: { report: Report }) {
  const [alone, busy] = speed.results;
  const warnings = data.checks.filter((check) => !check.passed);
  return (
    <section>
      <h2>What happens each Monday</h2>
      <ol className="route">
        <li>
          <strong>Check the data.</strong> {data.checks.filter((check) => !check.warning).length} checks must pass or
          nothing runs. In the real records, two warnings came up: {warnings.map((check) => check.found).join('; ')}.
        </li>
        <li>
          <strong>Watch the live version.</strong> Its finished weeks are scored and the alarm decides.
        </li>
        <li>
          <strong>Train a new version</strong> on everything except the newest{' '}
          {tuning.chosen.test_weeks === 1 ? 'week' : `${tuning.chosen.test_weeks} weeks`}.
        </li>
        <li>
          <strong>Test it against the live one</strong> on the part neither has seen. It must cut the error by at least
          2%, or it is refused.
        </li>
        <li>
          <strong>Promote it.</strong> The file that was tested is the file that ships. Its card records the data hash,
          the code commit, the settings, the scores and its own hash.
        </li>
        <li>
          <strong>Serve it.</strong> The service notices the new version, checks its hash and switches. If the file is
          bad, the old version keeps serving. One command goes back a version.
        </li>
      </ol>
      <p>
        The service runs in a container ({count(speed.image_bytes / 1e6)} MB unpacked) that is built, given a damaged
        model and rolled back on every push. On a free GitHub runner ({speed.processor}), half of{' '}
        {count(alone.requests)} forecasts came back within {alone.p50_ms.toFixed(1)} ms and 95% within{' '}
        {alone.p95_ms.toFixed(1)} ms, asked one at a time. With {busy.callers} callers at once, 95% came back within{' '}
        {busy.p95_ms.toFixed(1)} ms.
      </p>
    </section>
  );
}
