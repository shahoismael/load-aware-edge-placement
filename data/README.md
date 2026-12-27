# Data

| File | Content |
|---|---|
| `outcome_counts.csv` | Outcome of all 528 configurations, 6,336 rows |
| `windows/window_repNN.csv` | Severity of the 12 Beijing stations in window NN, 60 hourly records |
| `windows/device_tiers_repNN.csv` | Class of the 1,000 device streams in window NN |
| `windows/windows.csv` | Start, share of each class and realised correlation of every window |
| `traces/window_12stations.csv` | The additional window of the correlation experiment |
| `traces/device_tiers_rhoR_dD.csv` | Class of the 1,000 streams at target correlation R, draw D |
| `traces/device_severity_rhoR_dD.csv` | Severity of the same streams |
| `index/beijing_severity.csv.gz` | Severity index and limit exceedance for every station-hour |

## outcome_counts.csv

One row per configuration, device count and severity class.

| Column | Meaning |
|---|---|
| `stage` | B1 primary, B2 cloud capacity, B3 uniform deadline, B4 unbounded escalation, B5 correlation, C bounded recourse and deadline budget |
| `configuration` | Unique name of the configuration |
| `rule` | Placement rule, named as in the main README |
| `replicate` | Window 0 to 11, or draw 0 to 2 in stage B5 |
| `edge_mips` | Clock of the edge cores. 5,000 is r = 0.25 and 20,000 is r = 1.00 |
| `cloud_fraction` | Share of the 200 cloud cores in use |
| `uniform_deadline` | 1 if every class has a deadline of 1.0 s |
| `escalation` | `on` for unbounded escalation. Only the severity-pinned rule reads it |
| `budget` | Deadline budget of Medium and Low. Only the severity-priority rule reads it |
| `workload` | Workload file of the run |
| `devices` | 1,000, 2,000, 3,000 or 4,000 |
| `class` | Low, Medium or High |
| `generated` | Tasks created |
| `returned` | Tasks that were placed and came back. `generated - returned` tasks had no feasible node |
| `succeeded` | Tasks finished within their deadline |
| `mist`, `edge`, `cloud` | Where the returned tasks ran |

Completion in the paper is `succeeded / generated`.

## Sources

The severity values are computed from two datasets of the UCI Machine Learning Repository, both
CC BY 4.0. The raw records are not included.

- De Vito, S. (2008) Air Quality. https://doi.org/10.24432/C59K5F
- Chen, S. (2017) Beijing Multi-Site Air Quality. https://doi.org/10.24432/C5RK5G
