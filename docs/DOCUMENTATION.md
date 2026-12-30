# MLOps Pipeline: documentation

## Files

| File | Purpose |
|---|---|
| `bikeops/data.py` | Downloads the data, checks its hash and contents, and stops the pipeline when a check fails |
| `bikeops/model.py` | The model and its inputs, shared by training and the service |
| `bikeops/registry.py` | Saves, promotes and rolls back versions |
| `bikeops/alarm.py` | The alarm, and the input shift score it is compared with |
| `bikeops/pipeline.py` | One Monday's work: watch, retrain, test, promote |
| `bikeops/replay.py` | Replays 2012 for every policy, and chooses the settings on 2011 |
| `bikeops/study.py` | Measures false alarms and waits |
| `bikeops/scores.py` | The error and its 95% range |
| `bikeops/api.py`, `bikeops/speed.py`, `bikeops/cli.py` | The service, its timing and the command line |
| `Dockerfile`, `container-test.sh` | The image, and the test that tries to break it |
| `results/` | Measured results, written by the Measure workflow |
| `web/` | The page, which shows the saved results |
| `site/` | The menu, the page settings and the builder of the documentation pages |
| `docs/PAPER.md` | The research paper: question, method, data, results, limits and references |

## Data

[Bike Sharing](https://doi.org/10.24432/C5W894) holds hourly rentals of Capital Bikeshare in Washington, D.C. for 2011 and 2012, with the weather. The licence is CC BY 4.0. The file is downloaded, not stored here, and refused unless its SHA-256 is `b70182d0d0508e9abbb79306ce5c0cec34869000f8220175ac83d11dbe845401`.

| Check | Found | On failure |
|---|---|---|
| No empty values | 0 empty | Stop |
| Values in a sensible range | 0 outside | Stop |
| Each hour appears once | 0 repeated | Stop |
| Hours are in order | in order | Stop |
| Weekdays agree with the dates | 0 disagree | Stop |
| No week with a broken feed | 164 hours missing, at most 36 in one week | Stop |
| No missing hours | 164 hours missing, at most 36 in one week | Warning |
| Humidity sensor working | 22 hours of zero humidity, set to missing | Warning |

- The columns `casual` and `registered` add up to the answer. They are never read.
- 165 hours have no record, 164 of them in full weeks. They are left out, not filled in. Most fall at night or during storms, such as Hurricane Sandy in October 2012, when 36 hours are missing.
- Humidity is zero for all of 10 March 2011, which is a failed sensor. Those hours are marked as missing and get a typical value.
- Temperatures use the scale on the UCI page, -8 to 39 degrees. The file's own readme says something else (divide by 41), which would give Washington a January average near 8 degrees.

## The model

A Poisson regression with 256 inputs: the hour of the week, the hour on working days and days off, holidays, weather, temperature by part of the day, humidity and wind. It is fitted with Newton steps in NumPy.

- **Why not boosted trees.** This project is about the life of a model. A regression trains in seconds, gives the same file every time, and is saved as plain JSON numbers. Loading a pickled model can run code; loading this cannot. No other model type was compared, so a stronger one may exist.
- **No date or month goes in.** With one year of history, a model cannot tell a season from growth.
- **Repeatable.** The same rows and settings give the same bytes. A test checks it. The tuning and replay results made on a Windows laptop with Python 3.14 and on GitHub's Linux runner with Python 3.13 were identical files.

Settings were picked by the lowest error with retraining every four weeks, from 2011-06-27 to 1 January 2012:

| Weeks to count half | Shrinkage | Weeks held for the test | Error |
|---|---|---|---|
| All equal | 0.0001 | 1 | 21.4% |
| All equal | 0.0001 | 2 | 21.8% |
| All equal | 1e-05 | 1 | 21.3% |
| All equal | 1e-05 | 2 | 21.7% |
| 26 | 0.0001 | 1 | 20.7% |
| 26 | 0.0001 | 2 | 21.2% |
| 26 | 1e-05 | 1 | 20.6% |
| 26 | 1e-05 | 2 | 21.1% |
| 13 | 0.0001 | 1 | 20.0% |
| 13 | 0.0001 | 2 | 20.6% |
| 13 | 1e-05 | 1 | 19.9% |
| 13 | 1e-05 | 2 | 20.5% |
| 8 | 0.0001 | 1 | 19.4% |
| 8 | 0.0001 | 2 | 20.0% |
| 8 | 1e-05 | 1 | 19.3% |
| 8 | 1e-05 | 2 | 19.9% |
| 4 | 0.0001 | 1 | 18.5% |
| 4 | 0.0001 | 2 | 18.8% |
| 4 | 1e-05 | 1 | 18.4% |
| 4 | 1e-05 | 2 | 18.7% |
| 2 | 0.0001 | 1 | 19.3% |
| 2 | 0.0001 | 2 | 19.6% |
| 2 | 1e-05 | 1 | 18.9% |
| 2 | 1e-05 | 2 | 19.4% |

The total correction uses the last 4 weeks. The choice hardly mattered: 1 week 20.6%, 2 weeks 20.6%, 4 weeks 20.5%, 8 weeks 20.5%.

## The registry

```
registry/
  live.json                 the line of promoted versions, and a log of every decision
  versions/0003/model.json  the weights
  versions/0003/card.json   where it came from
```

A card holds the weeks trained on, the data hash, the code commit, the settings, the test scores, the range of weather seen, and the hash of the model file. The hash is checked before every load.

**Promotion rule.** A new version is trained on everything except the newest week, then both versions forecast that week, which neither has seen. The new one must cut the live one's error by at least 2%. The file that was tested is the file that ships. Refused versions are kept for the record. The 2% was set by judgement before 2012 was replayed.

**Rollback.** `bikeops rollback` returns to the version that was live before. It checks that version's hash first, and changes nothing if the file is bad.

A hash finds damage and mix-ups. It does not stop someone who can write to the registry, because they could change the card too.

## The alarm

It looks at the live version's last 2 finished weeks, together. It rings when total rentals are more than 13% away from the forecast total, or when misses pass 28% of rentals. The first limit finds growth. The second finds faults that move rentals between hours, such as a wrong clock.

Both limits were chosen on 2011 only, on models that could not be stale. Of all limits with at most 1 false alarm in 52 weeks, these found injected changes soonest (missed changes count as 13 weeks):

| Weeks watched | Limit on the total | Limit on misses | Average wait in weeks |
|---|---|---|---|
| 1 | 25% | 45% | 4.98 |
| 2 | 13% | 28% | 1.89 |
| 3 | 13% | 26% | 2.39 |
| 4 | 9% | 30% | 2.46 |

After an alarm the policy retrains, and the promotion rule still applies. If the new version is refused, the alarm keeps ringing and it tries again a week later.

## How the replay stays honest

- Each Monday, a policy sees only finished weeks. A test changes all later weeks and checks that no earlier forecast or decision moves.
- The replay uses the same code as the weekly job, with a real registry in a temporary folder.
- Neighbouring weeks are alike, so the 95% ranges draw runs of four weeks. Differences are measured on the same drawn weeks. `results/replay.json` also holds the narrower ranges from drawing single weeks.

## The service

| Path | Purpose |
|---|---|
| `POST /predict` | Rentals for one hour |
| `GET /health` | The serving version, and a note if a newer one was refused |
| `GET /model` | The card of the serving version |
| `GET /metrics` | Requests, response times, the serving and wanted versions and refused model files, for Prometheus |

It refuses weather outside what the version saw in training, dates more than 13 weeks after its training data, unknown fields and time zones, and says why. It looks at the registry every five seconds. A new version is loaded and checked before the old one is let go, so a bad file never interrupts it.

Useful alerts are `bikeops_model_version != bikeops_wanted_version` and any rise in `bikeops_model_load_failures_total`.

## The container

The image holds the service only. It runs as user 10001, with a read-only file system, no Linux capabilities and the registry mounted read-only. `container-test.sh` runs on GitHub for every push. It builds the image, asks for a forecast, rolls back, damages the newest model file, points the registry at it, and checks that the old version keeps serving. The image is not published anywhere.

## Support

support@aflah.xyz

Copyright © 2026 Mohammed Aflah
