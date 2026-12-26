"""Save model tables and validate their measurements against the raw runs."""

from collections import defaultdict
import json
import math
from pathlib import Path

import config
from config import ANALYTICAL_TABLES, MIN_WAITS_FOR_RELATIVE_ERROR, MODEL_FILES

from . import experiment as experiments
from .build import NS3_VERSION
from .experiment import load_rows, make_seed, save_rows, summarize_replications
from .theory import analytical_point

# Column suffix of each statistic in the simulation tables, e.g. avg_wait_s_ci95_low.
STAT_SUFFIXES = {"mean": "", "ci95_low": "_ci95_low", "ci95_high": "_ci95_high",
                 "std": "_std", "se": "_se"}
# Per-point totals that run_info.json stores to detect edited summary tables.
POINT_TOTALS = ("total_measured_arrivals", "total_waited_arrivals", "warmup_s_mean", "measurement_s_mean")
# The original M/M/c table used "theory" without a model prefix.
PREFIX = {"poisson": "", "constant": "constant_", "mdc": "mdc_"}
SIMULATION_COLUMNS = (
    *experiments.META_COLUMNS, "engine", "ns3_version", "replications", "base_seed", "warmup_arrivals",
    "measurement_arrivals",
    *(metric + suffix for metric in config.METRICS for suffix in STAT_SUFFIXES.values()),
    *POINT_TOTALS,
)


def _check_matching_meta(row, other, key, columns=experiments.META_COLUMNS):
    """Check that two result rows describe the same configuration.

    Text columns must be equal; numeric columns may differ only by rounding.

    Raises:
        ValueError: naming the configuration and the first differing column.
    """
    for col in columns:
        equal = (row[col] == other[col]) if col in ("point_id", "experiment", "model", "arrival_model", "service_model") else (
            abs(float(row[col]) - float(other[col])) <= 1e-10
        )
        if not equal:
            raise ValueError(f"configuration mismatch at {key}: {col}; rerun both steps")


def _recorded_scenarios(manifest):
    """Restore the grid used to generate a saved set of results.

    Args:
        manifest: the parsed raw/run_info.json.

    Returns:
        The list of Scenario objects that the saved run simulated.
    """
    if "service_model" not in manifest["scenarios"][0]:
        raise ValueError("Saved data predates M/D/c. Run main.py once to generate all three models.")
    if manifest.get("request_bytes") != config.REQUEST_BYTES:
        raise ValueError("Saved payload size differs from REQUEST_BYTES. Rerun main.py.")
    return [
        experiments.Scenario(row["point_id"], row["experiment"], row["servers"],
                     row["lambda_per_minute"], row["mu_per_minute"], row["arrival_model"], row["service_model"])
        for row in manifest["scenarios"]
    ]


def _scenario_groups(experiment, points):
    """Match the three queues at the same lambda, mu and c."""
    groups = defaultdict(dict)
    for point in points:
        if point.experiment == experiment:
            key = (point.servers, point.lambda_per_minute, point.mu_per_minute)
            if point.model in groups[key]:
                raise ValueError(f"Duplicate {point.model} configuration at {key}")
            groups[key][point.model] = point
    for key, group in groups.items():
        if group.keys() != MODEL_FILES.keys():
            raise ValueError(f"Missing configurations at {key}. Rerun main.py.")
    return groups.values()


def _model_check(row, model, theory):
    """Compare one simulated source with its own theoretical value.

    Returns:
        (absolute error, relative error in %, whether theory lies inside the 95% CI).
    """
    mean = float(row[f"{model}_mean"])
    error = abs(mean - theory)
    return error, 100 * error / theory if theory else 0, (
        float(row[f"{model}_ci95_low"]) <= theory <= float(row[f"{model}_ci95_high"]))


def _comparison(row):
    """Compare each simulation with its theory and with the M/M/c baseline."""
    baseline = float(row["poisson_mean"])
    result = {}
    for model, prefix in PREFIX.items():
        theory = float(row[prefix + "theory"])
        error, relative, covered = _model_check(row, model, theory)
        result[prefix + "absolute_error"] = error
        result[prefix + "relative_error_pct"] = relative
        result[prefix + "theory_in_ci95"] = covered
        if model != "poisson":
            difference = float(row[model + "_mean"]) - baseline
            result[model + "_minus_poisson"] = difference
            key = "reduction_pct" if model == "constant" else "mdc_reduction_pct"
            result[key] = -100 * difference / baseline if baseline > 0 else ""
    return result


def write_model_tables(root, theory, summaries=None):
    """Write one file per model and method, with one row per configuration.

    Args:
        root: result directory.
        theory: theory rows, split by queue model under analytical/.
        summaries: optional summaries, split by queue model under simulation/.
    """
    theory = list(theory)
    for model in MODEL_FILES:
        save_rows(root / ANALYTICAL_TABLES[model], [row for row in theory if row["model"] == model])
    if summaries is not None:
        summaries = list(summaries)
        for model, name in MODEL_FILES.items():
            rows = [{key: row[key] for key in SIMULATION_COLUMNS}
                    for row in summaries if row["model"] == model]
            save_rows(root / "simulation" / f"{name}.csv", rows)


def _index_model_table(path, points):
    """Match all CSV rows to the expected scenario IDs and parameters.

    Returns:
        A dict from point_id to its CSV row.

    Raises:
        ValueError: if a row is duplicated, unexpected, missing or has other parameters.
    """
    expected = {point.point_id: point for point in points}
    result = {}
    for row in load_rows(path):
        point_id = row["point_id"]
        point = expected.pop(point_id, None)
        if point is None:
            raise ValueError(f"Duplicate or unexpected configuration in {path.name}: {point_id}")
        _check_matching_meta(row, point.metadata(), point_id)
        result[point_id] = row
    if expected:
        raise ValueError(f"Missing configurations in {path.name}")
    return result


def _read_simulation_tables(root, points):
    """Load the model summaries and check that each model has its own rows.

    Returns:
        A dict from point_id to its simulation summary row for all three models.
    """
    summaries = {}
    for model, name in MODEL_FILES.items():
        model_points = [point for point in points if point.model == model]
        summaries.update(_index_model_table(root / "simulation" / f"{name}.csv", model_points))
    return summaries


def check_saved_grid(root, points):
    """Fail early when saved simulations do not match the configured grid."""
    manifest = json.loads((Path(root) / "raw/run_info.json").read_text(encoding="utf-8"))
    if _recorded_scenarios(manifest) != points:
        raise ValueError("Missing configurations or changed parameters. Rerun main.py.")
    _read_simulation_tables(Path(root), points)


def _read_theory_tables(root, points):
    """Read all three analytical tables and match their rows to the saved grid."""
    reference = {}
    for model in MODEL_FILES:
        model_points = [point for point in points if point.model == model]
        reference.update(_index_model_table(root / ANALYTICAL_TABLES[model], model_points))
    return reference


def _verify_theory(reference, points):
    """Recompute analytical values from the saved scenarios, including D/M/c sigma."""
    for point in points:
        row = reference[point.point_id]
        expected = analytical_point(point)
        for field in (*config.METRICS, "sigma") if point.model == "constant" else config.METRICS:
            try:
                matches = math.isclose(float(row[field]), expected[field], rel_tol=1e-9, abs_tol=1e-16)
            except (KeyError, TypeError, ValueError):
                matches = False
            if not matches:
                raise ValueError(f"analytical mismatch: {ANALYTICAL_TABLES[point.model]} / "
                                 f"{point.point_id} / {field}")


def _comparison_rows(root, experiment, points, reference=None):
    """Gather the three theories, means and confidence intervals for each metric."""
    if reference is None:
        reference = _read_theory_tables(root, points)
    simulated = _read_simulation_tables(root, points)
    rows = []
    for group in _scenario_groups(experiment, points):
        base = group["poisson"]
        for metric in config.METRICS:
            row = {
                "experiment": experiment, "rho": base.rho, "servers": base.servers,
                "lambda_per_minute": base.lambda_per_minute, "mu_per_minute": base.mu_per_minute,
                "metric": metric,
            }
            for model, point in group.items():
                row[PREFIX[model] + "theory"] = reference[point.point_id][metric]
                for stat, suffix in STAT_SUFFIXES.items():
                    row[f"{model}_{stat}"] = simulated[point.point_id][metric + suffix]
            if metric in config.PRIMARY_METRICS:
                row.update(_comparison(row))
            rows.append({key: str(value) for key, value in row.items()})
    return rows


def read_experiment(root, experiment, *, points=None):
    """Return one experiment as rows that match each model with its theory.

    Args:
        root: result directory.
        experiment: the traffic-intensity or server-count experiment identifier.
        points: the grid to read; by default the grid recorded in run_info.json.
    """
    root = Path(root)
    if points is None:
        # Use the saved grid when plotting a past run with different settings.
        manifest_path = root / "raw/run_info.json"
        if manifest_path.is_file():
            points = _recorded_scenarios(json.loads(manifest_path.read_text(encoding="utf-8")))
        else:
            points = experiments.scenarios()
    return _comparison_rows(root, experiment, points)


# Retain the original entry point for imports from earlier versions.
read_sweep = read_experiment


def _same_number(stored, expected, label):
    """Check a stored number against a recomputed value within rounding error."""
    if not math.isfinite(float(stored)) or not math.isclose(
            float(stored), expected, rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError(f"raw/summary mismatch: {label}")


def _verify_replications_match(runs, summaries):
    """Recompute summary statistics and check each run's conservation counts.

    For every configuration it checks, in order: the replication indices and seeds,
    the simulator version and settings, the packet and request counts, request
    conservation A - D = N_end - N_start (report equation (3.4)), the internal
    consistency of the metrics, and finally that mean/std/SE/CI match the summary.

    Args:
        runs: rows of raw/replications.csv.
        summaries: dict from point_id to its simulation summary row.

    Raises:
        ValueError: at the first check that fails.
    """
    grouped = defaultdict(list)
    for run in runs:
        grouped[run["point_id"]].append(run)
    if grouped.keys() != summaries.keys():
        raise ValueError("raw/summary point IDs differ; rerun simulation")
    for point_id, summary in summaries.items():
        group = grouped[point_id]
        n = int(summary["replications"])
        if len(group) != n or sorted(int(r["replication"]) for r in group) != list(range(n)):
            raise ValueError(f"duplicate/missing replication: {point_id}")
        if len({r["seed"] for r in group}) != n:
            raise ValueError(f"duplicate seed: {point_id}")
        typed = []  # the runs converted back to numbers for summarize_replications
        for r in group:
            if (r.get("engine") != "ns-3" or r.get("ns3_version") != NS3_VERSION or
                    summary.get("engine") != "ns-3" or summary.get("ns3_version") != NS3_VERSION):
                raise ValueError(f"expected ns-3 results: {point_id}; rerun simulation")
            _check_matching_meta(r, summary, point_id)
            for key in ("base_seed", "warmup_arrivals", "measurement_arrivals"):
                _same_number(r[key], int(summary[key]), f"{point_id}/{key}")
            seed = make_seed(point_id, int(r["replication"]), int(r["base_seed"]))
            if int(r["seed"]) != seed:
                raise ValueError(f"wrong seed: {point_id}")
            # Every generated packet must be sent, received and, for the cohort, completed.
            arrivals, warmup = int(r["arrivals"]), int(r["warmup_arrivals"])
            if (arrivals != int(r["measurement_arrivals"]) or
                    int(r["generated_arrivals"]) != arrivals + warmup or
                    int(r["cohort_completed"]) != arrivals or
                    int(r["network_sent"]) != arrivals + warmup or
                    int(r["network_received"]) != arrivals + warmup):
                raise ValueError(f"wrong arrival/cohort counts: {point_id}")
            # Request conservation over the measurement window.
            flow = arrivals - int(r["departures_in_window"]) - (
                int(r["number_at_end"]) - int(r["number_at_start"]))
            if flow != 0 or int(r["flow_residual"]) != 0:
                raise ValueError(f"request conservation failed: {point_id}")
            duration = float(r["measurement_s"])
            if duration <= 0:
                raise ValueError(f"Invalid measurement duration: {point_id}")
            rate = int(r["departures_in_window"]) / duration
            _same_number(r["throughput_rps"], rate, f"{point_id}/throughput_rps")
            _same_number(r["throughput_mbps"], experiments.throughput_mbps(rate), f"{point_id}/throughput_mbps")
            if r["service_model"] == "deterministic":
                service = 60 / float(r["mu_per_minute"])
                if not math.isclose(float(r["avg_service_s"]), service, abs_tol=1e-9):
                    raise ValueError(f"Expected fixed service time: {point_id}")
            # P(wait) = waited/arrivals, N = Nq + c U and T = Tq + S.
            _same_number(r["wait_prob"], int(r["waited_arrivals"]) / arrivals, point_id)
            _same_number(float(r["avg_queue"]) + int(r["servers"]) * float(r["utilization"]),
                         float(r["avg_system"]), f"{point_id}/occupancy")
            _same_number(float(r["avg_wait_s"]) + float(r["avg_service_s"]),
                         float(r["avg_response_s"]), f"{point_id}/response")
            typed.append({**r, **{k: float(r[k]) for k in config.METRICS + ("warmup_s", "measurement_s")},
                          **{k: int(r[k]) for k in ("base_seed", "warmup_arrivals", "measurement_arrivals", "arrivals", "waited_arrivals")}})
        point = experiments.Scenario(point_id, summary["experiment"], int(summary["servers"]),
                             float(summary["lambda_per_minute"]), float(summary["mu_per_minute"]),
                             summary["arrival_model"], summary["service_model"])
        # The saved statistics must equal a fresh computation from the raw runs.
        recomputed = summarize_replications(point, typed)
        for key, expected in recomputed.items():
            if isinstance(expected, (int, float)):
                _same_number(summary[key], expected, f"{point_id}/{key}")


def _waited_arrivals(simulated):
    """Map (experiment, c, lambda, model) to the waiting requests summed over all runs."""
    return {(s["experiment"], int(s["servers"]), round(float(s["lambda_per_minute"]), 9), s["model"]):
            int(s["total_waited_arrivals"]) for s in simulated}


def _waits(waited, row, model):
    """Return the summed waiting requests of one model at the configuration of a comparison row."""
    return waited[(row["experiment"], int(row["servers"]), round(float(row["lambda_per_minute"]), 9), model)]


def _validation_result(runs, simulated, rows, waited):
    """Count the checks and average the relative errors written to run_info.json.

    Relative errors are averaged twice per model and metric: over all points, and
    over points with at least MIN_WAITS_FOR_RELATIVE_ERROR waiting requests, where
    the estimate of a near-zero theory value is not dominated by a few waits.

    Returns:
        The dict stored under "validation" in run_info.json.
    """
    result = {
        "engine": "ns-3", "ns3_version": NS3_VERSION,
        "points": len(simulated), "replication_runs": len(runs),
        "measured_arrivals_per_run": sorted({int(r["arrivals"]) for r in runs}),
        "replications_per_point": sorted({int(r["replications"]) for r in simulated}),
        "total_measured_arrivals": sum(int(r["arrivals"]) for r in runs),
        "total_generated_arrivals": sum(int(r["generated_arrivals"]) for r in runs),
        "total_network_sent": sum(int(r["network_sent"]) for r in runs),
        "total_network_received": sum(int(r["network_received"]) for r in runs),
        "max_network_delay_s": max(float(r["max_network_delay_s"]) for r in runs),
        "arrival_comparisons": len(rows),
        "max_flow_residual": max(abs(int(r["flow_residual"])) for r in runs),
        "zero_wait_observed_points": [r["point_id"] for r in simulated if int(r["total_waited_arrivals"]) == 0],
        "min_waits_for_relative_error": MIN_WAITS_FOR_RELATIVE_ERROR,
        "low_wait_points": sorted(r["point_id"] for r in simulated
                                  if int(r["total_waited_arrivals"]) < MIN_WAITS_FOR_RELATIVE_ERROR),
        "mean_relative_error_pct_min_waits": {model: {} for model in MODEL_FILES},
    }
    for model, name in MODEL_FILES.items():
        prefix = PREFIX[model]
        key = name.lower()
        result[f"{key}_theory_comparisons"] = len(rows)
        result[f"{key}_theory_in_ci95"] = sum(r[prefix + "theory_in_ci95"] == "True" for r in rows)
        means = {}
        for metric in config.PRIMARY_METRICS:
            group = [r for r in rows if r["metric"] == metric]
            errors = [float(r[prefix + "relative_error_pct"]) for r in group]
            means[metric] = sum(errors) / len(errors)
            kept = [error for error, row in zip(errors, group)
                    if _waits(waited, row, model) >= MIN_WAITS_FOR_RELATIVE_ERROR]
            result["mean_relative_error_pct_min_waits"][model][metric] = sum(kept) / len(kept) if kept else None
        result[f"{key}_mean_relative_error_pct"] = means
    return result


def _percent(value):
    """Format a mean relative error, or a dash when no point qualified."""
    return "—" if value is None else f"{value:.3f}%"


def _write_summary(root, result, simulated, rows, waited):
    """Write the run totals, theoretical checks and matched results in Vietnamese."""
    counts = ", ".join(f"{n:,}" for n in result["measured_arrivals_per_run"])
    reps_by_model = defaultdict(set)
    for row in simulated:
        reps_by_model[row["model"]].add(int(row["replications"]))
    if len(result["replications_per_point"]) == 1:
        replication_note = f"mỗi cấu hình lặp **{result['replications_per_point'][0]} lần**"
    else:
        replication_note = ", ".join(
            f"{config.MODEL_LABELS[model]} **{'/'.join(map(str, sorted(reps_by_model[model])))} lần/cấu hình**"
            for model in MODEL_FILES
        )
    threshold = MIN_WAITS_FOR_RELATIVE_ERROR
    lines = [
        "# So sánh M/M/c/∞, D/M/c/∞ và M/D/c/∞ trên ns-3", "",
        f"ns-3 {NS3_VERSION} chạy **{result['points']} cấu hình**, {replication_note}. "
        f"Mỗi lần đo {counts} yêu cầu sau khởi động.", "",
        f"- Tổng cộng {result['replication_runs']:,} lần chạy và **{result['total_measured_arrivals']:,}** yêu cầu đo.",
        f"- UDP đã gửi {result['total_network_sent']:,} gói và nhận {result['total_network_received']:,} gói, kể cả khởi động.",
        f"- Trễ mạng lớn nhất là {1e6 * result['max_network_delay_s']:.3f} µs. Độ trễ hàng đợi tính từ lúc server nhận gói.",
        "- Đã kiểm tra seed, bảo toàn yêu cầu, thông lượng và các thống kê từ từng lần chạy.", "",
        "## Kiểm chứng lý thuyết", "",
        "- M/M/c dùng Erlang C.",
        "- D/M/c dùng xích Markov tại thời điểm yêu cầu đến (Kulkarni, mục 7.6.2).",
        "- M/D/c dùng xích Markov cách nhau 1/μ giây. Mỗi bước giữ lại max(X − c, 0) yêu cầu và cộng số lượt đến Poisson(λ/μ).",
        "", "Khoảng tin cậy (KTC) Student-t 95% được tính riêng cho từng điểm, dùng các lần chạy độc lập làm mẫu.", "",
        "| Mô hình | Giá trị lý thuyết trong KTC 95% | Số cấu hình có ít nhất " + str(threshold) + " lượt chờ |",
        "|---|---:|---:|",
    ]
    for model, name in MODEL_FILES.items():
        covered = result[name.lower() + "_theory_in_ci95"]
        kept = sum(r["metric"] == "avg_wait_s" and _waits(waited, r, model) >= threshold for r in rows)
        lines.append(f"| {config.MODEL_LABELS[model]} | {covered}/{len(rows)} | {kept}/{len(rows) // len(config.PRIMARY_METRICS)} |")
    lines += ["", "### Sai số tương đối trung bình", "",
              "| Mô hình | Phạm vi | P(chờ) | Nq | Tq | T |", "|---|---|---:|---:|---:|---:|"]
    for model, name in MODEL_FILES.items():
        all_errors = result[name.lower() + "_mean_relative_error_pct"]
        filtered = result["mean_relative_error_pct_min_waits"][model]
        for scope, errors in [("Mọi điểm", all_errors), (f"≥ {threshold} lượt chờ", filtered)]:
            values = " | ".join(_percent(errors[m]) for m in config.PRIMARY_METRICS)
            lines.append(f"| {config.MODEL_LABELS[model]} | {scope} | {values} |")
    if result["low_wait_points"]:
        lines += ["", "Khi có ít lượt chờ, sai số tương đối có thể rất lớn vì giá trị lý thuyết gần 0. "
                  "Các điểm dưới ngưỡng gồm " + ", ".join(result["low_wait_points"]) + "."]
    if result["zero_wait_observed_points"]:
        lines += ["", "KTC [0, 0] do không quan sát được lượt chờ nào tại "
                  + ", ".join(result["zero_wait_observed_points"]) + ". Xác suất chờ thực vẫn có thể dương."]
    lines += _dm1_section(root, rows)
    lines += _md1_section(rows)
    lines += _comparison_section(rows, simulated)
    (root / "summary.md").write_text("\n".join(lines), encoding="utf-8")


def _dm1_section(root, rows):
    """Return the D/M/1 table against Kulkarni's closed form, or nothing when c = 1 is not in the grid.

    With one worker, P(wait) = sigma and Tq = sigma / (mu (1 - sigma)).

    Returns:
        Markdown lines for summary.md (an empty list without c = 1).
    """
    single = sorted((r for r in rows if r["experiment"] == config.TRAFFIC_INTENSITY_EXPERIMENT and int(r["servers"]) == 1),
                    key=lambda r: float(r["rho"]))
    if not single:
        return []
    # sigma of each load, read from the D/M/c theory table.
    sigma = {round(float(row["rho"]), 9): float(row["sigma"]) for row in
             load_rows(root / ANALYTICAL_TABLES["constant"]) if int(row["servers"]) == 1
             and row["experiment"] == config.TRAFFIC_INTENSITY_EXPERIMENT}
    lines = ["", "## Đối chiếu D/M/1 với công thức đóng của Kulkarni", "",
             "Với c = 1, Định lý 7.15–7.17 cho P(chờ) = σ và Tq = σ/(μ(1−σ)). Bảng dùng trung bình mô phỏng và KTC 95%.", "",
             "| ρ | σ = P(chờ) lý thuyết | P(chờ) ns-3 | Tq lý thuyết (s) | Tq ns-3 (s) | KTC 95% Tq (s) |",
             "|---:|---:|---:|---:|---:|---|"]
    for row in single:
        if row["metric"] != "avg_wait_s":
            continue
        prob = next(r for r in single if r["metric"] == "wait_prob" and r["rho"] == row["rho"])
        lines.append(f"| {float(row['rho']):.2f} | {sigma[round(float(row['rho']), 9)]:.6f} "
                     f"| {float(prob['constant_mean']):.6f} | {float(row['constant_theory']):.6f} "
                     f"| {float(row['constant_mean']):.6f} | [{float(row['constant_ci95_low']):.6f}, "
                     f"{float(row['constant_ci95_high']):.6f}] |")
    return lines


def _md1_section(rows):
    """Compare the M/D/c numerical solver at c = 1 with the M/D/1 formula."""
    single = [row for row in rows if row["experiment"] == config.TRAFFIC_INTENSITY_EXPERIMENT
              and int(row["servers"]) == 1 and row["metric"] == "avg_wait_s"]
    if not single:
        return []
    lines = ["", "## Đối chiếu M/D/1 với công thức đóng", "",
             "Với một worker, P(chờ) = ρ và Tq = ρ / [2μ(1−ρ)]. Cột xích Markov dùng cùng thuật toán với c > 1.", "",
             "| ρ | Tq công thức (s) | Tq xích Markov (s) | Tq ns-3 (s) | KTC 95% Tq (s) |",
             "|---:|---:|---:|---:|---|"]
    for row in single:
        rho = float(row["rho"])
        mu = float(row["mu_per_minute"]) / 60
        wait = rho / (2 * mu * (1 - rho))
        lines.append(f"| {rho:.2f} | {wait:.6f} | {float(row['mdc_theory']):.6f} | {float(row['mdc_mean']):.6f} "
                     f"| [{float(row['mdc_ci95_low']):.6f}, {float(row['mdc_ci95_high']):.6f}] |")
    return lines


def _comparison_section(rows, simulated):
    """Show the theoretical and measured waiting times at each matched point."""
    lines = ["", "## Thời gian chờ trung bình Tq (giây)", "",
             "Mỗi ô ghi **lý thuyết / trung bình ns-3**. Các hàng trong một thí nghiệm dùng cùng μ.", "",
             "| Thí nghiệm | ρ | c | M/M/c | D/M/c | M/D/c | KTC 95% M/D/c |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    labels = {
        config.TRAFFIC_INTENSITY_EXPERIMENT: "Cường độ tải",
        config.SERVER_COUNT_EXPERIMENT: "Số server ở tốc độ đến cố định",
    }
    for row in rows:
        if row["metric"] != "avg_wait_s":
            continue
        values = [f"{float(row[prefix + 'theory']):.6g} / {float(row[model + '_mean']):.6g}"
                  for model, prefix in PREFIX.items()]
        interval = f"[{float(row['mdc_ci95_low']):.6g}, {float(row['mdc_ci95_high']):.6g}]"
        lines.append(f"| {labels[row['experiment']]} | {float(row['rho']):.2f} | {row['servers']} | "
                     + " | ".join(values) + f" | {interval} |")
    lines += ["", "## Throughput (Mbps)", "",
              f"Mỗi yêu cầu hoàn tất mang {config.REQUEST_BYTES} byte dữ liệu UDP. "
              "Thông lượng bằng số lượt hoàn tất trong cửa sổ đo nhân số bit mỗi gói, chia cho thời gian đo và 10⁶. "
              "Ở trạng thái ổn định, cả ba mô hình có cùng thông lượng lý thuyết khi λ bằng nhau.", "",
              "| c | Lý thuyết | M/M/c ns-3 | D/M/c ns-3 | M/D/c ns-3 |", "|---:|---:|---:|---:|---:|"]
    workers = [r for r in simulated if r["experiment"] == config.SERVER_COUNT_EXPERIMENT]
    for c in sorted({int(r["servers"]) for r in workers}):
        group = {r["model"]: r for r in workers if int(r["servers"]) == c}
        theory = experiments.throughput_mbps(float(group["poisson"]["lambda_per_minute"]) / 60)
        values = [f"{float(group[model]['throughput_mbps']):.9f}" for model in MODEL_FILES]
        lines.append(f"| {c} | {theory:.9f} | " + " | ".join(values) + " |")
    lines += ["", "[So sánh ba mô hình](figures/compare_models.png) · [Chín chỉ tiêu theo tải](figures/traffic_intensity.png) "
              "· [Chín chỉ tiêu theo số worker](figures/number_of_servers.png) "
              "· [Dữ liệu từng lần chạy](raw/replications.csv)", ""]
    return lines


def run_validation(output_dir=config.OUTPUT_DIR):
    """Recompute theory and simulation statistics before writing validation results.

    Args:
        output_dir: result directory of a finished simulation.

    Returns:
        The validation dict (also stored in run_info.json).

    Raises:
        ValueError: if a saved value disagrees with the solvers or the raw runs.
    """
    root = experiments.ensure_dirs(output_dir)
    manifest_path = root / "raw/run_info.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # 1. Load the grid and tables of the saved run, and check them against the manifest.
    points = _recorded_scenarios(manifest)
    reference = _read_theory_tables(root, points)
    _verify_theory(reference, points)
    summaries = _read_simulation_tables(root, points)
    for point_id, summary in summaries.items():
        for key in POINT_TOTALS:
            _same_number(summary[key], manifest["point_totals"][point_id][key], f"{point_id}/{key}")
    # 2. Recheck every summary against the raw per-run rows.
    runs = load_rows(root / "raw/replications.csv")
    _verify_replications_match(runs, summaries)

    # 3. Compare with theory, then save the results.
    simulated = list(summaries.values())
    rows = [r for name in config.EXPERIMENTS
            for r in _comparison_rows(root, name, points, reference)
            if r["metric"] in config.PRIMARY_METRICS]
    waited = _waited_arrivals(simulated)
    result = _validation_result(runs, simulated, rows, waited)
    manifest["validation"] = result
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _write_summary(root, result, simulated, rows, waited)
    print(f"Measured {result['total_measured_arrivals']:,} arrivals in {len(runs)} ns-3 runs; "
          f"theory inside 95% CIs: M/M/c {result['mmc_theory_in_ci95']}/{len(rows)}, "
          f"D/M/c {result['dmc_theory_in_ci95']}/{len(rows)}, "
          f"M/D/c {result['mdc_theory_in_ci95']}/{len(rows)}.", flush=True)
    return result
