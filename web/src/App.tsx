/** The page. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useEffect, useState, type ReactNode } from 'react';
import { AlarmTest } from './AlarmTest';
import { Head } from './Head';
import { Pipeline } from './Pipeline';
import { Policies } from './Policies';
import { Registry } from './Registry';
import { ReplayView } from './ReplayView';
import type { Report } from './types';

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

  const whenReady = (content: (report: Report) => ReactNode) =>
    report ? (
      content(report)
    ) : (
      <p className={problem ? 'note bad' : 'note'} role="status">
        {problem || 'Loading the saved results'}
      </p>
    );

  return (
    <>
      <section data-view="replay">
        <Head title="Replay of 2012">
          A model trained on 2011 forecasts bike rentals in Washington, D.C. In 2012 demand grew fast. Go through the
          year week by week and see how each way of keeping the model current would have done.
        </Head>
        {whenReady((report) => (
          <ReplayView replay={report.replay} />
        ))}
      </section>
      <section data-view="policies">
        <Head title="Policies compared">
          Six ways to keep a forecast current, measured on the same 52 weeks. Left alone, the model went stale.
          Retraining on a calendar, retraining on an alarm and correcting the total kept up about equally well.
        </Head>
        {whenReady((report) => (
          <Policies report={report} />
        ))}
      </section>
      <section data-view="alarm">
        <Head title="Alarm test">
          How often the alarm rings when nothing is wrong, and how long it takes when something is.
        </Head>
        {whenReady((report) => (
          <AlarmTest report={report} />
        ))}
      </section>
      <section data-view="registry">
        <Head title="Model registry">
          Every version is kept with a card that says where it came from. A new one goes live only when it beats the
          live one on a week neither has seen.
        </Head>
        {whenReady((report) => (
          <Registry replay={report.replay} />
        ))}
      </section>
      <section data-view="pipeline">
        <Head title="Pipeline">What runs each Monday, what the data checks found, and how fast the service is.</Head>
        {whenReady((report) => (
          <Pipeline report={report} />
        ))}
      </section>
      <p className="quiet small source">
        Data: <a href="https://doi.org/10.24432/C5W894">Bike Sharing</a> by Hadi Fanaee-T, UCI Machine Learning
        Repository, CC BY 4.0, from Capital Bikeshare records. Units were changed and faulty humidity readings removed.
      </p>
    </>
  );
}
