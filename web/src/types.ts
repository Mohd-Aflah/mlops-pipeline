/** The shape of report.json. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */

/** A measured value with the low and high end of its 95% range. */
export type Ranged = [value: number, low: number, high: number];

export const LIVE = ['never', 'level', 'monthly', 'alarm', 'last_week'] as const;
export type Lane = (typeof LIVE)[number];
export type Policy = Lane | 'monthly_untested';

export interface LogEntry {
  week: string;
  action: 'promoted' | 'refused';
  version: number;
  why: string;
}

export interface Run {
  error: number[];
  predicted: number[];
  versions?: number[];
  alarms?: { week: string; cause: string }[];
  log?: LogEntry[];
}

export interface Injected {
  starts: number;
  caught: Ranged;
  caught_in_4: Ranged;
  median_wait: number | null;
}

export interface AlarmStudy {
  weeks_watched: number;
  false_alarms: number;
  longest_wait: number;
  injected: Record<string, Injected>;
}

/** The error of each policy, and the difference of every pair on the same weeks. */
export interface Compared {
  errors: Record<Policy, Ranged>;
  gaps: { first: Policy; second: Policy; gap: Ranged }[];
}

export interface Replay extends Compared {
  weeks: string[];
  hours: number;
  rentals: number[];
  without_weather: Compared;
  runs: Record<Policy, Run>;
  input_shift_weeks: number;
  alarm_2012: AlarmStudy;
}

export interface Report {
  data: { hours: number; checks: { name: string; passed: boolean; found: string; warning: boolean }[] };
  tuning: {
    chosen: {
      settings: { half_life: number | null; shrink: number };
      test_weeks: number;
      level: number;
      alarm: { weeks: number; level: number; error: number };
    };
  };
  replay: Replay;
  speed: {
    processor: string;
    image_bytes: number;
    results: {
      callers: number;
      requests: number;
      per_second: number;
      p50_ms: number;
      p95_ms: number;
      p99_ms: number;
    }[];
  };
}
