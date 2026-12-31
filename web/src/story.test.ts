import { expect, test } from 'vitest';
import {
  caught,
  compare,
  count,
  day,
  decisions,
  errorSoFar,
  gap,
  goLive,
  moment,
  percent,
  range,
  retrainings,
} from './story';
import type { Compared, Injected, Replay, Run } from './types';

const WEEKS = ['2012-01-02', '2012-01-09', '2012-01-16', '2012-01-23'];
const quiet: Run = { error: [0.1, 0.2, 0.3, 0.4], predicted: [], versions: [1, 1, 1, 1], alarms: [], log: [] };
const alarm: Run = {
  ...quiet,
  versions: [1, 1, 3, 3],
  alarms: [
    { week: WEEKS[1], cause: 'rentals 19% above forecast' },
    { week: WEEKS[2], cause: 'rentals 20% above forecast' },
  ],
  log: [
    { week: WEEKS[0], action: 'promoted', version: 1, why: 'first version' },
    { week: WEEKS[1], action: 'refused', version: 2, why: 'alarm: rentals 19% above forecast, error 24% against 22%' },
    { week: WEEKS[2], action: 'promoted', version: 3, why: 'alarm: rentals 20% above forecast, error 16% against 19%' },
  ],
};
const never: Run = {
  ...quiet,
  alarms: [{ week: WEEKS[3], cause: 'rentals 30% above forecast' }],
  log: [alarm.log![0]],
};
const replay = {
  weeks: WEEKS,
  rentals: [100, 300, 100, 500],
  runs: {
    never,
    level: never,
    monthly: quiet,
    alarm,
    monthly_untested: quiet,
    last_week: { error: quiet.error, predicted: [] },
  },
  gaps: [
    { first: 'never', second: 'monthly', gap: [0.155, 0.1, 0.2] },
    { first: 'monthly', second: 'alarm', gap: [-0.007, -0.014, 0.0002] },
  ],
} as unknown as Replay;

test('a refused and a promoted version both show on their Monday', () => {
  expect(moment(replay, 'alarm', 1)).toMatchObject({
    state: 'tried',
    version: 1,
    words: 'Alarm: rentals 19% above forecast. Version 2 was refused. Test error 24% against 22%.',
  });
  expect(moment(replay, 'alarm', 2).words).toContain('Version 3 went live');
});

test('an ignored alarm shows as an alarm, and a week without news is quiet', () => {
  expect(moment(replay, 'never', 3)).toMatchObject({ state: 'alarm' });
  expect(moment(replay, 'never', 2)).toMatchObject({ state: 'quiet', words: 'No alarm.' });
  expect(moment(replay, 'last_week', 2)).toMatchObject({ state: 'none', version: undefined });
});

test('error so far weighs each week by its rentals', () => {
  expect(errorSoFar(quiet, replay.rentals, 0)).toBeCloseTo(0.1);
  expect(errorSoFar(quiet, replay.rentals, 1)).toBeCloseTo((10 + 60) / 400);
});

test('a gap can be read from either side', () => {
  expect(gap(replay, 'monthly', 'never')).toEqual([-0.155, -0.2, -0.1]);
});

test('a range that holds zero is never called a difference', () => {
  expect(compare(replay, 'alarm', 'monthly')).toBe('no clear difference (0.7 points, −0.02 to 1.4)');
  expect(compare(replay, 'monthly', 'never')).toBe('15.5 points lower (10.0 to 20.0)');
  expect(compare(replay, 'never', 'monthly')).toBe('15.5 points higher (10.0 to 20.0)');
});

test('the first version is not counted as a retraining', () => {
  expect(retrainings(alarm)).toEqual({ tried: 2, live: 1 });
  expect(retrainings({ error: [], predicted: [] })).toEqual({ tried: 0, live: 0 });
});

test('a range is left out when every start was caught', () => {
  const found = { starts: 37, caught: [1, 1, 1], median_wait: 2 };
  expect(caught({ ...found, caught_in_4: [1, 1, 1] } as Injected)).toBe('37 of 37');
  expect(caught({ ...found, caught_in_4: [0.89189, 0.78, 0.97] } as Injected)).toBe('33 of 37 (78% to 97%)');
});

test('percent rounds', () => {
  expect(percent(0.3279, 1)).toBe('32.8%');
});

test('the registry log is read into one decision for each version', () => {
  expect(decisions(alarm)).toEqual([
    { version: 1, week: WEEKS[0], promoted: true, cause: 'First version', weeksLive: 2 },
    {
      version: 2,
      week: WEEKS[1],
      promoted: false,
      cause: 'Alarm: rentals 19% above forecast',
      test: { own: '24%', live: '22%' },
      weeksLive: 0,
    },
    {
      version: 3,
      week: WEEKS[2],
      promoted: true,
      cause: 'Alarm: rentals 20% above forecast',
      test: { own: '16%', live: '19%' },
      weeksLive: 2,
    },
  ]);
});

test('a version starts in the week it replaces another', () => {
  expect(goLive(alarm)).toEqual([
    { week: 0, version: 1 },
    { week: 2, version: 3 },
  ]);
  expect(goLive({ error: [], predicted: [] })).toEqual([]);
});

test('the first Monday says that the first version goes live', () => {
  expect(moment(replay, 'alarm', 0)).toMatchObject({
    state: 'quiet',
    version: 1,
    error: 0.1,
    soFar: 0.1,
    words: 'The first version goes live.',
  });
});

test('a version that went live untested has no test to show', () => {
  const untested: Run = {
    ...quiet,
    versions: [1, 1, 2, 2],
    log: [
      { week: WEEKS[0], action: 'promoted', version: 1, why: 'first version, not tested' },
      { week: WEEKS[2], action: 'promoted', version: 2, why: 'scheduled, not tested' },
    ],
  };
  expect(decisions(untested)[1]).toEqual({
    version: 2,
    week: WEEKS[2],
    promoted: true,
    cause: 'Scheduled, not tested',
    weeksLive: 2,
  });
});

test('a very small difference is not rounded to nothing', () => {
  const tiny = { gaps: [{ first: 'monthly', second: 'alarm', gap: [0.0003, 0.0001, 0.0006] }] } as unknown as Compared;
  expect(compare(tiny, 'monthly', 'alarm')).toBe('0.03 points higher (0.01 to 0.1)');
  expect(compare(tiny, 'alarm', 'monthly')).toBe('0.03 points lower (0.01 to 0.1)');
});

test('dates, counts and ranges are written for people', () => {
  expect(day('2012-01-02')).toBe('2 January 2012');
  expect(day('2012-12-24', false)).toBe('24 December');
  expect(count(2044553)).toBe('2,044,553');
  expect(range([0.328, 0.29612, 0.35649])).toBe('29.6% to 35.6%');
  expect(range([0.89189, 0.78378, 0.97297], 0)).toBe('78% to 97%');
});
