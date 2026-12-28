# Data

| File | Content |
|---|---|
| `outcome_counts.csv` | Outcome of all 672 runs, one row per run, class and tier |
| `windows/window_repNN.csv` | Severity of the 12 Beijing stations in window NN, 60 hourly records |
| `windows/device_tiers_repNN.csv` | Class of the 1,000 device streams in window NN |
| `windows/windows.csv` | Start, share of each class and realised correlation of every window |
| `correlation/WINDOW_rhoRRR_dD.csv` | Class of the 1,000 streams at target correlation RRR/100, draw D |
| `correlation/window_near.csv` | Station severities of the window near cloud capacity |
| `correlation/correlation.csv` | Realised correlation and High load of these workloads |
| `index/beijing_severity.csv.gz` | Severity index and limit exceedance for every station-hour |

Windows are numbered from 0 here and from 1 in the paper. The windows below and above cloud capacity in
the correlation experiment are windows 4 and 9.

## outcome_counts.csv

| Column | Meaning |
|---|---|
| `stage` | P primary, U equal deadlines, K cloud capacity, R correlation, L constant lengths, T old load readings, S few helping devices, B budget of yielding, F faster edge, D fewer devices |
| `configuration` | Unique name of the run |
| `rule` | Placement rule, see `simulator/defaultclasses/PlacementRules.java`. `high-first` is `load-aware` with High-first queues |
| `workload`, `seed` | Workload file and simulator seed |
| `devices`, `edge_mips`, `cloud_cores` | Number of devices, clock of the edge cores, cores of the cloud |
| `uniform_deadline` | 1 if every class has a deadline of 1.0 s |
| `budget` | Share of the deadline that Low tasks may use. Only `yield` reads it |
| `refresh_s` | Time for which one load reading is reused |
| `share` | Share of the devices that run tasks of others |
| `length` | Exponential or constant task lengths |
| `class`, `generated` | Severity class and the number of its tasks created |
| `tier`, `returned` | Where the tasks ran and how many came back |
| `in_time`, `within_10s`, `within_60s`, `within_300s` | Tasks that returned within their deadline, 10, 60 and 300 s |
| `delay_s`, `network_s`, `wait_s` | Sums over the returned tasks |
| `network_estimate_s`, `wait_estimate_s` | Sums of the estimates made when the tasks were placed |

Completion in the paper is `in_time / generated`, summed over the tiers.

## Sources

The severity values are computed from two datasets of the UCI Machine Learning Repository, both
CC BY 4.0. The raw records are not included.

- De Vito, S. (2008) Air Quality. https://doi.org/10.24432/C59K5F
- Chen, S. (2017) Beijing Multi-Site Air Quality. https://doi.org/10.24432/C5RK5G
