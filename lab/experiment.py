"""Shared parameters, a single ns-3 run and independent-replication statistics.

Rates in the experiment grid are per minute. ns-3 and Erlang C use seconds.
"""

import csv
from dataclasses import dataclass, field
from hashlib import blake2b
import io
import math
from pathlib import Path
import statistics
import subprocess
from config import (
    QUEUE_MODELS, REQUEST_BYTES, DEFAULT_ARRIVALS, DEFAULT_REPLICATIONS, DEFAULT_SEED, DEFAULT_WARMUP,
    EXPERIMENTS, FIXED_ARRIVAL_RATE_PER_MINUTE, LINK_DATA_RATE, LINK_DELAY, LOAD_SERVER_VALUES,
    METRICS, OUTPUT_DIR, PRIMARY_METRICS, RHO_VALUES, SERVER_VALUES, SERVICE_RATE_PER_MINUTE,
    SERVER_COUNT_EXPERIMENT, TRAFFIC_INTENSITY_EXPERIMENT,
)

from .build import NS3_VERSION, ns3_binary

# Columns that identify a configuration; every result file starts with them.
META_COLUMNS = (
    "point_id", "experiment", "model", "arrival_model", "service_model", "servers", "lambda_per_minute", "mu_per_minute", "rho",
)


def throughput_mbps(requests_per_second):
    """Count only the UDP payload of requests completed by the workers."""
    return requests_per_second * REQUEST_BYTES * 8 / 1_000_000


def validate_rates(arrival_rate, service_rate, servers, *, allow_zero=False):
    """Check both rates in the same units and require lambda < c * mu.

    Args:
        arrival_rate: lambda (any unit, but the same as service_rate).
        service_rate: mu of one worker.
        servers: number of workers c, a positive integer.
        allow_zero: accept lambda = 0 (valid for the formulas, not for a simulation).

    Raises:
        ValueError: with the offending values when a check fails.
    """
    if isinstance(servers, bool) or not isinstance(servers, int) or servers < 1:
        raise ValueError("servers must be a positive integer")
    if not math.isfinite(service_rate) or service_rate <= 0:
        raise ValueError("service rate per worker must be finite and positive")
    if not math.isfinite(arrival_rate) or arrival_rate < 0:
        raise ValueError("arrival rate must be finite and nonnegative")
    if arrival_rate == 0 and not allow_zero:
        raise ValueError("simulation requires a positive arrival rate")
    # Without lambda < c mu the queue grows without bound and has no steady state.
    if arrival_rate >= servers * service_rate:
        raise ValueError(f"steady-state comparison requires rho = lambda/(c mu) < 1, got lambda = {arrival_rate:g}, "
                         f"c = {servers}, mu = {service_rate:g} (rho = {arrival_rate / (servers * service_rate):.3f})")


@dataclass(frozen=True)
class Scenario:
    """One experiment setting. Arrival and service rates are in requests per minute.

    Attributes:
        point_id: unique name such as "load_c4_r750_poisson"; it also fixes the seeds.
        experiment: the traffic-intensity or server-count experiment identifier.
        servers: number of workers c.
        lambda_per_minute: total arrival rate lambda.
        mu_per_minute: service rate mu of one worker.
        arrival_model: "poisson" or "constant".
        service_model: "exponential" or "deterministic" (fixed duration 1/mu).
    """

    point_id: str
    experiment: str
    servers: int
    lambda_per_minute: float
    mu_per_minute: float = SERVICE_RATE_PER_MINUTE
    arrival_model: str = "poisson"
    service_model: str = "exponential"

    def __post_init__(self):
        """Reject invalid points before building or running ns-3."""
        try:
            validate_rates(self.lambda_per_minute, self.mu_per_minute, self.servers)
        except ValueError as error:
            # Tell the user which config.py list produced the unstable point.
            hint = {TRAFFIC_INTENSITY_EXPERIMENT: "RHO_VALUES must stay below 1",
                    SERVER_COUNT_EXPERIMENT: "each SERVER_VALUES entry must exceed lambda/mu"}.get(self.experiment, "")
            raise ValueError(f"{self.point_id}: {error}" + (f". In config.py, {hint}." if hint else "")) from None
        if (self.arrival_model, self.service_model) not in QUEUE_MODELS.values():
            raise ValueError("Choose M/M/c, D/M/c or M/D/c")

    @property
    def model(self):
        """M/M/c and M/D/c share the same arrival process."""
        return "mdc" if self.service_model == "deterministic" else self.arrival_model

    @property
    def arrival_rate(self):
        """Return total arrivals per second for ns-3 and Erlang C."""
        return self.lambda_per_minute / 60.0

    @property
    def service_rate(self):
        """Return service completions per second per busy worker."""
        return self.mu_per_minute / 60.0

    @property
    def rho(self):
        """Return the offered utilization per worker."""
        return self.lambda_per_minute / (self.servers * self.mu_per_minute)

    def metadata(self):
        """Export the configuration columns shared by the result files."""
        return {key: getattr(self, key) for key in META_COLUMNS}


@dataclass(frozen=True)
class SimulationSettings:
    """Control the measured arrival cohort and independent ns-3 replications.

    Attributes:
        warmup_arrivals: requests discarded at the start of each run.
        measurement_arrivals: requests measured after the warmup.
        replications: one count for all models or a dict of counts by model.
        seed: ns-3 base seed shared by all runs.
    """

    warmup_arrivals: int = DEFAULT_WARMUP
    measurement_arrivals: int = DEFAULT_ARRIVALS
    replications: int | dict[str, int] = field(default_factory=DEFAULT_REPLICATIONS.copy)
    seed: int = DEFAULT_SEED

    def __post_init__(self):
        """Check the sample counts and the seed range accepted by ns-3."""
        for name in ("warmup_arrivals", "measurement_arrivals", "seed"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
        if self.warmup_arrivals < 0:
            raise ValueError("warmup_arrivals must be nonnegative")
        if self.measurement_arrivals <= 0:
            raise ValueError("measurement_arrivals must be positive")
        if isinstance(self.replications, dict):
            if self.replications.keys() != QUEUE_MODELS.keys():
                raise ValueError("replications must specify all three model IDs")
            counts = self.replications.values()
        else:
            counts = (self.replications,)
        if any(isinstance(n, bool) or not isinstance(n, int) or n < 2 for n in counts):
            raise ValueError("replications must be integers of at least 2 per model")
        if not 0 < self.seed < 4_294_944_443:
            raise ValueError("ns-3 MRG32k3a base seed must be in 1..4294944442")
        if self.warmup_arrivals + self.measurement_arrivals >= 2**32:
            raise ValueError("ns-3 request counters must fit in uint32")

    def replication_count(self, model):
        """Return the number of runs for one configuration of this model."""
        if isinstance(self.replications, dict):
            return self.replications[model]
        return self.replications


def scenarios():
    """Create matched settings for both experiments and all three models.

    The traffic-intensity experiment varies rho for each c, with lambda = rho c mu.
    The server-count experiment varies c at a fixed arrival rate.

    Returns:
        A list of Scenario objects, grouped by queue model.
    """
    load_servers = sorted(set(LOAD_SERVER_VALUES))
    loads = sorted(set(RHO_VALUES))

    points = []
    for model, (arrival, service) in QUEUE_MODELS.items():
        # Test the same traffic intensities for each number of servers.
        for c in load_servers:
            for rho in loads:
                arrival_rate = rho * c * SERVICE_RATE_PER_MINUTE
                points.append(Scenario(
                    f"load_c{c}_r{round(rho * 1000):03d}_{model}", TRAFFIC_INTENSITY_EXPERIMENT,
                    c, arrival_rate, SERVICE_RATE_PER_MINUTE, arrival, service,
                ))
        # Test different numbers of servers at the fixed arrival rate.
        for c in SERVER_VALUES:
            points.append(Scenario(
                f"servers_c{c}_{model}", SERVER_COUNT_EXPERIMENT, c,
                FIXED_ARRIVAL_RATE_PER_MINUTE, SERVICE_RATE_PER_MINUTE, arrival, service,
            ))
    if len({p.point_id for p in points}) != len(points):
        raise ValueError("duplicate point IDs in configuration")
    return points


def ensure_dirs(output_dir=OUTPUT_DIR):
    """Create subdirectories for model tables, figures and trace files.

    Returns:
        The result directory as a Path.
    """
    root = Path(output_dir)
    for folder in ("analytical", "simulation", "figures", "raw", "animation"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    return root


def save_rows(path, rows):
    """Write a CSV with the column order of the first result row.

    Args:
        path: destination file; missing parent folders are created.
        rows: iterable of dicts that share the same keys.
    """
    rows = list(rows)
    if not rows:
        raise ValueError(f"refusing to write an empty result table: {path}")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_rows(path):
    """Read a saved CSV and report missing or empty files.

    Returns:
        A list of dicts with string values (callers convert the numbers).
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path} does not exist; run the calculation/simulation first")
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"empty result table: {path}")
    return rows


def make_seed(point_id, replication, base_seed=DEFAULT_SEED):
    """Map a scenario and repetition to a reproducible ns-3 run number.

    The number depends only on (base_seed, point_id, replication), never on the order
    of the grid, so adding a configuration leaves every other result unchanged.
    """
    # Hash the three keys, then fold the 64-bit digest into 1..2**51 - 1:
    # ns-3 uses run numbers below 2**51 to select RNG substreams.
    payload = f"{base_seed}:{point_id}:{replication}".encode("utf-8")
    return int.from_bytes(blake2b(payload, digest_size=8).digest(), "big") % ((1 << 51) - 1) + 1


def simulate_once(point, seed, settings=None, *, binary=None, trace_file=None,
                  queue_trace=None, animation_file=None):
    """Run the C++ target once and convert its single CSV row to Python values.

    Args:
        point: the Scenario to simulate.
        seed: ns-3 run number, normally from make_seed.
        settings: sample sizes and base seed (full-run defaults if omitted).
        binary: path of the compiled simulator; built on demand if omitted.
        trace_file, queue_trace, animation_file: optional per-request trace,
            queue-length trace and NetAnim XML written by the C++ program.

    Returns:
        A dict with the run settings followed by every column printed by ns-3.

    Raises:
        RuntimeError: if ns-3 fails or prints an unexpected result.
    """
    settings = settings or SimulationSettings()
    binary = Path(binary) if binary else ns3_binary()
    # Rates are passed per second, with full float precision.
    command = [
        str(binary),
        f"--arrivalModel={point.arrival_model}",
        f"--serviceModel={point.service_model}",
        f"--requestBytes={REQUEST_BYTES}",
        f"--servers={point.servers}",
        f"--lambda={point.arrival_rate:.17g}",
        f"--mu={point.service_rate:.17g}",
        f"--warmup={settings.warmup_arrivals}",
        f"--arrivals={settings.measurement_arrivals}",
        f"--baseSeed={settings.seed}",
        f"--run={seed}",
        f"--linkRate={LINK_DATA_RATE}",
        f"--linkDelay={LINK_DELAY}",
    ]
    if trace_file is not None:
        command.append(f"--traceFile={Path(trace_file).resolve()}")
    if queue_trace is not None:
        command.append(f"--queueTrace={Path(queue_trace).resolve()}")
    if animation_file is not None:
        command.append(f"--animationFile={Path(animation_file).resolve()}")
    # The program prints a CSV header and one data row on stdout.
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(f"ns-3 failed at {point.point_id}, run {seed}: {detail}")
    rows = list(csv.DictReader(io.StringIO(completed.stdout)))
    if len(rows) != 1:
        raise RuntimeError("ns-3 must return exactly one CSV result row")
    # Convert each column: counters to int, labels stay str, the rest to float.
    integers = {"arrivals", "generated_arrivals", "network_sent", "network_received",
                "waited_arrivals", "cohort_completed", "departures_in_window",
                "number_at_start", "number_at_end", "flow_residual"}
    strings = {"engine", "ns3_version", "arrival_model", "service_model"}
    result = {k: v if k in strings else int(v) if k in integers else float(v)
              for k, v in rows[0].items()}
    # Guard against running a stale or foreign binary.
    if result["engine"] != "ns-3" or result["ns3_version"] != NS3_VERSION:
        raise RuntimeError("Unexpected simulator provenance")
    if result["arrival_model"] != point.arrival_model:
        raise RuntimeError("ns-3 returned the wrong arrival model")
    if result.get("service_model") != point.service_model:
        raise RuntimeError("ns-3 returned the wrong service model")
    return {"base_seed": settings.seed, "warmup_arrivals": settings.warmup_arrivals,
            "measurement_arrivals": settings.measurement_arrivals, **result}


def summarize_replications(point, runs):
    """Pointwise Student-t 95% CIs; each independent run is one sample.

    For R runs with mean x and standard deviation s: SE = s / sqrt(R) and
    CI = x +- t(0.975, R - 1) SE (report equations (3.5)-(3.6)).

    Args:
        point: the Scenario the runs belong to.
        runs: the per-run dicts returned by simulate_once.

    Returns:
        One row with mean, _std, _se, _ci95_low and _ci95_high for every metric,
        plus totals of measured and waiting requests.
    """
    from scipy.stats import t as student_t

    n = len(runs)
    critical = float(student_t.ppf(.975, n - 1))
    row = {**point.metadata(), "replications": n, "engine": "ns-3", "ns3_version": NS3_VERSION,
           **{k: runs[0][k] for k in ("base_seed", "warmup_arrivals", "measurement_arrivals")}}
    # One set of columns per metric: mean, std, SE and the two CI bounds.
    for metric in METRICS:
        values = [r[metric] for r in runs]
        mean, std = statistics.mean(values), statistics.stdev(values)
        se = std / math.sqrt(n)
        row.update({metric: mean, f"{metric}_std": std, f"{metric}_se": se,
                    f"{metric}_ci95_low": mean - critical * se,
                    f"{metric}_ci95_high": mean + critical * se})
    row.update({"total_measured_arrivals": sum(r["arrivals"] for r in runs),
                "total_waited_arrivals": sum(r["waited_arrivals"] for r in runs),
                "warmup_s_mean": statistics.mean(r["warmup_s"] for r in runs),
                "measurement_s_mean": statistics.mean(r["measurement_s"] for r in runs)})
    return row
