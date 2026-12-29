/** The page. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useEffect, useState } from 'react';
import { Docks } from './Docks';
import { Machine } from './Machine';
import { AlarmTest, Year } from './Results';
import { Key, Road } from './Road';
import { percent } from './story';
import type { Report } from './types';

/** 2 April 2012: growth is plain, and the policies have started to part. */
const FIRST_STOP = 13;

async function getReport(): Promise<Report> {
  const response = await fetch('./report.json');
  if (!response.ok) throw new Error('The results could not be loaded. Run "bikeops export" first.');
  return response.json();
}

export function App() {
  const [report, setReport] = useState<Report>();
  const [problem, setProblem] = useState('');
  useEffect(() => {
    getReport().then(setReport, (error: Error) => setProblem(error.message));
  }, []);
  if (problem) return <p className="notice">{problem}</p>;
  if (!report) return <p className="notice">Loading the year</p>;
  return <Ride report={report} />;
}

function Ride({ report }: { report: Report }) {
  const [at, setAt] = useState(FIRST_STOP);
  const { replay } = report;
  const { never, monthly, alarm, level } = replay.errors;
  return (
    <>
      <header>
        <h1>How do you keep a forecast from going stale?</h1>
        <div>
          <p>
            In 2012 the bike sharing scheme in Washington, D.C. grew fast. A model trained on 2011 knew nothing of that.
            This replays the year week by week with real rental records, as if live, and compares ways to keep up.
          </p>
          <p>
            Left alone, the model&rsquo;s misses added up to {percent(never[0])} of rentals. Retraining on a calendar (
            {percent(monthly[0])}), retraining on an alarm ({percent(alarm[0])}) and simply correcting the total (
            {percent(level[0])}) all kept up about equally well.
          </p>
        </div>
      </header>
      <main>
        <section>
          <h2>Ride through 2012</h2>
          <p>Drag the bicycle, or use the arrow keys, to choose a week.</p>
          <Road replay={replay} at={at} ride={setAt} />
          <Key />
          <Docks replay={replay} at={at} />
        </section>
        <Year report={report} />
        <AlarmTest report={report} />
        <Machine report={report} />
      </main>
      <footer>
        <p>
          © 2026 Mohammed Aflah. Questions: <a href="mailto:support@aflah.xyz">support@aflah.xyz</a>.{' '}
          <a href="https://github.com/Mohd-Aflah/mlops-pipeline">Code on GitHub</a>.
        </p>
        <p>
          Data: <a href="https://doi.org/10.24432/C5W894">Bike Sharing</a> by Hadi Fanaee-T, UCI Machine Learning
          Repository, CC BY 4.0, from Capital Bikeshare records. Units were changed and faulty humidity readings
          removed.
        </p>
      </footer>
    </>
  );
}
