"""Shared parameters, a single ns-3 run and independent-replication statistics.

Rates in the experiment grid are per minute. ns-3 and Erlang C use seconds.
"""

import csv
from dataclasses import dataclass
from hashlib import blake2b
import io
import math
from pathlib import Path
import statistics
import subprocess
from config import (
    ARRIVAL_MODELS, DEFAULT_ARRIVALS, DEFAULT_REPLICATIONS, DEFAULT_SEED, DEFAULT_WARMUP,
    EXPERIMENTS, EXTENDED_SWEEP, EXTRA_LOAD_SERVERS, EXTRA_RHO_VALUES,
    FIXED_ARRIVAL_RATE_PER_MINUTE, LINK_DATA_RATE, LINK_DELAY, LOAD_SERVERS,
    METRICS, OUTPUT_DIR, PRIMARY_METRICS, RHO_VALUES, SERVER_VALUES, SERVICE_RATE_PER_MINUTE,
)

from .build import NS3_VERSION, ns3_binary

META_COLUMNS = (
    "point_id", "experiment", "arrival_model", "servers", "lambda_per_minute", "mu_per_minute", "rho",
)


def validate_rates(arrival_rate, service_rate, servers, *, allow_zero=False):
    """Check both rates in the same units and require lambda < c * mu."""
    if isinstance(servers, bool) or not isinstance(servers, int) or servers < 1:
        raise ValueError("servers must be a positive integer")
    if not math.isfinite(service_rate) or service_rate <= 0:
        raise ValueError("service rate per worker must be finite and positive")
    if not math.isfinite(arrival_rate) or arrival_rate < 0:
        raise ValueError("arrival rate must be finite and nonnegative")
    if arrival_rate == 0 and not allow_zero:
        raise ValueError("simulation requires a positive arrival rate")
    if arrival_rate >= servers * service_rate:
        raise ValueError("steady-state comparison requires rho < 1")


@dataclass(frozen=True)
class Scenario:
    """One point of a sweep, expressed in requests per minute."""

    point_id: str
    experiment: str
    servers: int
    lambda_per_minute: float
    mu_per_minute: float = SERVICE_RATE_PER_MINUTE
    arrival_model: str = "poisson"

    def __post_init__(self):
        """Reject invalid points before building or running ns-3."""
        validate_rates(self.lambda_per_minute, self.mu_per_minute, self.servers)
        if self.arrival_model not in ARRIVAL_MODELS:
            raise ValueError("arrival_model must be poisson or constant")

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
    """Control the measured arrival cohort and independent ns-3 replications."""

    warmup_arrivals: int = DEFAULT_WARMUP
    measurement_arrivals: int = DEFAULT_ARRIVALS
    replications: int = DEFAULT_REPLICATIONS
    seed: int = DEFAULT_SEED

    def __post_init__(self):
        """Check the sample counts and the seed range accepted by ns-3."""
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
        if self.warmup_arrivals < 0:
            raise ValueError("warmup_arrivals must be nonnegative")
        if self.measurement_arrivals <= 0:
            raise ValueError("measurement_arrivals must be positive")
        if self.replications < 2:
            raise ValueError("at least two independent replications are needed for a CI")
        if not 0 < self.seed < 4_294_944_443:
            raise ValueError("ns-3 MRG32k3a base seed must be in 1..4294944442")
        if self.warmup_arrivals + self.measurement_arrivals >= 2**32:
            raise ValueError("ns-3 request counters must fit in uint32")


def scenarios():
    """Create matched Poisson and deterministic points for both sweeps."""
    load_servers = (LOAD_SERVERS,)
    loads = RHO_VALUES
    if EXTENDED_SWEEP:
        load_servers = sorted({LOAD_SERVERS, *EXTRA_LOAD_SERVERS})
        loads = sorted({*RHO_VALUES, *EXTRA_RHO_VALUES})

    points = []
    for model in ARRIVAL_MODELS:
        for c in load_servers:
            for rho in loads:
                arrival_rate = rho * c * SERVICE_RATE_PER_MINUTE
                points.append(Scenario(
                    f"load_c{c}_r{round(rho * 1000):03d}_{model}", "load_sweep",
                    c, arrival_rate, SERVICE_RATE_PER_MINUTE, model,
                ))
        for c in SERVER_VALUES:
            points.append(Scenario(
                f"servers_c{c}_{model}", "server_sweep", c,
                FIXED_ARRIVAL_RATE_PER_MINUTE, SERVICE_RATE_PER_MINUTE, model,
            ))
    if len({p.point_id for p in points}) != len(points):
        raise ValueError("duplicate point IDs in configuration")
    return points


def ensure_dirs(output_dir=OUTPUT_DIR):
    """Create subdirectories for model tables, figures and trace files."""
    root = Path(output_dir)
    for folder in ("analytical", "simulation", "figures", "raw", "animation"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    return root


def save_rows(path, rows):
    """Write a CSV with the column order of the first result row."""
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
    """Read a saved CSV and report missing or empty files."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{path} does not exist; run the calculation/simulation first")
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"empty result table: {path}")
    return rows


def make_seed(point_id, replication, base_seed=DEFAULT_SEED):
    """Map a scenario and repetition to a reproducible ns-3 run number."""
    # ns-3 uses run numbers below 2**51 to select RNG substreams.
    payload = f"{base_seed}:{point_id}:{replication}".encode("utf-8")
    return int.from_bytes(blake2b(payload, digest_size=8).digest(), "big") % ((1 << 51) - 1) + 1


def simulate_once(point, seed, settings=None, *, binary=None, trace_file=None,
                  queue_trace=None, animation_file=None):
    """Run the C++ target once and convert its single CSV row to Python values."""
    settings = settings or SimulationSettings()
    binary = Path(binary) if binary else ns3_binary()
    command = [
        str(binary),
        f"--arrivalModel={point.arrival_model}",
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
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode:
        detail = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(f"ns-3 failed at {point.point_id}, run {seed}: {detail}")
    rows = list(csv.DictReader(io.StringIO(completed.stdout)))
    if len(rows) != 1:
        raise RuntimeError("ns-3 must return exactly one CSV result row")
    integers = {"arrivals", "generated_arrivals", "network_sent", "network_received",
                "waited_arrivals", "cohort_completed", "departures_in_window",
                "number_at_start", "number_at_end", "flow_residual"}
    strings = {"engine", "ns3_version", "arrival_model"}
    result = {k: v if k in strings else int(v) if k in integers else float(v)
              for k, v in rows[0].items()}
    if result["engine"] != "ns-3" or result["ns3_version"] != NS3_VERSION:
        raise RuntimeError("Unexpected simulator provenance")
    if result["arrival_model"] != point.arrival_model:
        raise RuntimeError("ns-3 returned the wrong arrival model")
    return {"base_seed": settings.seed, "warmup_arrivals": settings.warmup_arrivals,
            "measurement_arrivals": settings.measurement_arrivals, **result}


def summarize_replications(point, runs):
    """Pointwise Student-t 95% CIs; each independent run is one sample."""
    from scipy.stats import t as student_t

    n = len(runs)
    critical = float(student_t.ppf(.975, n - 1))
    row = {**point.metadata(), "replications": n, "engine": "ns-3", "ns3_version": NS3_VERSION,
           **{k: runs[0][k] for k in ("base_seed", "warmup_arrivals", "measurement_arrivals")}}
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
