# When severity pinning fails

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25698557.svg)](https://doi.org/10.5281/zenodo.25698557)
[![Zenodo archive](https://img.shields.io/badge/Zenodo-archive-1682D4.svg)](https://doi.org/10.5281/zenodo.25698557)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL--3.0-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg)](LICENSE-DATA.md)
[![Hugging Face dataset](https://img.shields.io/badge/Hugging%20Face-dataset-yellow)](https://huggingface.co/datasets/shahoismael/load-aware-edge-placement)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](requirements.txt)
[![Java 17+](https://img.shields.io/badge/Java-17%2B-orange.svg)](https://github.com/hennas/EISim)

Code and data for the paper *When Severity Pinning Fails: Task Placement Under Correlated Demand in
the Edge–Cloud Continuum* by Shaho Ismael Hassen.

What protects the most severe tasks when the tier they are sent to is too small? Fourteen placement
rules are compared in the EISim simulator, driven by a severity index computed from public air-quality
records. The table gives the means of 12 workload windows with 4,000 devices and a two-core cloud.

| Rule | Reads load | High-severity tasks completed (%) |
|---|---|---|
| Pinned to the cloud | in its tier | 23.5 |
| Fastest idle node | no | 40.8 |
| Own device | no | 88.6 |
| Random edge datacentre | no | 90.8 |
| Load-aware, edge and cloud only | yes | 96.0 |
| Load-aware | yes | 99.8 |
| Load-aware, readings up to 10 s old | old | 82.9 |

All rules and conditions are in [results/tables](results/tables).

## Changes in version 1.1.1

Version 1.1.0 was published with the files of version 1.0.0 by mistake. Use version 1.1.1.

- The completion-time estimate now uses the unfinished work of a node. Version 1.0.0 multiplied the
  number of waiting tasks by the length of the arriving task, which was wrong for mixed task lengths.
- One class, `PlacementRules`, holds all fourteen rules. Eight of them are new controls.
- All 672 runs are new and replace the 528 configurations of version 1.0.0.
- Accuracy of the classifiers is reported by severity class, with five training seeds.

## Layout

| Path | Content |
|---|---|
| `simulator/` | Java classes for EISim, settings, pricing agents |
| `src/severity/` | Severity index for the Italian and Beijing records, and its reported properties |
| `src/demand/` | Correlated device streams, the 12 windows, the correlation experiment |
| `src/profiling/` | Accuracy of the classifiers by severity class |
| `src/simulation/` | Installer for EISim, runner for the 672 runs, collector |
| `src/analysis/` | Tables, statistical tests and figures |
| `data/` | Workloads and outcome counts, described in [data/README.md](data/README.md) |
| `results/`, `figures/` | Tables and figures as built by the scripts |

## Reproduce the tables and figures

No simulator is needed. This takes about a minute.

```bash
pip install -r requirements.txt
python src/analysis/build_tables.py
python src/analysis/build_figures.py
```

`table_5` to `table_8` in `results/tables` carry the numbers of the paper.

## Rebuild the inputs

Download [Air Quality](https://doi.org/10.24432/C59K5F) and
[Beijing Multi-Site Air Quality](https://doi.org/10.24432/C5RK5G) from the UCI Machine Learning
Repository. They are not redistributed here.

```bash
python src/severity/index_facts.py AirQualityUCI.csv        # Section 4.1
python src/severity/beijing_severity.py PRSA_FOLDER OUT     # the index in data/index
python src/profiling/models_by_class.py PRSA_FOLDER         # Table 5, needs a lot of memory
python src/demand/make_windows.py                           # data/windows
python src/demand/make_correlation.py                       # data/correlation
```

## Run the simulations

Needs Java 17 or later, Maven and [EISim](https://github.com/hennas/EISim).

```bash
git clone https://github.com/hennas/EISim
python src/simulation/install.py EISim
python src/simulation/run_experiments.py --eisim EISim --only P_load-aware_rep07
python src/simulation/run_experiments.py --eisim EISim --workers 8
python src/simulation/collect.py
```

The third line runs a single configuration as a test. The fourth runs all 672, which took about five
hours with 8 workers and 3 GB of memory each. It can be stopped and started again.

## Limits

- All results come from simulation. Task lengths and deadlines are chosen values, and one hour of
  sensing is compressed into one minute, so the runs are a stress test.
- Energy is not reported. The runs reduce the cloud to 2 cores but keep its full power rating.

## Citation

Hassen, S. I. (2026) load-aware-edge-placement: code and data for task placement under correlated
demand in the edge-cloud continuum (v1.1.1). Zenodo. https://doi.org/10.5281/zenodo.25698557

This DOI always leads to the latest version. The same entry is in [CITATION.cff](CITATION.cff).

## Author

Shaho Ismael Hassen, Department of Chemical and Petrochemical Engineering, College of Engineering,
Salahaddin University-Erbil, Erbil, Iraq.
shaho.hassen@su.edu.krd, ORCID [0000-0002-6403-7748](https://orcid.org/0000-0002-6403-7748)

## License

Code: [GPL-3.0](LICENSE), because the Java classes extend EISim, which is GPL-3.0.
Data, tables and figures: [CC BY 4.0](LICENSE-DATA.md). Upstream work is listed in [NOTICE](NOTICE).
