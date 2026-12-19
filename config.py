"""Central settings for the ns-3 M/M/c and D/M/c experiments.

Edit this file, save it, and run python main.py.
"""

from pathlib import Path
from tempfile import gettempdir

ROOT = Path(__file__).resolve().parent

# Queue and link settings. Rates in the sweep are in requests per minute.
SERVICE_RATE_PER_MINUTE = 40.0  # mu per worker
LOAD_SERVERS = 4
RHO_VALUES = (0.2, 0.4, 0.6, 0.8, 0.9)
FIXED_ARRIVAL_RATE_PER_MINUTE = 120.0  # lambda for the worker sweep
SERVER_VALUES = (4, 5, 6, 7, 8)
WAIT_PROB_TARGET = 0.10
LINK_DATA_RATE = "1Gbps"
LINK_DELAY = "1us"

# Add worker counts and loads to the crossed sweep when enabled.
EXTENDED_SWEEP = False
EXTRA_LOAD_SERVERS = (2, 6, 8)
EXTRA_RHO_VALUES = (0.50, 0.75, 0.95)
EXTENDED_OUTPUT_DIR = ROOT / "results_extended"

# Sample sizes, seed and output directory for the full run.
FULL_OUTPUT_DIR = ROOT / "results"
DEFAULT_WARMUP = 5_000
DEFAULT_ARRIVALS = 100_000
DEFAULT_REPLICATIONS = 5
DEFAULT_SEED = 2026

# The shorter presentation run writes to a separate directory.
QUICK_RUN = False
QUICK_OUTPUT_DIR = Path(gettempdir()) / "csktm-ns3-demo"
QUICK_WARMUP = 100
QUICK_ARRIVALS = 1_000
QUICK_REPLICATIONS = 3

# Independent short runs for NetAnim exports.
DEMO_RHO = 0.90
DEMO_ARRIVALS = 200
DEMO_RUN = 1

# Output names and measurement columns shared by the pipeline.
if QUICK_RUN:
    OUTPUT_DIR = QUICK_OUTPUT_DIR / "extended" if EXTENDED_SWEEP else QUICK_OUTPUT_DIR
else:
    OUTPUT_DIR = EXTENDED_OUTPUT_DIR if EXTENDED_SWEEP else FULL_OUTPUT_DIR

ARRIVAL_MODELS = ("poisson", "constant")
MODEL_LABELS = {"poisson": "M/M/c", "constant": "D/M/c"}
MODEL_FILES = {"poisson": "MMc", "constant": "DMc"}
ANALYTICAL_TABLE = Path("analytical") / f"{MODEL_FILES['poisson']}.csv"
EXPERIMENTS = ("load_sweep", "server_sweep")
PRIMARY_METRICS = ("wait_prob", "avg_queue", "avg_wait_s", "avg_response_s")
METRICS = PRIMARY_METRICS + ("avg_system", "utilization", "throughput_rps", "avg_service_s")
