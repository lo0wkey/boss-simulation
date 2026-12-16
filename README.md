# Beat the January Rush: Simulating and Redesigning the San Gabriel BOSS

PC27 Modelling and Simulation - Final Capstone (Milestone 2), A.Y. 2026-2027

A discrete-event simulation (Python + SimPy) of the City of San Gabriel's
Business One-Stop Shop (BOSS) during the January business-permit rush. The model
reproduces the current ("as-is") process, is checked against the observed day in the case,
and is then used to test improvement options against the Mayor's targets.

## The system being modelled

Applicants go through: **Screening (3 staff) -> Assessment (6 assessors) -> Payment (4 tellers) -> Releasing (3 staff)**.
About 15% are missing a document: they leave the line for 15-45 minutes, return and are assessed a second time
(the second assessment always passes). Arrivals are Poisson with a different rate in each hour (50, 60, 55, 40, 25, 45, 35, 20
per hour from 8:00 AM to 4:00 PM). The model runs until the last applicant is released.
All service-time distributions are taken from Table 2 of the case.

## Mayor's targets

1. Average time in BOSS of 45 minutes or less
2. At least 95% of applicants finish within 2 hours
3. Everyone released by 5:00 PM (in this project: on at least 95% of simulated days)
4. Lowest reasonable cost

## Files

| File | What it does |
|---|---|
| `boss_sim.py` | The simulation model. Running it prints the baseline (S0) results. |
| `verify.py` | Verification checks and validation against the observed day. |
| `run_scenarios.py` | Prints a console comparison of assessor counts and the improvement options. |
| `make_charts.py` | Runs scenarios S0-S4 and the sensitivity analysis, then saves all tables and charts. |
| `results/` | `scenario_comparison.csv`, `sensitivity.csv` |
| `figures/` | Scenario bars, assessment-queue line chart, sensitivity charts and the D4 dashboard |

## How to run

You need Python 3.10 or newer.

**Windows (PowerShell)**
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**Mac / Linux**
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then run, one command at a time:
```
python boss_sim.py        # baseline results (a few seconds)
python verify.py          # verification and validation checks
python make_charts.py     # all scenarios, sensitivity, charts, CSV files (about 1 minute)
```
Every replication uses a fixed random seed (1000, 1001, ...), so the results are reproducible.
`make_charts.py` uses 300 simulated days per scenario and 60 per sensitivity point; change `N_SCEN` and `N_SENS`
at the top of the file to use fewer or more.

## Scenarios

| Scenario | Description | Season cost |
|---|---|---|
| S0 | Baseline: current BOSS, 6 assessors | P0 |
| S1 | 7 assessors (smallest number that meets targets 1 and 2) | P11,700 |
| S2 | Online pre-assessment (e-BOSS), 40% adoption | P150,000 |
| S3 | Online appointment slots (even arrivals, about 41 per hour) | P50,000 |
| S4 | Combination: e-BOSS 40% + 7 assessors | P161,700 |

Extra assessors cost P900 per assessor per day for 13 working days.

## Main results (300 simulated days per scenario, mean)

| Scenario | Avg time (min) | Within 2 h | Days done by 5 PM |
|---|---|---|---|
| S0 | 67.4 | 90.7% | 43.7% |
| S1 | 39.9 | 98.0% | 93.3% |
| S2 | 26.9 | 99.9% | 95.0% |
| S3 | 41.2 | 97.8% | 23.7% |
| S4 | 22.9 | 100% | 95.7% |

The 95% confidence intervals are in `results/scenario_comparison.csv`.

## Verification and validation

- Arrivals equal departures in every replication.
- With the missing-documents rate set to 0%, the second-assessment loop is never used.
- With almost no arrivals, the assessment queue is about 0 and the average time is close to the pure service time plus the loop delay.
- Validation: the baseline average time in BOSS is 67.4 min against the observed 76 min, a 11.3% error.
  The case gives only one observed day, so some difference is expected from day-to-day variation.

## Assumptions

- Pre-assessed (online) applicants still pass Screening, and use the Triangular(2, 3, 5) assessment time; if they
  are missing a document (5%) they follow the same 15-45 minute loop.
- Queues are first-come, first-served; applicants do not give up or leave the line.
- Staff are available all day (breaks are staggered, as stated in the case).
- "Even arrivals" (appointment slots) are modelled as a constant Poisson rate of 41 applicants per hour.
- Utilisation and average queue length are measured from 8:00 AM to the time the last applicant is released.

## Limitations

- One observed day is used for validation.
- Service times are assumed independent of the queue length and of the staff.
- Late-arriving applicants with missing documents can push the last release past 5:00 PM no matter how many assessors are hired.

## AI-use declaration

Claude (Anthropic) was used to help build and test the SimPy model, write the scenario and chart scripts,
and draft explanations. The author reviewed, ran and is responsible for all the code and results.
