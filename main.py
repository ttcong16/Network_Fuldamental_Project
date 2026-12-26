#!/usr/bin/env python3
"""Build the C++ simulator, run both experiments and compare them with theory.

M/M/c uses Erlang C. D/M/c observes arrivals. M/D/c observes fixed service intervals.
"""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
import time

import config
from lab import build
from lab import experiment as experiments
from lab.experiment import make_seed, save_rows, simulate_once, summarize_replications
from lab.report import POINT_TOTALS, check_saved_grid, run_validation, write_model_tables
from lab.theory import (
    analytical_point, arrival_epoch_metrics, decay_rate, dmc_metrics, erlang_c,
    mdc_metrics, metrics_from_wait, mmc_metrics, stationary_distribution,
)


def run_analytical_experiments(output_dir=config.OUTPUT_DIR, *, save=True):
    """Calculate the theoretical reference for all three queue models.

    Args:
        output_dir: result directory; one CSV per model under analytical/.
        save: False returns the rows without writing them (used before a new
            simulation, which writes theory and measurements together).

    Returns:
        A list with one theory row per configuration.
    """
    points = experiments.scenarios()
    rows = [analytical_point(p) for p in points]
    if save:
        root = experiments.ensure_dirs(output_dir)
        if (root / "raw/run_info.json").exists():
            check_saved_grid(root, points)  # new theory must describe the same grid as the saved runs
        write_model_tables(root, rows)
    return rows


def run_simulation_experiments(output_dir=config.OUTPUT_DIR, settings=None, *, theory=None):
    """Run independent replications for every point and save their summaries.

    Each run gets its own ns-3 run number from make_seed(point_id, replication, seed),
    so adding or removing points never changes the results of the others.

    Args:
        output_dir: result directory.
        settings: warmup, measured arrivals, replications and base seed;
            defaults to the full-run values in config.py.
        theory: theory rows from run_analytical_experiments(save=False), if already computed.

    Returns:
        One summary row (mean, std, SE and 95% CI of every metric) per configuration.
    """
    settings = settings or experiments.SimulationSettings()
    root = experiments.ensure_dirs(output_dir)
    points = experiments.scenarios()
    binary = build.ns3_binary()
    runs, summaries = [], []
    run_count = sum(settings.replication_count(point.model) for point in points)
    print(f"{len(points)} points, {run_count:,} runs x "
          f"{settings.measurement_arrivals:,} measured arrivals = "
          f"{run_count * settings.measurement_arrivals:,}", flush=True)
    for index, point in enumerate(points, 1):
        group = []  # the replications of this configuration
        for rep in range(settings.replication_count(point.model)):
            run_number = make_seed(point.point_id, rep, settings.seed)
            result = simulate_once(point, run_number, settings, binary=binary)
            group.append({**point.metadata(), "replication": rep, "seed": run_number, **result})
        runs.extend(group)
        summaries.append(summarize_replications(point, group))
        print(f"  {index}/{len(points)} {point.point_id}", flush=True)
    if theory is None:
        theory = run_analytical_experiments(save=False)
    # Raw runs, per-model tables (theory + simulation) and the run manifest.
    save_rows(root / "raw/replications.csv", runs)
    write_model_tables(root, theory, summaries)
    write_run_info(root, settings, points, summaries)
    return summaries


def write_run_info(output, settings, points, summaries):
    """Record the executable source, settings and measurement definitions.

    raw/run_info.json lets a later validation check that the saved CSV files
    belong to this exact simulator source, grid and sample size.
    """
    run_settings = asdict(settings)
    if isinstance(run_settings["replications"], dict):
        by_model = run_settings.pop("replications")
        run_settings["replications_by_model"] = {model: [count] for model, count in by_model.items()}
    manifest = {
        "engine": "ns-3", "ns3_version": build.NS3_VERSION,
        "ns3_source_url": build.SOURCE_URL, "ns3_archive_sha256": build.ARCHIVE_SHA256,
        "simulation_source_sha256": sha256(build.SOURCE_FILE.read_bytes()).hexdigest(),
        "topology": (f"poisson/constant UDP source -> {config.LINK_DATA_RATE}/{config.LINK_DELAY} point-to-point "
                     "-> shared FIFO + c workers"),
        "measurement_location": "server application; excludes link/IP/UDP delay",
        "request_bytes": config.REQUEST_BYTES,
        "throughput_mbps": "completed requests in measurement window * payload bytes * 8 / seconds / 1e6",
        "theory": {"poisson": "Erlang C (Lecture 3, slides 44-50)",
                   "constant": "GI/M/c arrival-epoch Markov chain (Kulkarni 2nd ed., Sec. 7.6.2), tail < 1e-15",
                   "mdc": "Fixed service interval Markov chain (van Leeuwaarden, Eq. 2.1), tail < 1e-15"},
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "packages": {p: version(p) for p in ("numpy", "scipy", "matplotlib")},
        "settings": run_settings, "scenarios": [p.metadata() for p in points],
        "point_totals": {row["point_id"]: {key: row[key] for key in POINT_TOTALS}
                         for row in summaries},
        "measurement_definition": "exact arrival cohort after warmup; time averages end at last measured arrival; then drain",
    }
    (output / "raw/run_info.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


# Retain the original entry points for imports from earlier versions.
run_analytical_sweep = run_analytical_experiments
run_simulation_sweep = run_simulation_experiments

def run_stages(stages, output, settings):
    """Run the requested stages in the same order as the complete experiment.

    Args:
        stages: names among analytical, sim, validate, plot and animation.
        output: result directory.
        settings: lab.experiment.SimulationSettings for the sim stage.
    """
    theory = None
    for stage in stages:
        started = time.perf_counter()
        print(f"\n[{stage}]", flush=True)
        if stage == "analytical":
            # When sim follows, it saves theory and measurements together.
            theory = run_analytical_experiments(output, save="sim" not in stages)
        elif stage == "sim":
            run_simulation_experiments(output, settings, theory=theory)
        elif stage == "validate":
            run_validation(output)
        elif stage == "plot":
            from visualize import make_all_figures
            make_all_figures(output)
        elif stage == "animation":
            from visualize import generate_animation
            for model in config.QUEUE_MODELS:
                generate_animation(output, model, seed=settings.seed)
        print(f"Completed in {time.perf_counter() - started:.2f} s", flush=True)
    print(f"\nResults: {output}", flush=True)


def main():
    """Read CLI options and run a build, one stage or the full experiment."""
    # Sample sizes come from config.py; command-line flags can still override them.
    if config.QUICK_RUN:
        warmup = config.QUICK_WARMUP
        arrivals = config.QUICK_ARRIVALS
        replications = config.QUICK_REPLICATIONS
    else:
        warmup = config.DEFAULT_WARMUP
        arrivals = config.DEFAULT_ARRIVALS
        replications = config.DEFAULT_REPLICATIONS

    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build", action="store_true", help="build mmc-queue.cc with ns-3 and exit")
    mode.add_argument("--build-netanim", action="store_true", help="install the optional NetAnim viewer")
    mode.add_argument("--only", choices=("analytical", "sim", "validate", "plot"))
    mode.add_argument("--skip-sim", action="store_true", help="reuse saved simulation CSVs")
    parser.add_argument("--n", type=int, default=arrivals, help="measured arrivals/run")
    parser.add_argument("--warmup", type=int, default=warmup, help="warmup arrivals/run")
    parser.add_argument("--reps", type=int, help="override the replication count for all models")
    parser.add_argument("--seed", type=int, default=config.DEFAULT_SEED, help="ns-3 base seed")
    parser.add_argument("--output", type=Path, default=config.OUTPUT_DIR, help="directory for result files")
    args = parser.parse_args()

    try:
        if args.build:
            build.build_ns3()
            return
        if args.build_netanim:
            build.build_netanim()
            return
        counts = replications if args.reps is None else args.reps
        settings = experiments.SimulationSettings(args.warmup, args.n, counts, args.seed)
        # Pick the stages to run: one stage, everything but ns-3, or the full pipeline.
        if args.only:
            stages = (args.only,)
        elif args.skip_sim:
            stages = ("analytical", "validate", "plot")
        else:
            stages = ("analytical", "sim", "validate", "plot", "animation")
        run_stages(stages, experiments.ensure_dirs(args.output), settings)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        # Print a one-line message (e.g. a bad config.py value) instead of a traceback.
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
