# MLOps Pipeline

The full life of a production model, on two years of real bike rentals: checked data, repeatable training, a registry with promotion rules, a service in a container, an alarm for stale models, retraining and rollback. The year 2012 is replayed week by week to measure which of these steps were worth it.

![The year 2012 week by week, with the live version and the alarms](docs/pictures/replay.png)

**Live:** https://mlops.aflah.xyz/ · **Documentation:** https://mlops.aflah.xyz/documentation/ · **Paper:** [docs/PAPER.md](docs/PAPER.md)

| Six policies compared, dark theme | Every version with its test and decision | Documentation in the site |
|---|---|---|
| ![Six policies compared, dark theme](docs/pictures/policies-dark.png) | ![Every version with its test and decision](docs/pictures/registry.png) | ![Documentation in the site](docs/pictures/documentation.png) |

## Features

- Stops before training when the data is damaged, and warns about the oddities it can live with
- Keeps every model version with a card: data hash, code commit, settings, scores and file hash
- Promotes a new version only when it beats the live one on a week neither has seen
- Goes back a version with one command
- Serves forecasts from a locked-down container, and keeps the old version when a new model file is bad
- Measures its own alarm: how often it rings for nothing, and how late it is when something changes

## Run it

The [live demo](https://mlops.aflah.xyz/) shows the saved results. You need Python 3.12 or newer. The first command downloads 0.3 MB:

```bash
pip install -e .
bikeops check                     # download and check the data
bikeops run --week 2012-01-02     # the weekly job: trains the first version
bikeops run --week 2012-02-06     # five weeks later: the alarm rings and a new version goes live
bikeops status                    # every decision so far
bikeops serve                     # forecasts at http://127.0.0.1:8000/docs
bikeops rollback                  # the running service follows within seconds
```

To repeat the measurements, use `bikeops tune` and then `bikeops replay`. To try the container, run `bash container-test.sh` with Docker.

To open the page, you also need Node.js 22 or newer:

```bash
bikeops export
cd web && npm install && npm run dev
```

## Results

52 weeks of 2012, 2 January to 30 December: 8,686 hours and 2,044,553 rentals. Every setting was chosen on 2011. Error is all misses added up, as a share of all rentals (WAPE). Brackets hold 95% ranges, from drawing runs of four weeks again 10,000 times.

| Policy | Error | New versions trained | Error with no weather inputs |
|---|---|---|---|
| Never retrain | 32.8% (29.6% to 35.6%) | None | 46.6% (41.9% to 50.2%) |
| Copy last week, no model | 25.7% (22.3% to 30.1%) | None | 25.7% (22.3% to 30.1%) |
| Retrain when the alarm rings | 17.9% (15.9% to 20.6%) | 10, 8 went live | 26.0% (21.6% to 31.7%) |
| Retrain every four weeks | 17.3% (15.1% to 20.1%) | 12, 8 went live | 26.7% (21.8% to 33.2%) |
| Never retrain, but correct the total | 17.1% (15.5% to 19.3%) | None | 23.1% (20.4% to 26.8%) |
| Retrain every four weeks, no test before going live | 16.9% (14.5% to 19.9%) | 12, 12 went live | 25.2% (20.6% to 31.2%) |

- **A model left alone goes stale.** Its error was 15.5 points (10.9 to 19.3) higher than with retraining every four weeks, and 7.1 points (0.8 to 12.0) higher than copying last week.
- **The alarm did not beat the calendar.** The difference was 0.7 points (-0.02 to 1.4), so there is no clear winner, though the range leans towards the calendar.
- **Correcting the total did as well as retraining.** The old model's forecasts were scaled by how far their total was off over the last four weeks. The difference from retraining every four weeks was -0.2 points (-1.6 to 1.2). Most of what went stale was the size of demand, not its pattern.
- **Testing each version first did not lower the error.** The test refused 4 of 12 versions and cost 0.4 points (-0.2 to 0.9), which is no clear difference. It is insurance against a bad version, and 2012 had none.
- **Weather does much of the work.** The replay uses the weather that really came. With no weather inputs, the difference between retraining every four weeks and copying last week was 1.0 points (-1.9 to 4.3): no clear difference.

**The alarm.** It rang 2 times in 52 weeks when nothing was wrong. For that test, each week of 2012 was forecast by a model that had seen the weeks on both sides of it, so it could not be stale. Known changes were then injected from 37 different starting weeks. A wait of 1 week means the first Monday after the change began:

| Injected change (not real) | Usual wait for the alarm | Found within 4 weeks |
|---|---|---|
| Demand up 30% | 1 week | 37 of 37 |
| Demand up 15% | 2 weeks | 33 of 37 (78% to 97%) |
| Demand down 15% | 2 weeks | 34 of 37 (81% to 100%) |
| Demand down 30% | 1 week | 37 of 37 |
| Clock one hour late | 2 weeks | 37 of 37 |
| Thermometer stuck at 5 °C | 1 week | 37 of 37 |

A common alarm on the inputs (PSI above 0.2 on the weather) would have rung in 52 of 52 weeks, because seasons change.

**The service.** The container holds 289 MB unpacked. Timed on the GitHub runner that built it (AMD EPYC 9V74 80-Core Processor), with the caller on the same machine:

| Callers at once | Forecasts asked | Half within | 95% within | 99% within | Per second |
|---|---|---|---|---|---|
| 1 | 2,000 | 1.8 ms | 2.1 ms | 2.6 ms | 547 |
| 8 | 2,000 | 15.9 ms | 19.9 ms | 22.9 ms | 499 |

## Test it

```bash
pip install -e .[dev]
pytest
cd web && npm install && npm test
```

GitHub also builds the container on every push, starts it, and gives it a damaged model.

## How it works

![Architecture of MLOps Pipeline](docs/architecture.svg)

1. The records are downloaded, checked against a known hash, and tested for gaps, repeats and impossible values.
2. Each Monday, the live version's finished weeks are scored. The alarm rings when the total or the misses pass limits chosen on 2011.
3. A new version is trained on all but the newest week and tested on that week against the live one.
4. If it wins by at least 2%, the registry points to it. The service sees the change, checks the file's hash and switches.
5. The replay runs these same steps through 2012 for each policy, and compares them on the same weeks.

## Limits

- The replay knows the weather that really came. A real forecast would be less exact, so its error should lie between the two error columns
- One city and one year of replay, with steady growth. In a year with a sudden break, the alarm might matter more
- Christmas week went badly. Misses were larger than all rentals for every policy except the untouched model, whose low forecasts happened to fit
- Rental counts are assumed complete by Monday. Late or corrected data was not tested
- No other model type was compared
- The false alarm count rests on 52 weeks, so the true rate is uncertain
- The service has no login and was timed on one machine for a few seconds. It has not run in production
- Nothing starts the weekly job by itself. The data ends in 2012, so there is nothing new to fetch

## Documentation

| Page | What it answers |
|---|---|
| [Overview](https://mlops.aflah.xyz/documentation/overview/) | What the pipeline does and how one week passes through it. |
| [Run it](https://mlops.aflah.xyz/documentation/run/) | Train the first version, start the forecast service and roll a version back. |
| [Data and model](https://mlops.aflah.xyz/documentation/data/) | Where the records come from, how they are checked, and how the forecast is made. |
| [Registry and alarm](https://mlops.aflah.xyz/documentation/registry/) | When a new version goes live, how to go back, and what makes the alarm ring. |
| [Results](https://mlops.aflah.xyz/documentation/results/) | Every policy over 52 weeks, the alarm test and the speed of the service. |
| [Code and tests](https://mlops.aflah.xyz/documentation/code/) | Where everything is and how to test it. |
| [Limits and licence](https://mlops.aflah.xyz/documentation/limits/) | What the results do not show, and whose data and work is used. |
| [Research paper](https://mlops.aflah.xyz/documentation/paper/) | Question, method, data, results, failures and references. |

The pages are built from this file and [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md) by `node site/build.mjs`, and the tests fail when they are out of date.

## Credits

- Typeface [Public Sans](https://github.com/uswds/public-sans), SIL Open Font Licence, and icons from [Phosphor](https://phosphoricons.com), MIT
- [Bike Sharing](https://doi.org/10.24432/C5W894) by Hadi Fanaee-T, UCI Machine Learning Repository, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), from Capital Bikeshare records. Changed as described in the documentation. Introduced in Fanaee-T and Gama, [Event labeling combining ensemble detectors and background knowledge](https://doi.org/10.1007/s13748-013-0040-3), 2013
- [NumPy](https://numpy.org), [pandas](https://pandas.pydata.org), [FastAPI](https://fastapi.tiangolo.com), [Prometheus client](https://github.com/prometheus/client_python) and [React](https://react.dev)

## Support

Questions or bugs: [support@aflah.xyz](mailto:support@aflah.xyz)

## Licence and copyright

Copyright © 2026 Mohammed Aflah ([aflah.xyz](https://aflah.xyz)). Released under the [MIT Licence](LICENSE). Third-party parts keep their own licences.
