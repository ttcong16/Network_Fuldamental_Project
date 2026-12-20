#!/usr/bin/env python3
"""Build the C++ simulator, run both experiments and compare them with theory.

M/M/c uses Erlang C. D/M/c uses the arrival-epoch Markov chain of GI/M/c queues.
"""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import json
import math
from pathlib import Path
import platform
import subprocess
import time

import numpy as np

import config
from lab import build
from lab import experiment as sweep
from lab.experiment import make_seed, save_rows, simulate_once, summarize_replications
from lab.report import POINT_TOTALS, check_saved_grid, run_validation, write_model_tables

MAX_CHAIN_STATES = 4000  # enough for rho up to about 0.995 with c = 1
TAIL_TOLERANCE = 1e-15   # probability mass allowed beyond the truncated chain


def erlang_c(arrival_rate, service_rate, servers):
    """Return the M/M/c probability of waiting, C(c, a) (Lecture 3, slide 48).

    Args:
        arrival_rate: lambda in requests per second.
        service_rate: mu of one worker in requests per second.
        servers: number of workers c.

    Returns:
        The probability that an arriving request finds all c workers busy.
    """
    sweep.validate_rates(arrival_rate, service_rate, servers, allow_zero=True)
    a = arrival_rate / service_rate  # offered load in Erlang
    rho = a / servers                # load per worker
    # States 0..c-1 form the head of the normalizing sum.
    # Add the geometric tail for states where all workers are busy.
    head = sum(a ** n / math.factorial(n) for n in range(servers))
    tail = a ** servers / (math.factorial(servers) * (1 - rho))
    return tail / (head + tail)


def metrics_from_wait(arrival_rate, service_rate, servers, wait_prob, wait):
    """Complete the eight reported metrics from P(wait) and the mean wait Tq.

    Little's law gives Nq = lambda Tq and N = lambda T for both arrival models,
    so both theories only need to provide P(wait) and Tq.

    Args:
        arrival_rate, service_rate: lambda and mu in requests per second.
        servers: number of workers c.
        wait_prob: probability that an arrival has to queue.
        wait: mean waiting time Tq in seconds.

    Returns:
        A dict keyed by the metric names in config.METRICS.
    """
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


def mmc_metrics(arrival_rate, service_rate, servers):
    """Calculate the M/M/c reference metrics with rates per second (slides 48-50).

    Tq = C(c, a) / (c mu - lambda); the other metrics follow from Little's law.
    """
    wait_prob = erlang_c(arrival_rate, service_rate, servers)
    wait = wait_prob / (servers * service_rate - arrival_rate)
    return metrics_from_wait(arrival_rate, service_rate, servers, wait_prob, wait)


def decay_rate(arrival_rate, service_rate, servers, arrival_model="constant"):
    """Return sigma in (0, 1) with sigma = A*(c mu (1 - sigma)) (Kulkarni, Theorem 7.15).

    A* is the Laplace transform of the interarrival time: exp(-s/lambda) for evenly
    spaced arrivals and lambda/(lambda + s) for Poisson arrivals, where sigma = rho.
    """
    from scipy.optimize import brentq

    sweep.validate_rates(arrival_rate, service_rate, servers)
    rho = arrival_rate / (servers * service_rate)
    if arrival_model == "poisson":
        return rho  # A*(s) = lambda/(lambda + s) gives sigma = rho exactly
    if arrival_model != "constant":
        raise ValueError("arrival_model must be poisson or constant")
    # Solve for t = 1 - sigma. g(t) > 0 near t = 0 when rho < 1 and g(1) < 0.
    gap = lambda t: -t - math.expm1(-t / rho)
    return 1 - brentq(gap, 1e-12, 1.0, xtol=1e-15, rtol=1e-15)


def arrival_epoch_metrics(arrival_rate, service_rate, servers, arrival_model="constant"):
    """Return exact GI/M/c metrics from the Markov chain seen by arrivals.

    Kulkarni (Sec. 7.6.2) analyzes G/M/1 through the number of requests X*_n that
    arrival n finds. With c workers the same chain applies: between two arrivals the
    system is a pure-death process with rate min(n, c) mu. Its stationary law pi gives
    P(wait) = sum_{j>=c} pi_j and Wq = sum_{j>=c} pi_j (j - c + 1) / (c mu).
    Report equations (2.16)-(2.20). The "poisson" option exists for the test that
    checks this chain against Erlang C.
    """
    from scipy.linalg import expm

    # Step 1: sigma fixes the geometric tail, which tells how many states to keep.
    sigma = decay_rate(arrival_rate, service_rate, servers, arrival_model)
    # Above c - 1 the law is geometric with ratio sigma: keep K - c > m, where sigma^m < TAIL_TOLERANCE.
    largest = servers + 1 + (math.ceil(math.log(TAIL_TOLERANCE) / math.log(sigma)) if sigma > 0 else 1)
    if largest > MAX_CHAIN_STATES:
        raise ValueError(f"rho = {arrival_rate / (servers * service_rate):.4f} is too close to 1 "
                         "for the truncated arrival-epoch chain")
    states = np.arange(largest + 1)  # number of requests seen by an arrival: 0..K

    # Step 2: one-step transition matrix of the chain.
    # Generator Q of the pure-death process: n -> n - 1 at rate min(n, c) mu.
    death_rate = np.minimum(states, servers) * service_rate
    generator = np.diag(-death_rate) + np.diag(death_rate[1:], k=-1)
    if arrival_model == "constant":
        between = expm(generator / arrival_rate)  # one fixed gap of 1/lambda
    else:  # E[exp(Q X)] for an exponential gap X with rate lambda
        identity = np.eye(len(states))
        between = arrival_rate * np.linalg.solve(arrival_rate * identity - generator, identity)

    # Seeing j: the arrival joins (j -> j + 1, capped at K), then departures act until the next arrival.
    after_join = np.minimum(states + 1, largest)
    transition = between[after_join]                 # P[j, k], equation (2.16)
    balance = (transition - np.eye(len(states))).T   # pi P = pi, equation (2.17)
    balance[-1] = 1                                  # replace one equation by sum(pi) = 1
    # Step 3: stationary distribution pi.
    rhs = np.zeros(len(states))
    rhs[-1] = 1
    pi = np.linalg.solve(balance, rhs)
    if pi[-1] > 1e-12:  # mass in the last state means the cut-off was too small
        raise ValueError("arrival-epoch chain truncated too early")

    # Step 4: an arrival that sees j >= c waits for j - c + 1 departures at rate c mu.

    busy = states >= servers
    wait_prob = float(pi[busy].sum())
    wait = float((pi[busy] * (states[busy] - servers + 1)).sum()) / (servers * service_rate)
    return {**metrics_from_wait(arrival_rate, service_rate, servers, wait_prob, wait), "sigma": sigma}


def dmc_metrics(arrival_rate, service_rate, servers):
    """Calculate the exact D/M/c reference metrics with rates per second.

    Evenly spaced arrivals (gap 1/lambda) are the "constant" case of the GI/M/c chain.
    """
    return arrival_epoch_metrics(arrival_rate, service_rate, servers, "constant")


def analytical_point(point):
    """Combine one configuration with Erlang C (M/M/c) or the D/M/c chain.

    Args:
        point: a lab.experiment.Scenario (rates already in requests per second).

    Returns:
        One flat row: the point's metadata followed by its theoretical metrics.
    """
    if point.arrival_model == "poisson":
        theory = mmc_metrics(point.arrival_rate, point.service_rate, point.servers)
    else:
        theory = dmc_metrics(point.arrival_rate, point.service_rate, point.servers)
    return {**point.metadata(), **theory}


def run_analytical_sweep(output_dir=config.OUTPUT_DIR, *, save=True):
    """Calculate the theoretical reference of every point of both sources.

    Args:
        output_dir: result directory; analytical/MMc.csv and DMc.csv go there.
        save: False returns the rows without writing them (used before a new
            simulation, which writes theory and measurements together).

    Returns:
        A list with one theory row per configuration.
    """
    points = sweep.scenarios()
    rows = [analytical_point(p) for p in points]
    if save:
        root = sweep.ensure_dirs(output_dir)
        if (root / "raw/run_info.json").exists():
            check_saved_grid(root, points)  # new theory must describe the same grid as the saved runs
        write_model_tables(root, rows)
    return rows


def run_simulation_sweep(output_dir=config.OUTPUT_DIR, settings=None, *, theory=None):
    """Run independent replications for every point and save their summaries.

    Each run gets its own ns-3 run number from make_seed(point_id, replication, seed),
    so adding or removing points never changes the results of the others.

    Args:
        output_dir: result directory.
        settings: warmup, measured arrivals, replications and base seed;
            defaults to the full-run values in config.py.
        theory: theory rows from run_analytical_sweep(save=False), if already computed.

    Returns:
        One summary row (mean, std, SE and 95% CI of every metric) per configuration.
    """
    settings = settings or sweep.SimulationSettings()
    root = sweep.ensure_dirs(output_dir)
    points = sweep.scenarios()
    binary = build.ns3_binary()
    runs, summaries = [], []
    print(f"{len(points)} points x {settings.replications} runs x "
          f"{settings.measurement_arrivals:,} measured arrivals = "
          f"{len(points) * settings.replications * settings.measurement_arrivals:,}", flush=True)
    for index, point in enumerate(points, 1):
        group = []  # the replications of this configuration
        for rep in range(settings.replications):
            run_number = make_seed(point.point_id, rep, settings.seed)
            result = simulate_once(point, run_number, settings, binary=binary)
            group.append({**point.metadata(), "replication": rep, "seed": run_number, **result})
        runs.extend(group)
        summaries.append(summarize_replications(point, group))
        print(f"  {index}/{len(points)} {point.point_id}", flush=True)
    if theory is None:
        theory = run_analytical_sweep(save=False)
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
    manifest = {
        "engine": "ns-3", "ns3_version": build.NS3_VERSION,
        "ns3_source_url": build.SOURCE_URL, "ns3_archive_sha256": build.ARCHIVE_SHA256,
        "simulation_source_sha256": sha256(build.SOURCE_FILE.read_bytes()).hexdigest(),
        "topology": (f"poisson/constant UDP source -> {config.LINK_DATA_RATE}/{config.LINK_DELAY} point-to-point "
                     "-> shared FIFO + c workers"),
        "measurement_location": "server application; excludes link/IP/UDP delay",
        "theory": {"poisson": "Erlang C (Lecture 3, slides 44-50)",
                   "constant": "GI/M/c arrival-epoch Markov chain (Kulkarni 2nd ed., Sec. 7.6.2), tail < 1e-15"},
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
        "packages": {p: version(p) for p in ("numpy", "scipy", "matplotlib")},
        "settings": asdict(settings), "scenarios": [p.metadata() for p in points],
        "point_totals": {row["point_id"]: {key: row[key] for key in POINT_TOTALS}
                         for row in summaries},
        "measurement_definition": "exact arrival cohort after warmup; time averages end at last measured arrival; then drain",
    }
    (output / "raw/run_info.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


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
            for model in config.ARRIVAL_MODELS:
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
    parser.add_argument("--reps", type=int, default=replications, help="independent runs/configuration")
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
        settings = sweep.SimulationSettings(args.warmup, args.n, args.reps, args.seed)
        # Pick the stages to run: one stage, everything but ns-3, or the full pipeline.
        if args.only:
            stages = (args.only,)
        elif args.skip_sim:
            stages = ("analytical", "validate", "plot")
        else:
            stages = ("analytical", "sim", "validate", "plot", "animation")
        run_stages(stages, sweep.ensure_dirs(args.output), settings)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        # Print a one-line message (e.g. a bad config.py value) instead of a traceback.
        parser.exit(1, f"Error: {error}\n")


if __name__ == "__main__":
    main()
