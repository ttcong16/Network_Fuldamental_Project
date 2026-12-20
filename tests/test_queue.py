"""Known answers, real ns-3 packet runs, FIFO traces, and data integrity checks."""

import copy
from contextlib import redirect_stdout
import io
import csv
import json
from pathlib import Path
import tempfile
import math
import statistics
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import config
from lab import experiment as sweep
from lab.experiment import make_seed, simulate_once, summarize_replications
from lab.report import _verify_replications_match, read_sweep, run_validation
from main import analytical_point, arrival_epoch_metrics, decay_rate, dmc_metrics, main, mmc_metrics


class QueueTests(unittest.TestCase):
    """Unit tests for the formulas and integration tests that run the real ns-3 binary.

    Run with: .venv/bin/python -m unittest discover -s tests
    """

    def test_exercise_3_3(self):
        """Erlang C reproduces the exact fractions of lecture Exercise 3.3 (c = 4, lambda = 2/s)."""
        r = mmc_metrics(2, 40 / 60, 4)
        self.assertAlmostEqual(r["wait_prob"], 27 / 53)
        self.assertAlmostEqual(r["avg_queue"], 81 / 53)
        self.assertAlmostEqual(r["avg_wait_s"], 81 / 106)
        self.assertAlmostEqual(r["avg_response_s"], 120 / 53)

    def test_one_worker(self):
        """With c = 1, Erlang C reduces to M/M/1: P(wait) = rho, Nq = rho^2/(1 - rho)."""
        r = mmc_metrics(.8, 1, 1)
        self.assertAlmostEqual(r["wait_prob"], .8)
        self.assertAlmostEqual(r["avg_queue"], 3.2)
        self.assertAlmostEqual(r["avg_response_s"], 5)

    def test_dm1_matches_kulkarni_closed_form(self):
        """The D/M/c chain at c = 1 matches the closed-form D/M/1 results."""
        # Kulkarni Thm 7.15-7.17: P(wait) = sigma and Wq = sigma / (mu (1 - sigma)).
        mu = 40 / 60
        for rho in (.2, .5, .75, .95):
            with self.subTest(rho=rho):
                r = dmc_metrics(rho * mu, mu, 1)
                sigma = r["sigma"]
                self.assertAlmostEqual(sigma, math.exp(-(1 - sigma) / rho), places=14)
                self.assertTrue(0 < sigma < 1)
                self.assertAlmostEqual(r["wait_prob"], sigma, places=12)
                self.assertAlmostEqual(r["avg_wait_s"], sigma / (mu * (1 - sigma)), places=8)

    def test_arrival_epoch_chain_reproduces_erlang_c(self):
        """The GI/M/c chain fed with exponential gaps gives back Erlang C."""
        # With exponential gaps the same chain must give Erlang C, which checks the solver itself.
        for lam, mu, c in ((2, 40 / 60, 4), (.2 * 40 / 60, 40 / 60, 1), (.95 * 8 * 40 / 60, 40 / 60, 8)):
            with self.subTest(parameters=(lam, mu, c)):
                chain = arrival_epoch_metrics(lam, mu, c, "poisson")
                reference = mmc_metrics(lam, mu, c)
                self.assertAlmostEqual(decay_rate(lam, mu, c, "poisson"), lam / (c * mu))
                for metric in ("wait_prob", "avg_queue", "avg_wait_s", "avg_response_s"):
                    self.assertAlmostEqual(chain[metric], reference[metric], delta=1e-8)

    def test_dmc_waiting_structure(self):
        """D/M/c obeys Tq = P(wait)/(c mu (1 - sigma)) and always waits less than M/M/c."""
        # GI/M/c: a waiting request waits Exp(c mu (1 - sigma)), and even gaps never wait longer.
        mu = 40 / 60
        for c in (2, 4, 8):
            for rho in (.4, .75, .95):
                with self.subTest(c=c, rho=rho):
                    r = dmc_metrics(rho * c * mu, mu, c)
                    self.assertAlmostEqual(r["avg_wait_s"], r["wait_prob"] / (c * mu * (1 - r["sigma"])), delta=1e-9)
                    self.assertLess(r["avg_wait_s"], mmc_metrics(rho * c * mu, mu, c)["avg_wait_s"])
        with self.assertRaises(ValueError):
            dmc_metrics(4, 1, 4)

    def test_invalid_and_unstable_parameters(self):
        """Unstable or invalid rates, worker counts and seeds raise ValueError."""
        for lam, mu, c in [(4, 1, 4), (-1, 1, 4), (1, 0, 4), (1, 1, 0), (1, 1, 1.5)]:
            with self.subTest(parameters=(lam, mu, c)), self.assertRaises(ValueError):
                mmc_metrics(lam, mu, c)
        for seed in (0, 4_294_944_443):
            with self.subTest(seed=seed), self.assertRaises(ValueError):
                sweep.SimulationSettings(seed=seed)

    def test_ns3_trace_fifo_parallelism_warmup_and_drain(self):
        """Check one ns-3 run against its per-request trace.

        Verifies the packet counts, the shared FIFO order, at most c busy workers,
        the time averages over the window, and that the cohort drains after it.
        """
        point = sweep.Scenario("trace", "load_sweep", 2, 108, 60)
        settings = sweep.SimulationSettings(30, 500, 5)
        with tempfile.TemporaryDirectory() as folder:
            trace = Path(folder) / "jobs.csv"
            r = simulate_once(point, make_seed("trace", 0), settings, trace_file=trace)
            with trace.open() as f:
                jobs = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]
        jobs.sort(key=lambda j: j["id"])
        self.assertEqual(len(jobs), 530)
        self.assertEqual(r["engine"], "ns-3")
        self.assertEqual(r["network_sent"], 530)
        self.assertEqual(r["network_received"], 530)
        self.assertEqual(r["cohort_completed"], 500)
        self.assertEqual(r["flow_residual"], 0)
        self.assertGreater(r["waited_arrivals"], 0)
        starts = [j["start_s"] for j in jobs]
        self.assertEqual(starts, sorted(starts))  # a shared FIFO, not per-worker queues
        active = 0
        events = sorted([(j["start_s"], 1) for j in jobs] +
                        [(j["completion_s"], -1) for j in jobs])
        for _, delta in events:
            active += delta  # departures first when a worker takes its next job
            self.assertGreaterEqual(active, 0)
            self.assertLessEqual(active, point.servers)
        measured = [j for j in jobs if j["measured"]]
        lo, hi = jobs[29]["arrival_s"], jobs[-1]["arrival_s"]
        overlap = lambda a, b: max(0, min(b, hi) - max(a, lo))
        queue_area = sum(overlap(j["arrival_s"], j["start_s"]) for j in jobs)
        busy_area = sum(overlap(j["start_s"], j["completion_s"]) for j in jobs)
        self.assertAlmostEqual(r["warmup_s"], lo)
        self.assertAlmostEqual(r["measurement_s"], hi - lo)
        self.assertAlmostEqual(r["avg_queue"], queue_area / (hi - lo))
        self.assertAlmostEqual(r["utilization"], busy_area / (hi - lo) / point.servers)
        self.assertAlmostEqual(r["avg_wait_s"],
                               sum(j["start_s"] - j["arrival_s"] for j in measured) / 500)
        self.assertAlmostEqual(r["avg_response_s"],
                               sum(j["completion_s"] - j["arrival_s"] for j in measured) / 500)
        self.assertGreater(max(j["completion_s"] for j in jobs), hi)  # cohort is drained
        self.assertGreaterEqual(r["number_at_start"], 1)  # warmup queue was retained

    def test_ns3_matches_known_theory(self):
        """A full-length Poisson run lands close to the Erlang C values."""
        point = sweep.Scenario("known", "load_sweep", 4, 120, 40)
        r = simulate_once(point, make_seed("known", 0), sweep.SimulationSettings())
        theory = mmc_metrics(point.arrival_rate, point.service_rate, point.servers)
        self.assertLess(abs(r["wait_prob"] - theory["wait_prob"]), .03)
        self.assertLess(abs(r["avg_wait_s"] - theory["avg_wait_s"]), .08)
        self.assertLess(abs(r["avg_response_s"] - theory["avg_response_s"]), .10)

    def test_ns3_constant_arrivals_match_dmc_theory(self):
        """A full-length evenly spaced run lands close to the D/M/c chain values."""
        point = sweep.Scenario("known_dmc", "load_sweep", 4, 120, 40, "constant")
        r = simulate_once(point, make_seed(point.point_id, 0), sweep.SimulationSettings())
        theory = dmc_metrics(point.arrival_rate, point.service_rate, point.servers)
        self.assertLess(abs(r["wait_prob"] - theory["wait_prob"]), .03)
        self.assertLess(abs(r["avg_wait_s"] - theory["avg_wait_s"]), .06)
        self.assertLess(abs(r["avg_response_s"] - theory["avg_response_s"]), .10)

    def test_netanim_observes_queue_without_changing_results(self):
        """Writing a NetAnim XML leaves the measured results identical, and its counters are sane."""
        for model in config.ARRIVAL_MODELS:
            with self.subTest(model=model):
                point = sweep.Scenario("animation", "load_sweep", 2, 108, 60, model)
                settings = sweep.SimulationSettings(0, 200, 5)
                seed = make_seed(point.point_id, 0)
                baseline = simulate_once(point, seed, settings)
                with tempfile.TemporaryDirectory() as folder:
                    xml = Path(folder) / "animation.xml"
                    animated = simulate_once(point, seed, settings, animation_file=xml)
                    document = ET.parse(xml).getroot()
                self.assertEqual(animated, baseline)
                self.assertEqual(len(document.findall("node")), 2)
                counters = {row.attrib["n"]: row.attrib["ncId"] for row in document.findall("ncs")}
                names = ("Application FIFO length", "Busy workers", "Completed requests")
                values = {name: [int(float(row.attrib["v"])) for row in document.findall("nc")
                                 if row.attrib["c"] == counters[name] and row.attrib["i"] == "1"]
                          for name in names}
                self.assertGreater(max(values[names[0]]), 0)  # queue becomes nonempty in this demo
                self.assertEqual(max(values[names[1]]), point.servers)
                self.assertEqual([values[name][-1] for name in names], [0, 0, 200])

    def test_default_scope_and_sample_count(self):
        """The default config.py grid has 90 points and 45,000,000 measured requests."""
        settings = sweep.SimulationSettings()
        points = sweep.scenarios()
        self.assertEqual(config.EXPERIMENTS, ("load_sweep", "server_sweep"))
        self.assertEqual(len(points), 90)
        self.assertEqual(settings.measurement_arrivals, 100_000)
        self.assertEqual(settings.replications, 5)
        self.assertEqual(len(points) * settings.replications * settings.measurement_arrivals, 45_000_000)
        self.assertIn(1, {p.servers for p in points if p.experiment == "load_sweep"})
        for model in config.ARRIVAL_MODELS:
            self.assertEqual(sum(p.arrival_model == model and p.experiment == "load_sweep" for p in points), 40)
            self.assertEqual(sum(p.arrival_model == model and p.experiment == "server_sweep" for p in points), 5)

    def test_constant_arrivals_fifo_and_state_trace(self):
        """The constant source sends exactly every 1/lambda; the queue trace matches the averages."""
        point = sweep.Scenario("constant_trace", "load_sweep", 2, 108, 60, "constant")
        settings = sweep.SimulationSettings(30, 1000, 5)
        with tempfile.TemporaryDirectory() as folder:
            jobs_path, queue_path = Path(folder) / "jobs.csv", Path(folder) / "queue.csv"
            r = simulate_once(point, make_seed(point.point_id, 0), settings,
                              trace_file=jobs_path, queue_trace=queue_path)
            with jobs_path.open() as f:
                jobs = sorted(({k: float(v) for k, v in row.items()} for row in csv.DictReader(f)),
                              key=lambda j: j["id"])
            with queue_path.open() as f:
                states = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]
        self.assertEqual(r["arrival_model"], "constant")
        self.assertEqual(len(jobs), 1030)
        self.assertEqual(r["arrivals"], 1000)
        self.assertEqual(r["cohort_completed"], 1000)
        for previous, current in zip(jobs, jobs[1:]):
            self.assertAlmostEqual(current["arrival_s"] - previous["arrival_s"], 1 / point.arrival_rate, delta=2e-9)
            self.assertGreaterEqual(current["start_s"], previous["start_s"])
        self.assertEqual(states[0], {"time_s": 0, "queue_length": 0, "busy_workers": 0})
        self.assertEqual((states[-1]["queue_length"], states[-1]["busy_workers"]), (0, 0))
        self.assertEqual(max(v["busy_workers"] for v in states), point.servers)
        lo, hi = jobs[29]["arrival_s"], jobs[-1]["arrival_s"]
        queue_area = sum(a["queue_length"] * max(0, min(b["time_s"], hi) - max(a["time_s"], lo))
                         for a, b in zip(states, states[1:]))
        self.assertAlmostEqual(r["avg_queue"], queue_area / (hi - lo))
        self.assertAlmostEqual(r["avg_wait_s"],
                               statistics.mean(j["start_s"] - j["arrival_s"] for j in jobs if j["measured"]))

    def test_poisson_intervals_are_not_constant(self):
        """Poisson gaps have mean 1/lambda and coefficient of variation close to 1."""
        point = sweep.Scenario("poisson_trace", "load_sweep", 4, 120, 40)
        with tempfile.TemporaryDirectory() as folder:
            trace = Path(folder) / "jobs.csv"
            simulate_once(point, make_seed(point.point_id, 0), sweep.SimulationSettings(0, 5000, 5), trace_file=trace)
            with trace.open() as f:
                jobs = sorted(csv.DictReader(f), key=lambda j: int(j["id"]))
        gaps = [float(b["arrival_s"]) - float(a["arrival_s"]) for a, b in zip(jobs, jobs[1:])]
        self.assertAlmostEqual(statistics.mean(gaps), 1 / point.arrival_rate, delta=.03)
        self.assertAlmostEqual(statistics.stdev(gaps) / statistics.mean(gaps), 1, delta=.08)

    def test_each_source_uses_its_own_theory(self):
        """Constant points get D/M/c theory, not Erlang C; unknown models are rejected."""
        point = sweep.Scenario("dmc", "load_sweep", 4, 120, 40, "constant")
        row = analytical_point(point)
        expected = dmc_metrics(point.arrival_rate, point.service_rate, point.servers)
        self.assertEqual(row["arrival_model"], "constant")
        self.assertAlmostEqual(row["avg_wait_s"], expected["avg_wait_s"])
        self.assertNotAlmostEqual(row["wait_prob"], mmc_metrics(2, 40 / 60, 4)["wait_prob"], places=2)
        with self.assertRaises(ValueError):
            sweep.Scenario("bad", "load_sweep", 4, 120, 40, "unknown")

    def test_reproducibility(self):
        """The same run number gives the same result; another replication gets another number."""
        for model in config.ARRIVAL_MODELS:
            point = sweep.Scenario("test_" + model, "load_sweep", 2, 60, 60, model)
            settings = sweep.SimulationSettings(20, 1000, 5)
            seed = make_seed(point.point_id, 0)
            self.assertEqual(simulate_once(point, seed, settings), simulate_once(point, seed, settings))
            self.assertNotEqual(seed, make_seed(point.point_id, 1))

    def test_compact_pipeline_and_mmc_only_reference(self):
        """Run main.py end to end with small samples and check every output file.

        Also checks that validation catches an edited summary statistic.
        """
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            root = Path(folder)
            with patch.object(config, "OUTPUT_DIR", root), patch("sys.argv", [
                "main.py", "--warmup", "20", "--n", "1000", "--reps", "5"
            ]):
                main()
            expected = {
                "analytical/MMc.csv", "analytical/DMc.csv", "simulation/MMc.csv", "simulation/DMc.csv",
                "summary.md", "figures/analytical_MMc.png", "figures/analytical_DMc.png",
                "figures/simulation_MMc.png", "figures/simulation_DMc.png",
                "figures/validate_MMc.png", "figures/validate_DMc.png",
                "figures/compare_models.png", "figures/worker_sweep.png",
                "animation/poisson.xml", "animation/constant.xml",
                "raw/replications.csv", "raw/run_info.json",
            }
            self.assertEqual({str(f.relative_to(root)) for f in root.rglob("*") if f.is_file()}, expected)
            manifest = json.loads((root / "raw/run_info.json").read_text())
            result = manifest["validation"]
            for model in config.ARRIVAL_MODELS:
                self.assertEqual(ET.parse(root / "animation" / f"{model}.xml").getroot().tag, "anim")
            for filename, model in (("MMc.csv", "poisson"), ("DMc.csv", "constant")):
                for folder in ("analytical", "simulation"):
                    rows = sweep.load_rows(root / folder / filename)
                    self.assertEqual(len(rows), 45)
                    self.assertEqual({r["arrival_model"] for r in rows}, {model})
            tables = [row for name in config.EXPERIMENTS for row in read_sweep(root, name)]
            self.assertEqual(len(tables), 360)
            primary = [row for row in tables if row["metric"] in config.PRIMARY_METRICS]
            self.assertEqual(len(primary), 180)
            for row in primary:
                m, d = float(row["poisson_mean"]), float(row["constant_mean"])
                self.assertEqual(float(row["absolute_error"]), abs(m - float(row["theory"])))
                self.assertEqual(float(row["constant_absolute_error"]), abs(d - float(row["constant_theory"])))
                self.assertEqual(float(row["constant_minus_poisson"]), d - m)
            self.assertIn("Đối chiếu D/M/1", (root / "summary.md").read_text(encoding="utf-8"))
            # Even a secondary statistic must still be verified against the raw replications.
            path = root / "simulation/DMc.csv"
            rows = sweep.load_rows(path)
            rows[0]["wait_prob_std"] = "-1"
            sweep.save_rows(path, rows)
            with self.assertRaisesRegex(ValueError, "raw/summary mismatch"):
                run_validation(root)
        self.assertEqual(result["points"], 90)
        self.assertEqual(result["replication_runs"], 450)
        self.assertEqual(result["total_measured_arrivals"], 450_000)
        self.assertEqual(result["mmc_theory_comparisons"], 180)
        self.assertEqual(result["dmc_theory_comparisons"], 180)
        self.assertEqual(result["arrival_comparisons"], 180)

    def test_student_t_interval(self):
        """Mean, standard deviation and the Student-t 95% CI on a known sample 1..5."""
        point = sweep.scenarios()[0]
        runs = [{"base_seed": 1, "warmup_arrivals": 0, "measurement_arrivals": 1,
                 "arrivals": 1, "waited_arrivals": 1, "warmup_s": 0, "measurement_s": 1,
                 **{metric: float(v) for metric in config.METRICS}} for v in range(1, 6)]
        r = summarize_replications(point, runs)
        self.assertAlmostEqual(r["avg_wait_s"], 3)
        self.assertAlmostEqual(r["avg_wait_s_std"], math.sqrt(2.5))
        self.assertAlmostEqual(r["avg_wait_s_ci95_low"], 1.0367568385)

    def test_raw_summary_and_duplicate_seed_guards(self):
        """Validation rejects duplicated runs, wrong counts, a non-ns-3 engine and edited statistics."""
        point = sweep.scenarios()[0]
        settings = sweep.SimulationSettings(20, 1000, 5)
        runs = [{**point.metadata(), "replication": rep,
                 "seed": make_seed(point.point_id, rep, settings.seed),
                 **simulate_once(point, make_seed(point.point_id, rep, settings.seed), settings)} for rep in range(5)]
        summary = summarize_replications(point, runs)
        _verify_replications_match(runs, {point.point_id: summary})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            _verify_replications_match([copy.deepcopy(runs[0]) for _ in runs], {point.point_id: summary})
        changed_runs = copy.deepcopy(runs)
        changed_runs[0]["network_received"] -= 1
        with self.assertRaisesRegex(ValueError, "counts"):
            _verify_replications_match(changed_runs, {point.point_id: summary})
        changed_runs = copy.deepcopy(runs)
        changed_runs[0]["engine"] = "python"
        with self.assertRaisesRegex(ValueError, "expected ns-3"):
            _verify_replications_match(changed_runs, {point.point_id: summary})
        for column in ("avg_wait_s", "avg_wait_s_std", "avg_wait_s_se", "avg_wait_s_ci95_high"):
            changed = dict(summary)
            changed[column] += .01
            with self.subTest(column=column), self.assertRaisesRegex(ValueError, "raw/summary mismatch"):
                _verify_replications_match(runs, {point.point_id: changed})


if __name__ == "__main__":
    unittest.main()
