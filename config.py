"""Central settings for the ns-3 M/M/c and D/M/c experiments.

Edit this file, save it, and run:  .venv/bin/python main.py
Every script reads its parameters from here; no other file needs to change.

- QUICK_RUN = True: short run (about 15 s) written to QUICK_OUTPUT_DIR. Use it to try new values.
- QUICK_RUN = False: full run (about 3 minutes) that REPLACES results/, i.e. the numbers in Report.docx.
  Set the values back and rerun to restore them: seeds are fixed, so the same values give the same files.
Every point must satisfy lambda < c * mu (rho < 1); main.py names the point and variable otherwise.
"""

from pathlib import Path
from tempfile import gettempdir

ROOT = Path(__file__).resolve().parent

# Queue and link settings. Rates in the sweep are in requests per minute.
SERVICE_RATE_PER_MINUTE = 40.0  # mu per worker
# Load sweep: every c below is crossed with every rho, and lambda = rho * c * mu.
LOAD_SERVER_VALUES = (1, 2, 4, 6, 8)  # c = 1 matches Kulkarni Thm 7.15-7.17
RHO_VALUES = (0.20, 0.40, 0.50, 0.60, 0.75, 0.80, 0.90, 0.95)  # each in (0, 0.995]; the D/M/c theory stops near 1
# Worker sweep: lambda stays fixed, so every c must exceed lambda / mu (3 with the defaults).
FIXED_ARRIVAL_RATE_PER_MINUTE = 120.0  # lambda for the worker sweep
SERVER_VALUES = (4, 5, 6, 7, 8)
WAIT_PROB_TARGET = 0.10  # dotted target line in worker_sweep.png
# Relative errors are also summarized over points whose 5 runs saw at least this many waiting requests.
MIN_WAITS_FOR_RELATIVE_ERROR = 100
LINK_DATA_RATE = "1Gbps"
LINK_DELAY = "1us"

# Sample sizes, seed and output directory for the full run.
FULL_OUTPUT_DIR = ROOT / "results"
DEFAULT_WARMUP = 5_000
DEFAULT_ARRIVALS = 100_000
DEFAULT_REPLICATIONS = 5  # at least 2 for a confidence interval
DEFAULT_SEED = 2026       # 1..4294944442

# The shorter presentation run writes to a separate directory.
QUICK_RUN = False
QUICK_OUTPUT_DIR = Path(gettempdir()) / "csktm-ns3-demo"
QUICK_WARMUP = 100
QUICK_ARRIVALS = 1_000
QUICK_REPLICATIONS = 3

# Independent short runs for NetAnim exports.
DEMO_SERVERS = 4
DEMO_RHO = 0.90
DEMO_ARRIVALS = 200
DEMO_RUN = 1

# Output names and measurement columns shared by the pipeline.
OUTPUT_DIR = QUICK_OUTPUT_DIR if QUICK_RUN else FULL_OUTPUT_DIR

ARRIVAL_MODELS = ("poisson", "constant")
MODEL_LABELS = {"poisson": "M/M/c", "constant": "D/M/c"}
MODEL_FILES = {"poisson": "MMc", "constant": "DMc"}
# Erlang C for M/M/c; arrival-epoch Markov chain (Kulkarni, Sec. 7.6.2) for D/M/c.
ANALYTICAL_TABLES = {model: Path("analytical") / f"{name}.csv" for model, name in MODEL_FILES.items()}
THEORY_LABELS = {"poisson": "Erlang C", "constant": "GI/M/c chain"}
EXPERIMENTS = ("load_sweep", "server_sweep")
PRIMARY_METRICS = ("wait_prob", "avg_queue", "avg_wait_s", "avg_response_s")
METRICS = PRIMARY_METRICS + ("avg_system", "utilization", "throughput_rps", "avg_service_s")
