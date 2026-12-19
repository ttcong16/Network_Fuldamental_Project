#!/usr/bin/env python3
"""Build the C++ simulator, run both experiments and compare them with Erlang C."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
from math import factorial
from pathlib import Path
import platform
import subprocess
import time

import config
from lab import build
from lab import experiment as cfg
from lab.experiment import make_seed, save_rows, simulate_once, summarize_replications
from lab.report import POINT_TOTALS, read_summaries, read_sweep, run_validation, write_model_tables


def erlang_c(arrival_rate, service_rate, servers):
    """Return the M/M/c probability of waiting (Lecture 3, slide 48)."""
    cfg.validate_rates(arrival_rate, service_rate, servers, allow_zero=True)
    a = arrival_rate / service_rate
    rho = a / servers
    # Add the geometric tail for states where all workers are busy.
    head = sum(a ** n / factorial(n) for n in range(servers))
    tail = a ** servers / (factorial(servers) * (1 - rho))
    return tail / (head + tail)


def mmc_metrics(arrival_rate, service_rate, servers):
    """Calculate the M/M/c reference metrics with rates per second."""
    wait_prob = erlang_c(arrival_rate, service_rate, servers)
    wait = wait_prob / (servers * service_rate - arrival_rate)
    service = 1 / service_rate
    return {
        "wait_prob": wait_prob,
        "avg_queue": arrival_rate * wait,
        "avg_wait_s": wait,
        "avg_response_s": wait + service,
        "avg_system": arrival_rate * (wait + service),
        "utilization": arrival_rate / (servers * service_rate),
        "throughput_rps": arrival_rate,
        "avg_service_s": service,
    }


def analytical_point(point):
    """Combine one Poisson configuration with its theoretical results."""
    if point.arrival_model != "poisson":
        raise ValueError("Erlang C is used only for the M/M/c reference")
    return {**point.metadata(), **mmc_metrics(
        point.arrival_rate, point.service_rate, point.servers)}


def run_analytical_sweep(output_dir=cfg.OUTPUT_DIR, *, save=True):
    """Calculate the Erlang C reference for both Poisson sweeps."""
    points = cfg.scenarios()
    rows = [analytical_point(p) for p in points if p.arrival_model == "poisson"]
    if save:
        root = cfg.ensure_dirs(output_dir)
        # Update only the theoretical columns when the tables already contain measurements.
        manifest_path = root / "raw/run_info.json"
        summaries = None
        if manifest_path.exists():
            tables = {name: read_sweep(root, name, points=points) for name in cfg.EXPERIMENTS}
            if not (root / config.ANALYTICAL_TABLE).exists():
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                summaries = read_summaries(tables, manifest).values()
        write_model_tables(root, rows, summaries)
    return rows


def run_simulation_sweep(output_dir=cfg.OUTPUT_DIR, settings=None, *, theory=None):
    """Run independent replications for every point and save their summaries."""
    settings = settings or cfg.SimulationSettings()
    root = cfg.ensure_dirs(output_dir)
    points = cfg.scenarios()
    binary = build.ns3_binary()
    runs, summaries = [], []
    print(f"{len(points)} points x {settings.replications} runs x "
          f"{settings.measurement_arrivals:,} measured arrivals = "
          f"{len(points) * settings.replications * settings.measurement_arrivals:,}", flush=True)
    for index, point in enumerate(points, 1):
        group = []
        for rep in range(settings.replications):
            run_number = make_seed(point.point_id, rep, settings.seed)
            result = simulate_once(point, run_number, settings, binary=binary)
            group.append({**point.metadata(), "replication": rep, "seed": run_number, **result})
        runs.extend(group)
        summaries.append(summarize_replications(point, group))
        print(f"  {index}/{len(points)} {point.point_id}", flush=True)
    if theory is None:
        theory = run_analytical_sweep(save=False)
    save_rows(root / "raw/replications.csv", runs)
    write_model_tables(root, theory, summaries)
    write_run_info(root, settings, points, summaries)
    return summaries


def write_run_info(output, settings, points, summaries):
    """Record the executable source, settings and measurement definitions."""
    manifest = {
        "engine": "ns-3", "ns3_version": build.NS3_VERSION,
        "ns3_source_url": build.SOURCE_URL, "ns3_archive_sha256": build.ARCHIVE_SHA256,
        "simulation_source_sha256": sha256(build.SOURCE_FILE.read_bytes()).hexdigest(),
        "topology": (f"poisson/constant UDP source -> {cfg.LINK_DATA_RATE}/{cfg.LINK_DELAY} point-to-point "
                     "-> shared FIFO + c workers"),
        "measurement_location": "server application; excludes link/IP/UDP delay",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "packages": {p: version(p) for p in ("numpy", "scipy", "matplotlib")},
        "settings": asdict(settings), "scenarios": [p.metadata() for p in points],
        "point_totals": {row["point_id"]: {key: row[key] for key in POINT_TOTALS}
                         for row in summaries},
        "measurement_definition": "exact arrival cohort after warmup; time averages end at last measured arrival; then drain",
    }
    if cfg.EXTENDED_SWEEP:
        manifest["extended_sweep"] = True
    (output / "raw/run_info.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def run_stages(stages, output, settings):
    """Run the requested stages in the same order as the complete experiment."""
    theory = None
    for stage in stages:
        started = time.perf_counter()
        print(f"\n[{stage}]", flush=True)
        if stage == "analytical":
            theory = run_analytical_sweep(output, save="sim" not in stages)
        elif stage == "sim":
            run_simulation_sweep(output, settings, theory=theory)
        elif stage == "validate":
            run_validation(output)
        elif stage == "plot":
            from visualize import make_all_figures
            make_all_figures(output)
        elif stage == "animation":
            from visualize import generate_animation
            for model in cfg.ARRIVAL_MODELS:
                generate_animation(output, model, seed=settings.seed)
        print(f"Completed in {time.perf_counter() - started:.2f} s", flush=True)
    print(f"\nResults: {output}", flush=True)


def main():
    """Read CLI options and run a build, one stage or the full experiment."""
    if config.QUICK_RUN:
        warmup = config.QUICK_WARMUP
        arrivals = config.QUICK_ARRIVALS
        replications = config.QUICK_REPLICATIONS
    else:
        warmup = cfg.DEFAULT_WARMUP
        arrivals = cfg.DEFAULT_ARRIVALS
        replications = cfg.DEFAULT_REPLICATIONS

    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build", action="store_true", help="build mmc-queue.cc with ns-3 and exit")
    mode.add_argument("--build-netanim", action="store_true", help="install the optional NetAnim viewer")
    mode.add_argument("--only", choices=("analytical", "sim", "validate", "plot"))
    mode.add_argument("--skip-sim", action="store_true", help="reuse saved simulation CSVs")
    parser.add_argument("--n", type=int, default=arrivals, help="measured arrivals/run")
    parser.add_argument("--warmup", type=int, default=warmup, help="warmup arrivals/run")
    parser.add_argument("--reps", type=int, default=replications, help="independent runs/configuration")
    parser.add_argument("--seed", type=int, default=cfg.DEFAULT_SEED, help="ns-3 base seed")
    parser.add_argument("--output", type=Path, default=cfg.OUTPUT_DIR, help="directory for result files")
    args = parser.parse_args()

    try:
        if args.build:
            build.build_ns3()
            return
        if args.build_netanim:
            build.build_netanim()
            return
        settings = cfg.SimulationSettings(args.warmup, args.n, args.reps, args.seed)
        if args.only:
            stages = (args.only,)
        elif args.skip_sim:
            stages = ("analytical", "validate", "plot")
        else:
            stages = ("analytical", "sim", "validate", "plot", "animation")
        run_stages(stages, cfg.ensure_dirs(args.output), settings)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
