# Load awareness, not severity, protects urgent tasks

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25698558.svg)](https://doi.org/10.5281/zenodo.25698558)
[![Zenodo archive](https://img.shields.io/badge/Zenodo-archive-1682D4.svg)](https://zenodo.org/records/25698558)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg)](LICENSE-DATA.md)
[![Hugging Face dataset](https://img.shields.io/badge/Hugging%20Face-dataset-yellow)](https://huggingface.co/datasets/shahoismael/load-aware-edge-placement)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](requirements.txt)
[![Java 17+](https://img.shields.io/badge/Java-17%2B-orange.svg)](https://github.com/hennas/EISim)

Code and data for the paper *Load Awareness, Not Severity, Protects Urgent Tasks: Placement
in the Edge–Cloud Continuum Under Correlated Demand* by Shaho Ismael Hassen.

The study asks whether pinning each severity class to one tier protects urgent inference tasks
when edge and cloud capacity is short. Six placement rules are compared in the EISim simulator,
driven by a severity index computed from public air-quality records. The table gives the means of 12
workload windows, with 4,000 devices, the slower edge clock and the cloud at 1% of its capacity.

| Rule | High tasks completed (%) | Severity-weighted completion (%) |
|---|---|---|
| Severity-priority | 96.7 | 91.84 |
| Load-aware | 96.4 | 92.13 |
| Static edge | 90.5 | 87.34 |
| Severity-pinned, bounded recourse | 76.9 | 82.38 |
| Severity-pinned | 23.5 | 55.46 |
| Offline plan | 23.5 | 55.30 |
| Severity-pinned, unbounded escalation | 1.5 | 54.17 |

## Layout

| Path | Content |
|---|---|
| `simulator/` | Java classes for EISim (rules, task generator, counters), settings, pricing agents |
| `src/severity/` | Severity index for the Italian and Beijing records, and its reported properties |
| `src/demand/` | Correlated device streams, the 12 windows, the correlation experiment |
| `src/profiling/` | Accuracy and cost of the three classifiers |
| `src/simulation/` | Installer for EISim, runner for the 528 configurations, collector |
| `src/analysis/` | Tables, statistical tests and figures |
| `data/` | Workloads and outcome counts, described in [data/README.md](data/README.md) |
| `results/`, `figures/` | Tables and figures as built by the scripts |

## Reproduce the tables and figures

No simulator is needed. This takes about a minute.

```bash
pip install -r requirements.txt
python src/analysis/build_results.py
python src/analysis/build_figures.py
```

`results/tables/table_5_*` to `table_8_*` are Tables 5 to 8 of the paper. The other files in that
folder hold values quoted in the text.

## Rebuild the inputs

Download [Air Quality](https://doi.org/10.24432/C59K5F) and
[Beijing Multi-Site Air Quality](https://doi.org/10.24432/C5RK5G) from the UCI Machine Learning
Repository. They are not redistributed here.

```bash
python src/severity/index_facts.py AirQualityUCI.csv        # Section 4.1
python src/severity/beijing_severity.py PRSA_FOLDER OUT     # the index in data/index
python src/profiling/profile_models.py PRSA_FOLDER          # Table 2
python src/profiling/horizon_sweep.py PRSA_FOLDER           # Table 4
python src/demand/make_windows.py                           # data/windows
python src/demand/make_traces.py                            # data/traces
```

## Run the simulations

Needs Java 17 or later, Maven and [EISim](https://github.com/hennas/EISim).

```bash
git clone https://github.com/hennas/EISim
python src/simulation/install.py EISim
python src/simulation/run_experiments.py --eisim EISim --only B4_severity_r025_s0_esc
python src/simulation/run_experiments.py --eisim EISim --workers 6
python src/simulation/collect.py
```

The third line runs a single configuration as a test. The fourth runs all 528, needs about 5 GB of
memory per worker and takes many hours. It can be stopped and started again.
`collect.py` replaces `data/outcome_counts.csv`.

Names of the rules in code and data:

| Paper | Code | Java class |
|---|---|---|
| Severity-pinned | `severity` | `SeverityAwareOrchestrator` |
| Bounded recourse | `bounded` | `BoundedFallbackOrchestrator` |
| Severity-priority | `priority` | `SeverityPriorityOrchestrator` |
| Load-aware | `blind` | `BlindShortestQueueOrchestrator` |
| Offline plan | `offline` | `OfflineOrchestratorV2` |
| Static edge | `static` | `StaticSingleTierOrchestrator` |

## Limits

- All results come from simulation.
- Energy is not reported. The runs reduce the cloud to 2 cores but keep its full power rating, so
  the energy output of the simulator is not valid for this setting.

## Citation

Hassen, S. I. (2026) load-aware-edge-placement: code and data for placement of urgent tasks in the
edge-cloud continuum (v1.0.0). Zenodo. https://doi.org/10.5281/zenodo.25698558

The same entry is in [CITATION.cff](CITATION.cff).

## Author

Shaho Ismael Hassen, Department of Chemical and Petrochemical Engineering, College of Engineering,
Salahaddin University-Erbil, Erbil, Iraq.
shaho.hassen@su.edu.krd, ORCID [0000-0002-6403-7748](https://orcid.org/0000-0002-6403-7748)

## License

Code: [GPL-3.0](LICENSE), because the Java classes extend EISim, which is GPL-3.0.
Data, tables and figures: [CC BY 4.0](LICENSE-DATA.md). Upstream work is listed in [NOTICE](NOTICE).
