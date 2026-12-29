/** The year as a road: one lane per policy, one painted bar per week. Copyright (c) 2026 Mohammed Aflah. MIT. */
import { useEffect, useRef, useState, type PointerEvent } from 'react';
import { count, day, moment, NAMES, percent } from './story';
import { LIVE, type Lane, type Replay } from './types';

interface Props {
  replay: Replay;
  at: number;
  ride: (at: number) => void;
}

const LANE = { height: 92, name: 24, bars: 48 };
/** Half the width of the bicycle, so the slider's thumb and the bars line up. */
const EDGE = 22;
const TALLEST = 0.6;

function useWidth() {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(1000);
  useEffect(() => {
    const watch = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    watch.observe(box.current!);
    return () => watch.disconnect();
  }, []);
  return [box, width] as const;
}

export function Road({ replay, at, ride }: Props) {
  const [box, width] = useWidth();
  const last = replay.weeks.length - 1;
  const step = (width - 2 * EDGE) / last;
  const x = (week: number) => EDGE + week * step;
  const height = LANE.height * LIVE.length;

  const steer = (event: PointerEvent<SVGSVGElement>) => {
    if (event.type === 'pointermove' && event.buttons === 0) return;
    const left = event.currentTarget.getBoundingClientRect().left;
    ride(Math.min(last, Math.max(0, Math.round((event.clientX - left - EDGE) / step))));
  };

  return (
    <div className="road" ref={box}>
      <input
        type="range"
        min={0}
        max={last}
        value={at}
        onChange={(event) => ride(Number(event.target.value))}
        aria-label="Week of 2012"
        aria-valuetext={`Week of ${day(replay.weeks[at])}, ${count(replay.rentals[at])} rentals`}
      />
      <svg
        width={width}
        height={height}
        role="img"
        aria-label="Weekly error of each policy through 2012. The table below gives the numbers for the chosen week."
        onPointerDown={steer}
        onPointerMove={steer}
      >
        {LIVE.map((lane, row) => (
          <g key={lane} transform={`translate(0 ${row * LANE.height})`}>
            <LaneBars replay={replay} lane={lane} x={x} step={step} width={width} at={at} />
            {row > 0 && <line className="divider" x1={0} x2={width} y1={0} y2={0} />}
          </g>
        ))}
        <line className="here" x1={x(at)} x2={x(at)} y1={0} y2={height} />
      </svg>
      <Months weeks={replay.weeks} x={x} narrow={width < 600} />
    </div>
  );
}

interface LaneProps {
  replay: Replay;
  lane: Lane;
  x: (week: number) => number;
  step: number;
  width: number;
  at: number;
}

function LaneBars({ replay, lane, x, step, width, at }: LaneProps) {
  const { error, versions } = replay.runs[lane];
  const base = LANE.name + LANE.bars;
  const starts = versions?.flatMap((v, i) => (i === 0 || versions[i - 1] !== v ? [i] : [])) ?? [];
  return (
    <>
      {starts.map((week, i) => {
        const from = i ? x(week) - step / 2 : 0;
        const to = i < starts.length - 1 ? x(starts[i + 1]) - step / 2 : width;
        return i % 2 === 1 && <rect key={week} className="green" x={from} width={to - from} height={LANE.height} />;
      })}
      <text className="name" x={8} y={17}>
        {NAMES[lane]}
      </text>
      {error.map((value, week) => {
        const tall = (Math.min(value, TALLEST) / TALLEST) * LANE.bars;
        const { light } = moment(replay, lane, week);
        return (
          <g key={replay.weeks[week]}>
            <rect
              className={week === at ? 'bar chosen' : 'bar'}
              x={x(week) - step * 0.34}
              width={step * 0.68}
              y={base - tall}
              height={tall}
            />
            {light === 'alarm' && <Sign x={x(week)} y={base + 9} size={Math.min(5, step * 0.55)} />}
          </g>
        );
      })}
      {starts.map((week) => (
        <text key={week} className="version" x={x(week)} y={base + 14} textAnchor="middle">
          {versions![week]}
        </text>
      ))}
    </>
  );
}

/** A yellow warning diamond. */
function Sign({ x, y, size }: { x: number; y: number; size: number }) {
  return <path className="sign" d={`M${x} ${y - size}l${size} ${size}l${-size} ${size}l${-size} ${-size}z`} />;
}

function Months({ weeks, x, narrow }: { weeks: string[]; x: (week: number) => number; narrow: boolean }) {
  const firsts = weeks.flatMap((week, i) => (Number(week.slice(8)) <= 7 ? [{ week, i }] : []));
  return (
    <div className="months" aria-hidden="true">
      {firsts
        .filter((_, i) => !narrow || i % 3 === 0)
        .map(({ week, i }) => (
          <span key={week} style={{ left: x(i) }}>
            {day(week, false).replace(/^\d+ /, '').slice(0, 3)}
          </span>
        ))}
    </div>
  );
}

export function Key() {
  return (
    <ul className="key">
      <li>
        <i className="k-bar" /> Taller bar, larger error that week (cut off at {percent(TALLEST)})
      </li>
      <li>
        <i className="k-green" /> A colour change and a number: a new version went live
      </li>
      <li>
        <i className="k-sign" /> The alarm rang and nobody acted
      </li>
    </ul>
  );
}
