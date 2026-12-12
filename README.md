# When does page migration pay off?

This trace-driven study measures when moving a page from CXL-attached memory to local DRAM repays the transfer and displacement costs. The repository includes the Python reference simulator, C++ replay engine, experiment configurations, per-seed CSV data and SVG figures. The final project report is intended to be distributed as `ACSfinalProjectReportF26.pdf` at the repository root. To browse every plot offline, open [the plot gallery](gallery.html) after extracting the project. Explore the [workload comparison](results/expanded/figures/workloads.svg) and the [paired-sweep heatmaps](results/interactions/figures).

## Reproduce everything on Windows or Linux

Download and extract the repository into a writable directory. Install a 64-bit Python 3.11–3.14 with pip and venv, plus a 64-bit GNU C++ compiler. The launchers reuse NumPy 2.4.4 if present. Otherwise they download the pinned wheel into a private environment for that OS and Python version. First setup requires internet access in that case. No administrator privileges are needed to run the study.

### Windows

Install Python with its launcher or add python.exe to PATH. Install MinGW-w64 g++ using MSYS2 UCRT64 (`pacman -S --needed mingw-w64-ucrt-x86_64-gcc` in the UCRT64 terminal). The launcher recognizes the default C:\msys64\ucrt64\bin location or g++ on PATH.

Double-click **run_all.cmd** in File Explorer. The window stays open at the end. For an unattended PowerShell run use `$env:NO_PAUSE='1'; .\run_all.cmd`.

### Linux and Ubuntu WSL

On Ubuntu 24.04, install prerequisites once if missing.

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip g++
```

In the extracted project directory run **`bash run_all.sh`**. No chmod step is needed. WSL can run the Windows checkout directly under /mnt/c, though setup is usually faster in the Linux home directory. A separate Linux Python and compiler are required. To choose a Python version, use `PYTHON=python3.12 bash run_all.sh`.

### What to expect

Both launchers compile replay.cpp as replay.dll on Windows or replay.so on Linux. They run the unit tests, analytical validation, original pilot and full campaigns, oracle diagnostics, parameter tuning, expanded evaluation, and all six interaction sweeps. They rebuild the CSVs and SVGs and run the result audits. Allow several minutes. Every launch creates a fresh directory under **reproductions/** containing the input snapshot, configs, run.log and results. Existing results and the original configuration files are left unchanged. After the final PASS line, open **gallery.html** in that run directory to browse its SVGs. If a step fails, inspect run.log and rerun after correcting the problem.

For a quick compiler and simulator check use `run_all.cmd --smoke` or `bash run_all.sh --smoke`. This runs the tests and a 10,000-request trial only. To build manually on Linux, substitute `g++ -std=c++17 -O3 -shared -fPIC -o replay.so replay.cpp` for the Windows compile command below and use your Linux Python interpreter. The manual scripts operate in place.

### Compare two runs

Pass the two timestamped run directories to `python compare_runs.py FIRST_RUN_DIRECTORY SECOND_RUN_DIRECTORY`. It checks that the CSV file lists match, compares bytes first, and checks any remaining differences field by field with a relative tolerance of 1e-12 and absolute tolerance of 1e-14 for floating-point values. A complete run produces 59 CSV files and 388 SVGs. To verify a fresh full run against the supplied data, run `python compare_runs.py . RUN_DIRECTORY` from the extracted project root, substituting the actual run path. Use `python3` on Linux. The log records Python, NumPy and compiler versions.

## Regenerate figures from the supplied CSVs

Work in the extracted project directory or in a completed reproduction directory. These commands rebuild the derived files in that directory. Use the Python interpreter with the pinned NumPy installed. In PowerShell the interpreter command below is `python`. On Linux use `python3` in its place or activate the environment created by the launcher. The interaction plotting script imports the native replay library during startup. A completed reproduction directory already contains that library. For a fresh extraction, build it once using the appropriate command below.

| Platform | Build command from the project directory |
|---|---|
| Windows (MinGW-w64 g++ on PATH) | `g++ -std=c++17 -O3 -shared -static -o replay.dll replay.cpp` |
| Linux or WSL | `g++ -std=c++17 -O3 -shared -fPIC -o replay.so replay.cpp` |

Run the following in order. The first command finds the E1, pilot and original full-study raw CSVs and rebuilds their numbered SVGs and summaries. The remaining commands regenerate the full-study figures, expanded-study figures and interaction heatmaps.

```text
python -c "from pathlib import Path; from study import summarize; roots = ['results/E1', 'results/pilot', 'results/full']; [summarize(p.parent) for d in roots for p in Path(d).rglob('raw.csv')]"
python plot_full.py
python plot_expanded.py
python plot_interactions.py
python build_gallery.py
python verify_interactions.py
```

The gallery uses relative links to the SVGs under `results/`. Keep those files together when moving a run. Running `python build_gallery.py` alone refreshes the viewer after adding plots. The figures use the stored trace outcomes. To recompute those outcomes from seeds, use the full launcher. For the published two-platform check, all 59 CSVs agreed within tolerance, 56 were byte-identical, and the largest observed numerical difference was 2.22 × 10⁻¹⁶. All 388 SVGs matched after normalizing line endings. The comparison utility checks CSVs. The launcher's final PASS also verifies the CSV and SVG counts and parses each generated SVG.

## Six interaction experiments


[31 heatmaps](results/interactions/figures) · [1,218 paired cell summaries](results/interactions/summary.csv)

The six raw CSVs in `results/interactions/` use seed, work and suite to identify the shared static row. For a dynamic row, setting records the two swept variables. Summary fields x and y name the variables, speedup is the geometric mean of five paired ratios, sd is sample standard deviation of those ratios, low and high are extrema, and the remaining metrics are arithmetic means. Seeds 201–205 overlap the expanded evaluation. Grid winners are exploratory.

To rerun from the project root, compile the native library and run python interactions.py followed by python plot_interactions.py. The second command rebuilds figures from the included data. Use python verify_interactions.py to check the 1,065 overlapping dynamic rows against the expanded campaign. Reruns replace files in results/interactions. No default parameters were changed.

## Expanded study | Seven workloads and tuned defaults

[Expanded-study figures](results/expanded/figures) · [Balanced comparison](results/expanded/comparison.csv) · [Specialists](results/expanded/winners.csv) · [Per-case statistics](results/expanded/summary.csv)

The default study.py CLI now merges configs/policies.json into the hardware and workload settings from configs/default.json. Explicitly swept fields take priority. Use --profile original to reproduce the old profile, including the archived pilot, or --config with your own complete settings. An explicit --config uses its own policy values unless --profile tuned is also requested. The low-level Config, campaign.py and diagnose.py retain the original baseline for reproducibility. The archived full study below used arithmetic means. The expanded study uses geometric means throughout.

Run python expanded.py with the compiled native library, then python plot_expanded.py. This replaces the expanded data and tuned profile. The plotting script alone reads CSVs without needing the library. The full study archives stay unchanged.

Tuning uses 130 configurations per trace plus static, with seeds 101–105. Each policy selects its largest geometric mean across seven equally weighted workloads and five seeds. Ties use grid order. Workload specialists use the same training data restricted to one workload. Seeds 201–205 evaluate both against matched static and original policies. Scans vary placement only. Some specialist ties are configurations which effectively never move pages. Oracle horizons are offline references. Use original settings for comparisons that require equal cost-policy and oracle horizons.

The original cutoffs, burst rule and adaptive curve are fixed except for fields shown in the tuning grids. The search does not imply global optimality. Paired and specialist files reuse evaluation traces. These are not independent replications. The raw tuning and hardware CSVs contain full effective configurations, hashes and metrics. E4–E7 and link cover all seven workloads. E8 changes periods for 90/10 and 80/20 hot sets. Locality compares stable against 50K phases. The analytical E1 test remains a controlled trace.

## Full results | Milestone C

[Figures](results/full/figures) · [Workload comparison](results/full/E2/summary.csv) · [Oracle diagnostics](results/full/diagnostic.csv) · [50K blocks](results/full/blocks.csv)

All 5,655 million-request runs are in results/full, grouped by suite. E1 and the original pilot remain in results/E1 and results/pilot. In each suite raw.csv contains per-seed observations, phases.csv breaks them down by workload phase, and summary.csv reports paired speedups and sample SD. Numbered SVGs follow case order.

Run `python plot_full.py` from the project root to audit the saved results and rebuild the full-study figures without compiling. To regenerate all full results on Windows x64 with NumPy and MinGW-w64 g++ (tested with GCC 14.2), use the following in a fresh copy. These commands replace the full results. Keep E1 and pilot for validation.

```powershell
python -m unittest -v
g++ -O3 -shared -static -o replay.dll replay.cpp
python campaign.py
python diagnose.py
python plot_full.py
python audit.py
```

The accelerated loop supports the fixed campaign grids with full initial placement. Use study.py for custom experiments. The campaign compares 50 short runs against the Python engine before execution. Four stable seed-1 million-request policies were also checked against Python. The horizon diagnostics reuse the original traces, varying only oracle mode and lookahead. Adaptive has no lookahead. Its horizon column is an unused config default. Each 50K block retains the ongoing residency and history from the preceding block.

A trace-driven Python simulator for local DRAM and CXL-attached DRAM. See the [default configuration](configs/default.json), [engine](simulator.py) and [experiment runner](study.py).

## Quick start

Tested on Windows with Python 3.14.3 and NumPy 2.4.4. Run from the repository root. SVG plots use the standard library.

```powershell
python -m pip install -r requirements.txt
python -m unittest -v
python study.py E1 --out results/check-break-even
python study.py pilot --profile original --out results/check-pilot
python study.py single --requests 30 --events --policies immediate threshold --out results/check-events
```

Each campaign needs a fresh output path. Use `python study.py replot --out results/pilot` to regenerate summaries and plots from existing raw data. Use events only on tiny traces. Edit a copy of the JSON and pass `--config path.json` for custom settings. Extra keys must match Config in simulator.py. With single, set the workload explicitly in JSON. For multiple seeds use `--seeds 1 2 3 4 5`. Static is always included.

## Preliminary evidence

[E1 raw data](results/E1/raw.csv) cover 0–24 future accesses after one remote trigger, with an empty slot or a full tier holding an unused victim. Immediate placement ties static at 8 or 16 future hits respectively. The first positive savings are 157 ns at 9 or 17 hits. These are model checks.

[Pilot summary](results/pilot/summary.csv) · [raw runs](results/pilot/raw.csv) · [phase records](results/pilot/phases.csv)

| Mean paired speedup | [Stable](results/pilot/00.svg) | [Changing](results/pilot/01.svg) | [Uniform](results/pilot/02.svg) |
|---|---:|---:|---:|
| Immediate | 0.571 | 0.364 | 0.110 |
| Threshold 8 | 1.057 | 0.704 | 0.997 |
| Cost | 0.952 | 0.999 | 1.000 |
| Oracle-Min | 1.099 | 1.000 | 1.000 |
| Adaptive | 1.140 | 0.677 | 0.984 |

Pilot runs use 200,000 requests per seed (91 and 92), one fifth of the planned trace length. Stable and changing direct 90% of requests to 10% of base pages. Changing replaces the hot set every 50,000 requests. On stable seed 91, immediate migration raised local hits from 25.1% to 89.0%, yet transfers consumed 67.8% of modeled time. The threshold policy also lost its benefit as phases shortened. Adaptive can beat the finite-horizon greedy oracle because the latter rejects opportunities beyond its horizon. Test this explanation with the horizon sweep. Two seeds cannot establish a general policy ranking.

## Campaigns

Run `python study.py E2` or substitute another suite below. Default evaluation uses one million references per trace and seeds 1–5. E3 uses separate tuning seeds 101–105. Pilot and E1 override defaults. Select a subset with `--policies cost threshold`. The runner checkpoints CSV files after each case. No automatic resume. Use fresh directories after interruption.

| Suite | Variation |
|---|---|
| E1 | Deterministic one-page repayment checks |
| E2 | Stable, changing, uniform, Zipf, bursty, page stride and line stride |
| E3 | Threshold × history length, threshold and burst |
| E4 | Local capacity fraction |
| E5 | Remote access latency |
| E6 | Fixed overhead and bandwidth separately |
| E7 | Migration size over the same base IDs |
| E8 | Phase duration |
| locality | Hot fraction × hot probability |
| horizon | Cost and oracle prediction horizons |
| link | Remote latency × copy bandwidth |

Each raw row includes settings, seed, base-trace and initial-placement hashes, result metrics and speedup. E1 overrides initial placement as indicated by case name. Phase rows join on case, seed and policy inside a suite. Phase indices start at zero. Time is ns, throughput is requests per modeled second, fractions are 0–1, overhead is percent. Percentiles use nearest rank. Blank repayment fractions indicate no promotions. Summary SD is sample standard deviation across seeds. Per-seed percentile averages are not pooled percentiles.

The model excludes CPU cost, overlap and demand bandwidth contention. Transfer bytes count each page direction once. Trace-end observations limit repayment estimates. TPP is an approximation, and ideal assumes unlimited local space. No physical hardware performance claims follow from these runs.
