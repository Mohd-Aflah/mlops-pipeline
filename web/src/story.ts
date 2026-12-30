/** What happened under each policy, week by week. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import type { Compared, Injected, Lane, LogEntry, Policy, Ranged, Replay, Run } from './types';

export const NAMES: Record<Policy, string> = {
  never: 'Never retrain',
  level: 'Never retrain, but correct the total',
  monthly: 'Retrain every four weeks',
  alarm: 'Retrain when the alarm rings',
  last_week: 'Copy last week',
  monthly_untested: 'Retrain every four weeks, no test',
};

export const percent = (value: number, digits = 0) => `${(value * 100).toFixed(digits)}%`;
export const count = (value: number) => Math.round(value).toLocaleString('en-GB');
export const day = (iso: string, year = true) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'long',
    ...(year && { year: 'numeric' }),
    timeZone: 'UTC',
  });
export const range = ([, low, high]: Ranged, digits = 1) => `${percent(low, digits)} to ${percent(high, digits)}`;

/** How a Monday went: no alarm, an alarm that nobody acted on, a new version tried, or no model to watch. */
export type State = 'quiet' | 'alarm' | 'tried' | 'none';

export interface Moment {
  error: number;
  soFar: number;
  version?: number;
  state: State;
  words: string;
}

const entryAt = (run: Run, week: string): LogEntry | undefined => run.log?.find((entry) => entry.week === week);

/** The error over all weeks up to and including this one. */
export function errorSoFar(run: Run, rentals: number[], at: number): number {
  const upTo = rentals.slice(0, at + 1);
  const missed = upTo.reduce((sum, r, i) => sum + r * run.error[i], 0);
  return missed / upTo.reduce((sum, r) => sum + r, 0);
}

export function moment(replay: Replay, lane: Lane, at: number): Moment {
  const run = replay.runs[lane];
  const week = replay.weeks[at];
  const shown = { error: run.error[at], soFar: errorSoFar(run, replay.rentals, at), version: run.versions?.[at] };
  if (lane === 'last_week') return { ...shown, state: 'none', words: 'No model, so nothing to watch.' };
  const entry = entryAt(run, week);
  const alarm = run.alarms?.find((ring) => ring.week === week);
  if (entry && at === 0) return { ...shown, state: 'quiet', words: 'The first version goes live.' };
  const ring = alarm ? `Alarm: ${alarm.cause}. ` : '';
  if (entry) {
    const [, test] = /error (.+)$/.exec(entry.why) ?? [];
    const end = entry.action === 'promoted' ? 'went live' : 'was refused';
    return { ...shown, state: 'tried', words: `${ring}Version ${entry.version} ${end}. Test error ${test}.` };
  }
  if (alarm) return { ...shown, state: 'alarm', words: `${ring}Nobody acts on it.` };
  return { ...shown, state: 'quiet', words: 'No alarm.' };
}

/** The gap between two policies, whichever way round it was saved. */
export function gap({ gaps }: Compared, first: Policy, second: Policy): Ranged {
  const same = gaps.find((g) => g.first === first && g.second === second);
  if (same) return same.gap;
  const [value, low, high] = gaps.find((g) => g.first === second && g.second === first)!.gap;
  return [-value, -high, -low];
}

/** Percentage points with one decimal, or two when one would hide the sign. */
const points = (value: number) =>
  (value * 100).toFixed(value !== 0 && Math.abs(value) < 0.0005 ? 2 : 1).replace('-', '\u2212');

/** Says whose error is lower, and never claims more than the range allows. */
export function compare(results: Compared, first: Policy, second: Policy): string {
  const [value, low, high] = gap(results, first, second);
  if (low <= 0 && high >= 0) return `no clear difference (${points(value)} points, ${points(low)} to ${points(high)})`;
  const [near, far] = value < 0 ? [-high, -low] : [low, high];
  return `${points(Math.abs(value))} points ${value < 0 ? 'lower' : 'higher'} (${points(near)} to ${points(far)})`;
}

/** How many starting weeks were caught in time, with a range only when there is something to be unsure of. */
export function caught({ starts, caught_in_4 }: Injected): string {
  const found = `${Math.round(caught_in_4[0] * starts)} of ${starts}`;
  return caught_in_4[1] === caught_in_4[2] ? found : `${found} (${range(caught_in_4, 0)})`;
}

/** Versions trained after the first, and how many of those went live. */
export function retrainings(run: Run): { tried: number; live: number } {
  const later = (run.log ?? []).slice(1);
  return { tried: later.length, live: later.filter((entry) => entry.action === 'promoted').length };
}

/** The weeks in which a different version than the week before was live. */
export function goLive(run: Run): { week: number; version: number }[] {
  const versions = run.versions ?? [];
  return versions.flatMap((version, week) => (versions[week - 1] === version ? [] : [{ week, version }]));
}

export interface Decision {
  version: number;
  week: string;
  promoted: boolean;
  /** Why it was trained. */
  cause: string;
  /** Its error on the test week, and that of the version that was live then. */
  test?: { own: string; live: string };
  weeksLive: number;
}

/** Every version a policy trained, with what the registry's log says about it. */
export function decisions(run: Run): Decision[] {
  return (run.log ?? []).map(({ version, week, action, why }) => {
    const [, cause, own, live] = /^(.*), error (\S+) against (\S+)$/.exec(why) ?? [];
    return {
      version,
      week,
      promoted: action === 'promoted',
      cause: sentence(cause ?? why),
      ...(own && { test: { own, live } }),
      weeksLive: (run.versions ?? []).filter((serving) => serving === version).length,
    };
  });
}

const sentence = (text: string) => text[0].toUpperCase() + text.slice(1);
