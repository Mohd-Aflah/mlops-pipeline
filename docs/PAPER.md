# Which parts of an MLOps pipeline earned their place? A week-by-week replay of 2012

Mohammed Aflah, 2026. Technical report, not peer reviewed.

## Abstract

Guides to machine learning operations recommend retraining, drift alarms, tests before release and rollback, but they rarely measure what each part brings. This report builds a complete small pipeline for hourly bike rentals in Washington, D.C. and replays the year 2012 week by week under six policies. All settings were chosen on 2011. A model that was never retrained had an error of 32.8% of all rentals, against 17.3% with retraining every four weeks. An alarm that triggered retraining did no better than the calendar (17.9%). The cheapest policy, the old model with its total corrected by the last four weeks, was as good as retraining (17.1%). Testing each new version before release refused 4 of 12 versions and brought no measurable gain. With known changes injected, the alarm found most of them within two weeks and gave 2 false alarms in 52 weeks. A usual input drift score would have rung in every week. The study covers one city and one year, so the ranking may differ elsewhere.

## Introduction

A forecast model in use goes stale when the world changes. The usual answers are to retrain on a calendar, to retrain when a monitor rings, to test a new version against the old one, and to keep a way back. Each of these costs work. This project asks which of them were worth it on one real data stream.

The questions are:

1. How much does a model lose when nobody touches it?
2. Does an alarm beat a fixed calendar?
3. Does a test before release lower the error?
4. How good is the alarm itself: how often does it ring for nothing, and how late is it?

The model and the monitoring ideas are standard. What is different is that every policy runs through the same code as the weekly job, on the same weeks, with ranges for the differences, and that very simple policies are included. The alarm is also measured on models that cannot be stale, so a false alarm has a clear meaning.

## Related work

Sculley et al. described how the model is a small part of a real system and how the parts around it create debt [1]. Breck et al. turned such experience into a list of tests for readiness [2]. Kreuzberger et al. define the roles and parts of MLOps [3], and Paleyes et al. collect problems reported from real deployments [4].

Gama et al. survey ways to adapt to concept drift, including methods that watch the error of the model [5]. Lu et al. give a later review [6]. Rabanser et al. compare methods that look for a shift in the data [7]. The alarm in this project watches the errors, and a score on the inputs is measured beside it.

The data were introduced by Fanaee-T and Gama for detecting events [8].

## Data

| Item | Value |
|---|---|
| Source | Bike Sharing, UCI Machine Learning Repository [9], from Capital Bikeshare records |
| Licence | CC BY 4.0 |
| Period | 2011 and 2012, hourly, with the weather |
| Hours | 17,379 |
| Settings chosen on | 2011 |
| Replay | 2 January to 30 December 2012: 52 weeks, 8,686 hours, 2,044,553 rentals |

The file is refused unless its SHA-256 hash matches. Eight checks run before training. Six can stop the pipeline. Two only warn, and both did: 164 hours are missing in full weeks, and 22 hours have a humidity of zero, which is set to missing.

The columns `casual` and `registered` add up to the answer and are never read.

## Method

**Model.** A Poisson regression [10] with 256 inputs x: hour of the week, hour on working days and days off, holiday, weather, temperature by part of the day, humidity and wind. The expected number of rentals is exp(w . x). No date or month is given, because with one year of history a model cannot tell a season from growth.

The weights minimise

```
sum over hours of a_t * ( exp(w . x_t) - y_t * (w . x_t) ) + (r / 2) * |w|^2
a_t = 0.5 ^ (age of the week / h), scaled so that sum of a_t * y_t = 1
```

where r is the shrinkage (the constant input is left out of it) and h is the half-life in weeks. Newton steps in NumPy find the solution. The weights are rounded to six digits and saved as plain JSON, so the same rows give the same file.

**Choice of settings.** 24 combinations of half-life, shrinkage and test length were compared by the error of four-weekly retraining on 27 June 2011 to 1 January 2012. The best had a half-life of 4 weeks, a shrinkage of 0.00001 and one test week, with an error of 18.4%.

**Release test.** A new version is trained on everything except the newest finished week. The new and the live version then forecast that week. The new one goes live only if its error is at least 2% lower than the live one's, in relative terms.

**Alarm.** It looks at the last two finished weeks of the live version and rings when

```
| rentals / forecast - 1 | > 13%   or   sum of |errors| / rentals > 28%
```

Both limits were chosen on 2011: among all limits with at most one false alarm in 52 weeks, these found injected changes soonest.

**Policies.**

- Never retrain.
- Never retrain, but multiply the forecast by (rentals / forecast) of the last four weeks.
- Retrain every four weeks, with the release test.
- Retrain every four weeks, without the release test.
- Retrain when the alarm rings, with the release test.
- No model: copy the same hour of the week before.

## Experiments

**Replay.** Each Monday the policy sees only finished weeks. A test in the repository changes all later weeks and checks that no earlier forecast or decision moves.

**Error.** All absolute misses divided by all rentals (WAPE).

**Uncertainty.** Neighbouring weeks are alike. The 95% ranges therefore draw runs of four weeks, 10,000 times, in the manner of a block bootstrap [11]. Differences between two policies use the same drawn weeks.

**Weather.** The replay uses the weather that really came, which a real forecast would not know. All policies were therefore run a second time with every weather value fixed.

**The alarm alone.** Each week of 2012 is forecast by a model trained on the weeks on both sides of it. Such a model is never stale, so each alarm is false. Then six known changes are injected, each from 37 different starting weeks, and the wait is counted.

**Input drift score.** The population stability index (PSI) of temperature, humidity and wind is computed for the last four weeks against 2011, with the common limit of 0.2.

## Results

**Policies on 52 weeks of 2012**

| Policy | Error | 95% range | Versions trained, live | Error without weather |
|---|---|---|---|---|
| Never retrain | 32.8% | 29.6 to 35.6% | none | 46.6% |
| Copy last week, no model | 25.7% | 22.3 to 30.1% | none | 25.7% |
| Retrain when the alarm rings | 17.9% | 15.9 to 20.6% | 10, 8 | 26.0% |
| Retrain every four weeks | 17.3% | 15.1 to 20.1% | 12, 8 | 26.7% |
| Never retrain, correct the total | 17.1% | 15.5 to 19.3% | none | 23.1% |
| Retrain every four weeks, no release test | 16.9% | 14.5 to 19.9% | 12, 12 | 25.2% |

![Six policies compared, as the site shows them](pictures/policies-dark.png)

**Differences, in points of error**

| Comparison | Difference | 95% range |
|---|---|---|
| Never retrain, minus every four weeks | 15.5 | 10.9 to 19.3 |
| Never retrain, minus copy last week | 7.1 | 0.8 to 12.0 |
| Alarm, minus every four weeks | 0.7 | -0.02 to 1.4 |
| Corrected total, minus every four weeks | -0.2 | -1.6 to 1.2 |
| With release test, minus without | 0.4 | -0.2 to 0.9 |

**The alarm.** 2 false alarms in 52 weeks. On injected changes:

| Injected change | Median wait | Found within 4 weeks |
|---|---|---|
| Demand up 30% | 1 week | 37 of 37 |
| Demand up 15% | 2 weeks | 33 of 37 |
| Demand down 15% | 2 weeks | 34 of 37 |
| Demand down 30% | 1 week | 37 of 37 |
| Clock one hour late | 2 weeks | 37 of 37 |
| Thermometer stuck at 5 degrees | 1 week | 37 of 37 |

The input drift score was above 0.2 in 52 of 52 weeks.

**The service.** The container measures 289 MB unpacked. With one caller on the same machine, half of 2,000 forecasts came within 1.8 ms and 99% within 2.6 ms.

## Discussion

The large effect is simple: a model left alone was worse than no model at all. It had learned the demand of 2011, and demand grew.

The fix, however, did not have to be retraining. Scaling the old forecasts by their recent error in total did as well. So most of what went stale was the size of demand and not its pattern over the week. Someone who had compared only "retrain" and "do not retrain" would have missed this.

The alarm leans towards being worse than the calendar, but the range includes zero. In a year of steady growth, a calendar is hard to beat. An alarm should pay off when a sudden break comes between two dates, and 2012 had none of that kind. The injected changes show that the alarm would then react in one or two weeks.

The release test looks useless in the average error. It is insurance. No bad version was built in 2012, so there was nothing to insure against. The replay cannot say what it is worth in a year with a broken feed.

The PSI result is a warning about monitoring inputs. Weather changes with the seasons, so the score rang all the time, and told nothing about the model.

Without weather, four-weekly retraining and copying last week cannot be told apart (1.0 points, -1.9 to 4.3). Much of the advantage of the model therefore rests on knowing the weather, and a real system would lie between the two error columns.

## Limits

- One city and one year of replay, with steady growth.
- The weather that really came was used. A run with real weather forecasts was not possible with these data.
- Only one type of model was used, so a stronger one may exist.
- In the last week of the year, at Christmas, the misses were larger than all rentals for every policy except the untouched model, whose low forecasts happened to fit.
- Rental counts are assumed complete each Monday. Late data were not tested.
- The rate of false alarms rests on 52 weeks and is uncertain.
- The 2% margin of the release test was set by judgement before the replay.
- The service was timed on one machine and has never run in production.

## Ethics and safe use

The data hold hourly counts and no riders, so no person can be recognised. The error of a rental forecast has small consequences, but the pipeline is meant as a pattern, and in a field with higher stakes the release test should not be dropped because of the result above.

Each version carries a card with its data hash, code commit, settings and scores, so a forecast can be traced to its origin. The hashes find damage and mix-ups. They do not stop someone who can write to the registry.

## Reproducing this work

With Python 3.12 or newer:

```
pip install -e .
bikeops check
bikeops tune
bikeops replay
pytest
```

The download is 0.3 MB. The workflow `.github/workflows/measure.yml` repeats the same steps with pinned packages and stores `results/tuning.json`, `results/replay.json` and `results/speed.json`, from which every number here is taken. According to the documentation, a Windows laptop with Python 3.14 and the Linux runner with Python 3.13 gave identical files for tuning and replay.

The trained versions themselves are not stored. The commands `bikeops run --week 2012-01-02` and the following weeks build them again.

## References

1. D. Sculley, G. Holt, D. Golovin, E. Davydov, T. Phillips, D. Ebner, V. Chaudhary, M. Young, J.-F. Crespo, D. Dennison. Hidden Technical Debt in Machine Learning Systems. Advances in Neural Information Processing Systems 28, 2503-2511, 2015. https://papers.nips.cc/paper/5656-hidden-technical-debt-in-machine-learning-systems.pdf
2. E. Breck, S. Cai, E. Nielsen, M. Salib, D. Sculley. The ML test score: A rubric for ML production readiness and technical debt reduction. IEEE International Conference on Big Data, 1123-1132, 2017. https://doi.org/10.1109/BigData.2017.8258038
3. D. Kreuzberger, N. Kühl, S. Hirschl. Machine Learning Operations (MLOps): Overview, Definition, and Architecture. IEEE Access 11, 31866-31879, 2023. https://doi.org/10.1109/ACCESS.2023.3262138
4. A. Paleyes, R.-G. Urma, N. D. Lawrence. Challenges in Deploying Machine Learning: A Survey of Case Studies. ACM Computing Surveys 55(6), 1-29, 2022. https://doi.org/10.1145/3533378
5. J. Gama, I. Žliobaitė, A. Bifet, M. Pechenizkiy, A. Bouchachia. A survey on concept drift adaptation. ACM Computing Surveys 46(4), 1-37, 2014. https://doi.org/10.1145/2523813
6. J. Lu, A. Liu, F. Dong, F. Gu, J. Gama, G. Zhang. Learning under Concept Drift: A Review. IEEE Transactions on Knowledge and Data Engineering, 2018. https://doi.org/10.1109/TKDE.2018.2876857
7. S. Rabanser, S. Günnemann, Z. C. Lipton. Failing Loudly: An Empirical Study of Methods for Detecting Dataset Shift. 2018. https://arxiv.org/abs/1810.11953
8. H. Fanaee-T, J. Gama. Event labeling combining ensemble detectors and background knowledge. Progress in Artificial Intelligence 2, 113-127, 2013. https://doi.org/10.1007/s13748-013-0040-3
9. H. Fanaee-T. Bike Sharing. UCI Machine Learning Repository, 2013. https://doi.org/10.24432/C5W894
10. J. A. Nelder, R. W. M. Wedderburn. Generalized Linear Models. Journal of the Royal Statistical Society, Series A 135(3), 370, 1972. https://doi.org/10.2307/2344614
11. H. R. Künsch. The Jackknife and the Bootstrap for General Stationary Observations. The Annals of Statistics 17(3), 1217-1241, 1989. https://doi.org/10.1214/aos/1176347265
