/** Line charts over the 52 weeks, all with the same time axis. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useEffect, useRef, useState, type PointerEvent } from 'react';
import { day, goLive } from './story';
import type { Run } from './types';

export interface Line {
  name: string;
  values: number[];
  /** The main line is the one to read. The other one is there to compare it with. */
  main?: boolean;
  dashed?: boolean;
}

const look = ({ main, dashed }: Line) => `line${main ? ' main' : ''}${dashed ? ' dashed' : ''}`;

interface Props {
  weeks: string[];
  lines: Line[];
  /** Values above the top are cut off there and written out. */
  top: number;
  ticks: number[];
  write: (value: number) => string;
  label: string;
  height?: number;
  /** Shows below the chart when versions went live and when the alarm rang. */
  run?: Run;
  at?: number;
  pick?: (week: number) => void;
}

const LEFT = 52;
const RIGHT = 14;
const ABOVE = 20;
const MONTHS = 24;
const ROW = 34;
/** Room for a value written above the chart, and for one digit of a version number. */
const VALUE = 46;
const DIGIT = 9;

function useWidth() {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  useEffect(() => {
    // A hidden view has no width. The last one is kept until it is shown again.
    const watch = new ResizeObserver(([entry]) => entry.contentRect.width && setWidth(entry.contentRect.width));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);
  return [box, width] as const;
}

export function WeekChart({ weeks, lines, top, ticks, write, label, height = 220, run, at, pick }: Props) {
  const [box, width] = useWidth();
  const last = weeks.length - 1;
  const step = (width - LEFT - RIGHT) / last;
  const x = (week: number) => LEFT + week * step;
  const y = (value: number) => ABOVE + (1 - Math.min(value, top) / top) * height;
  const bottom = ABOVE + height;
  const rows = run?.versions ? 2 : 0;
  const full = bottom + MONTHS + rows * ROW;

  const cut = (values: number[]) => values.map((value, week) => ({ value, week })).filter(({ value }) => value > top);

  const choose = (event: PointerEvent<SVGSVGElement>) => {
    if (!pick || (event.type === 'pointermove' && event.buttons === 0)) return;
    const { left } = event.currentTarget.getBoundingClientRect();
    pick(Math.min(last, Math.max(0, Math.round((event.clientX - left - LEFT) / step))));
  };

  return (
    <div ref={box} className="chart">
      <svg
        width={width}
        height={full}
        role="img"
        aria-label={label}
        className={pick && 'pick'}
        onPointerDown={choose}
        onPointerMove={choose}
      >
        {ticks.map((tick) => (
          <g key={tick}>
            <line className="grid" x1={LEFT} x2={width - RIGHT} y1={y(tick)} y2={y(tick)} />
            <text x={LEFT - 8} y={y(tick) + 4} textAnchor="end">
              {write(tick)}
            </text>
          </g>
        ))}
        <Months weeks={weeks} x={x} y={bottom + 18} narrow={width < 560} />
        {at !== undefined && <line className="here" x1={x(at)} x2={x(at)} y1={ABOVE} y2={full} />}
        {lines.map((line) => (
          <g key={line.name} className={look(line)}>
            <polyline points={line.values.map((value, week) => `${x(week)},${y(value)}`).join(' ')} />
            {at !== undefined && <circle cx={x(at)} cy={y(line.values[at])} r={4.5} />}
            {line.main &&
              cut(line.values).map(({ value, week }, i, all) => {
                const room = i + 1 < all.length ? x(all[i + 1].week) - x(week) : VALUE;
                return (
                  <text key={week} x={x(week) + 4 - Math.max(0, VALUE - room)} y={ABOVE - 6} textAnchor="end">
                    {write(value)}
                  </text>
                );
              })}
          </g>
        ))}
        {run?.versions && <Events run={run} weeks={weeks} x={x} y={bottom + MONTHS} end={width - RIGHT} />}
      </svg>
    </div>
  );
}

interface EventsProps {
  run: Run;
  weeks: string[];
  x: (week: number) => number;
  y: number;
  end: number;
}

function Events({ run, weeks, x, y, end }: EventsProps) {
  const starts = goLive(run);
  const rang = new Set(run.alarms?.map((alarm) => alarm.week));
  return (
    <g className="events">
      <text x={LEFT - 8} y={y + 24} textAnchor="end">
        Live
      </text>
      {starts.map(({ week, version }, i) => {
        const to = i + 1 < starts.length ? x(starts[i + 1].week) - 3 : end;
        return (
          <g key={week}>
            <rect className="span" x={x(week)} y={y + 9} width={Math.max(1, to - x(week))} height={20} rx={3} />
            {to - x(week) > DIGIT * String(version).length + 4 && (
              <text className="number" x={x(week) + 4} y={y + 24}>
                {version}
              </text>
            )}
          </g>
        );
      })}
      <text x={LEFT - 8} y={y + ROW + 21} textAnchor="end">
        Alarm
      </text>
      {weeks.map(
        (week, i) => rang.has(week) && <path key={week} className="rang" d={`M${x(i)} ${y + ROW + 9}l4.5 9h-9z`} />,
      )}
    </g>
  );
}

function Months({ weeks, x, y, narrow }: { weeks: string[]; x: (week: number) => number; y: number; narrow: boolean }) {
  const firsts = weeks.flatMap((week, i) => (Number(week.slice(8)) <= 7 ? [{ week, i }] : []));
  return firsts
    .filter((_, i) => !narrow || i % 3 === 0)
    .map(({ week, i }) => (
      <text key={week} x={x(i)} y={y} textAnchor="middle">
        {day(week, false).replace(/^\d+ /, '').slice(0, 3)}
      </text>
    ));
}

export function Legend({ lines, events }: { lines: Line[]; events?: boolean }) {
  return (
    <ul className="legend">
      {lines.map((line) => (
        <li key={line.name}>
          <svg width="26" height="10" aria-hidden="true" className={look(line)}>
            <polyline points="1,5 25,5" />
          </svg>
          {line.name}
        </li>
      ))}
      {events && (
        <>
          <li>
            <svg width="26" height="14" aria-hidden="true" className="events">
              <rect className="span" width="26" height="14" rx="3" />
            </svg>
            Number of the live version
          </li>
          <li>
            <svg width="12" height="10" aria-hidden="true" className="events">
              <path className="rang" d="M6 0l5 10h-10z" />
            </svg>
            The alarm rang
          </li>
        </>
      )}
    </ul>
  );
}
