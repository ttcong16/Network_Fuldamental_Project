"""Save model tables and validate their measurements against the raw runs."""

from collections import defaultdict
import json
import math
from pathlib import Path

from config import ANALYTICAL_TABLES, MIN_WAITS_FOR_RELATIVE_ERROR, MODEL_FILES, THEORY_LABELS

from . import experiment as cfg
from .build import NS3_VERSION
from .experiment import load_rows, make_seed, save_rows, summarize_replications

# Study one metric at a time, with both sources side by side.
STAT_SUFFIXES = {"mean": "", "ci95_low": "_ci95_low", "ci95_high": "_ci95_high",
                 "std": "_std", "se": "_se"}
POINT_TOTALS = ("total_measured_arrivals", "total_waited_arrivals", "warmup_s_mean", "measurement_s_mean")
COMPARISON_COLUMNS = ("absolute_error", "relative_error_pct", "theory_in_ci95",
                      "constant_absolute_error", "constant_relative_error_pct", "constant_theory_in_ci95",
                      "constant_minus_poisson", "reduction_pct")
SIMULATION_COLUMNS = (
    *cfg.META_COLUMNS, "engine", "ns3_version", "replications", "base_seed", "warmup_arrivals",
    "measurement_arrivals",
    *(metric + suffix for metric in cfg.METRICS for suffix in STAT_SUFFIXES.values()),
    *POINT_TOTALS,
)


def _check_matching_meta(row, other, key, columns=cfg.META_COLUMNS):
    """Check that two result rows describe the same configuration."""
    for col in columns:
        equal = (row[col] == other[col]) if col in ("point_id", "experiment", "arrival_model") else (
            abs(float(row[col]) - float(other[col])) <= 1e-10
        )
        if not equal:
            raise ValueError(f"configuration mismatch at {key}: {col}; rerun both steps")


def _recorded_scenarios(manifest):
    """Restore the grid used to generate a saved set of results."""
    return [
        cfg.Scenario(row["point_id"], row["experiment"], row["servers"],
                     row["lambda_per_minute"], row["mu_per_minute"], row["arrival_model"])
        for row in manifest["scenarios"]
    ]


def _scenario_pairs(experiment, points):
    """Pair Poisson and deterministic points with the same lambda, mu and c."""
    groups = defaultdict(dict)
    for point in points:
        if point.experiment == experiment:
            key = (point.servers, point.lambda_per_minute, point.mu_per_minute)
            groups[key][point.arrival_model] = point
    return [(pair["poisson"], pair["constant"]) for pair in groups.values()]


def _model_check(row, model, theory):
    """Compare one simulated source with its own theoretical value."""
    mean = float(row[f"{model}_mean"])
    error = abs(mean - theory)
    return error, 100 * error / theory if theory else 0, (
        float(row[f"{model}_ci95_low"]) <= theory <= float(row[f"{model}_ci95_high"]))


def _comparison(row):
    """Erlang C checks M/M/c; the arrival-epoch chain checks D/M/c at the same rates."""
    poisson = float(row["poisson_mean"])
    constant = float(row["constant_mean"])
    result = dict(zip(("absolute_error", "relative_error_pct", "theory_in_ci95"),
                      _model_check(row, "poisson", float(row["theory"]))))
    if "constant_theory" in row:  # absent only in files written before the D/M/c theory
        result.update(zip(("constant_absolute_error", "constant_relative_error_pct", "constant_theory_in_ci95"),
                          _model_check(row, "constant", float(row["constant_theory"]))))
    result.update({
        "constant_minus_poisson": constant - poisson,
        "reduction_pct": 100 * (poisson - constant) / poisson if poisson > 0 else "",
    })
    return result


def write_model_tables(root, theory, summaries=None):
    """Write one file per model and method, with one row per configuration."""
    theory = list(theory)
    for model in MODEL_FILES:
        save_rows(root / ANALYTICAL_TABLES[model], [row for row in theory if row["arrival_model"] == model])
    if summaries is not None:
        summaries = list(summaries)
        for model, name in MODEL_FILES.items():
            rows = [{key: row[key] for key in SIMULATION_COLUMNS}
                    for row in summaries if row["arrival_model"] == model]
            save_rows(root / "simulation" / f"{name}.csv", rows)


def _index_model_table(path, points):
    """Match all CSV rows to the expected scenario IDs and parameters."""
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
    """Load both model summaries and check that each model has its own rows."""
    summaries = {}
    for model, name in MODEL_FILES.items():
        model_points = [point for point in points if point.arrival_model == model]
        summaries.update(_index_model_table(root / "simulation" / f"{name}.csv", model_points))
    return summaries


def check_saved_grid(root, points):
    """Fail early when saved simulations do not match the configured grid."""
    _read_simulation_tables(Path(root), points)


def _comparison_rows(root, experiment, points):
    """Build the plotting and reporting view from the separate model tables."""
    reference = {}
    for model in MODEL_FILES:
        model_points = [point for point in points if point.arrival_model == model]
        reference.update(_index_model_table(root / ANALYTICAL_TABLES[model], model_points))
    simulated = _read_simulation_tables(root, points)
    rows = []
    for poisson, constant in _scenario_pairs(experiment, points):
        for metric in cfg.METRICS:
            row = {
                "experiment": experiment, "rho": poisson.rho, "servers": poisson.servers,
                "lambda_per_minute": poisson.lambda_per_minute, "mu_per_minute": poisson.mu_per_minute,
                "metric": metric, "theory": reference[poisson.point_id][metric],
                "constant_theory": reference[constant.point_id][metric],
            }
            for stat, suffix in STAT_SUFFIXES.items():
                for point in (poisson, constant):
                    row[f"{point.arrival_model}_{stat}"] = simulated[point.point_id][metric + suffix]
            comparison = _comparison(row) if metric in cfg.PRIMARY_METRICS else dict.fromkeys(COMPARISON_COLUMNS, "")
            row.update(comparison)
            rows.append({key: str(value) for key, value in row.items()})
    return rows


def read_sweep(root, experiment, *, points=None):
    """Return the plotting view, including support for the old sweep files."""
    root = Path(root)
    if points is None:
        # Use the saved grid when plotting a past run with different settings.
        manifest_path = root / "raw/run_info.json"
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            points = _recorded_scenarios(manifest)
        else:
            points = cfg.scenarios()
    if (root / ANALYTICAL_TABLES["poisson"]).exists():
        return _comparison_rows(root, experiment, points)

    rows = load_rows(root / f"{experiment}.csv")
    expected = {(p.servers, p.lambda_per_minute, p.mu_per_minute, metric): p
                for p, _ in _scenario_pairs(experiment, points) for metric in cfg.METRICS}
    for row in rows:
        key = (int(row["servers"]), float(row["lambda_per_minute"]), float(row["mu_per_minute"]), row["metric"])
        point = expected.pop(key, None)
        if point is None or row["experiment"] != experiment or not math.isclose(float(row["rho"]), point.rho):
            raise ValueError(f"Duplicate or unexpected result in {experiment}: {key}")
        if "poisson_mean" not in row:
            raise ValueError(f"{experiment} contains theory only. Run the simulation first.")
        if row["metric"] in cfg.PRIMARY_METRICS:
            for column, value in _comparison(row).items():
                if row[column] != str(value):
                    raise ValueError(f"Comparison mismatch in {experiment}: {key}/{column}")
    if expected:
        raise ValueError(f"Missing results in {experiment}")
    return rows


def read_summaries(tables, manifest):
    """Reconstruct the per-source summaries for the independent raw-data checks."""
    settings = manifest["settings"]
    points = _recorded_scenarios(manifest)
    summaries = {}
    for experiment, rows in tables.items():
        by_point = defaultdict(list)
        for row in rows:
            key = (int(row["servers"]), float(row["lambda_per_minute"]), float(row["mu_per_minute"]))
            by_point[key].append(row)
        for pair in _scenario_pairs(experiment, points):
            for point in pair:
                summary = {
                    **point.metadata(), "engine": manifest["engine"], "ns3_version": manifest["ns3_version"],
                    "replications": settings["replications"], "base_seed": settings["seed"],
                    "warmup_arrivals": settings["warmup_arrivals"],
                    "measurement_arrivals": settings["measurement_arrivals"],
                    **manifest["point_totals"][point.point_id],
                }
                key = (point.servers, point.lambda_per_minute, point.mu_per_minute)
                for row in by_point[key]:
                    for stat, suffix in STAT_SUFFIXES.items():
                        summary[row["metric"] + suffix] = float(row[f"{point.arrival_model}_{stat}"])
                summaries[point.point_id] = summary
    return summaries


def _same_number(stored, expected, label):
    """Check a stored number against a recomputed value within rounding error."""
    if not math.isfinite(float(stored)) or not math.isclose(
            float(stored), expected, rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError(f"raw/summary mismatch: {label}")


def _verify_replications_match(runs, summaries):
    """Recompute summary statistics and check each run's conservation counts."""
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
        typed = []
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
            arrivals, warmup = int(r["arrivals"]), int(r["warmup_arrivals"])
            if (arrivals != int(r["measurement_arrivals"]) or
                    int(r["generated_arrivals"]) != arrivals + warmup or
                    int(r["cohort_completed"]) != arrivals or
                    int(r["network_sent"]) != arrivals + warmup or
                    int(r["network_received"]) != arrivals + warmup):
                raise ValueError(f"wrong arrival/cohort counts: {point_id}")
            flow = arrivals - int(r["departures_in_window"]) - (
                int(r["number_at_end"]) - int(r["number_at_start"]))
            if flow != 0 or int(r["flow_residual"]) != 0:
                raise ValueError(f"request conservation failed: {point_id}")
            _same_number(r["wait_prob"], int(r["waited_arrivals"]) / arrivals, point_id)
            _same_number(float(r["avg_queue"]) + int(r["servers"]) * float(r["utilization"]),
                         float(r["avg_system"]), f"{point_id}/occupancy")
            _same_number(float(r["avg_wait_s"]) + float(r["avg_service_s"]),
                         float(r["avg_response_s"]), f"{point_id}/response")
            typed.append({**r, **{k: float(r[k]) for k in cfg.METRICS + ("warmup_s", "measurement_s")},
                          **{k: int(r[k]) for k in ("base_seed", "warmup_arrivals", "measurement_arrivals", "arrivals", "waited_arrivals")}})
        point = cfg.Scenario(point_id, summary["experiment"], int(summary["servers"]),
                             float(summary["lambda_per_minute"]), float(summary["mu_per_minute"]),
                             summary["arrival_model"])
        recomputed = summarize_replications(point, typed)
        for key, expected in recomputed.items():
            if isinstance(expected, (int, float)):
                _same_number(summary[key], expected, f"{point_id}/{key}")


def run_validation(output_dir=cfg.OUTPUT_DIR):
    """Validate the saved experiment and write its report and manifest checks."""
    root = cfg.ensure_dirs(output_dir)
    manifest_path = root / "raw/run_info.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    points = _recorded_scenarios(manifest)
    tables = {name: read_sweep(root, name, points=points) for name in cfg.EXPERIMENTS}
    model_format = (root / ANALYTICAL_TABLES["poisson"]).exists()
    if model_format:
        summaries = _read_simulation_tables(root, points)
        for point_id, summary in summaries.items():
            for key in POINT_TOTALS:
                _same_number(summary[key], manifest["point_totals"][point_id][key], f"{point_id}/{key}")
    else:
        summaries = read_summaries(tables, manifest)
    runs = load_rows(root / "raw/replications.csv")
    _verify_replications_match(runs, summaries)
    all_simulated = list(summaries.values())
    rows = [r for table in tables.values() for r in table if r["metric"] in cfg.PRIMARY_METRICS]
    if any("constant_theory" not in r for r in rows):
        raise ValueError("saved results predate the D/M/c theory; run python main.py --only analytical")
    # Waiting requests observed by each model at each configuration, summed over runs.
    waited = {(s["experiment"], int(s["servers"]), round(float(s["lambda_per_minute"]), 9), s["arrival_model"]):
              int(s["total_waited_arrivals"]) for s in all_simulated}
    waits = lambda row, model: waited[(row["experiment"], int(row["servers"]),
                                       round(float(row["lambda_per_minute"]), 9), model)]
    prefix = {"poisson": "", "constant": "constant_"}
    result = {
        "engine": "ns-3", "ns3_version": NS3_VERSION,
        "points": len(summaries), "replication_runs": len(runs),
        "measured_arrivals_per_run": sorted({int(r["arrivals"]) for r in runs}),
        "replications_per_point": sorted({int(r["replications"]) for r in all_simulated}),
        "total_measured_arrivals": sum(int(r["arrivals"]) for r in runs),
        "total_generated_arrivals": sum(int(r["generated_arrivals"]) for r in runs),
        "total_network_sent": sum(int(r["network_sent"]) for r in runs),
        "total_network_received": sum(int(r["network_received"]) for r in runs),
        "max_network_delay_s": max(float(r["max_network_delay_s"]) for r in runs),
        "mmc_theory_comparisons": len(rows),
        "mmc_theory_in_ci95": sum(r["theory_in_ci95"] == "True" for r in rows),
        "dmc_theory_comparisons": len(rows),
        "dmc_theory_in_ci95": sum(r["constant_theory_in_ci95"] == "True" for r in rows),
        "arrival_comparisons": len(rows),
        "max_flow_residual": max(abs(int(r["flow_residual"])) for r in runs),
        "zero_wait_observed_points": [r["point_id"] for r in all_simulated if int(r["total_waited_arrivals"]) == 0],
        "min_waits_for_relative_error": MIN_WAITS_FOR_RELATIVE_ERROR,
        "low_wait_points": sorted(r["point_id"] for r in all_simulated
                                  if int(r["total_waited_arrivals"]) < MIN_WAITS_FOR_RELATIVE_ERROR),
        "mmc_mean_relative_error_pct": {}, "dmc_mean_relative_error_pct": {},
        "mean_relative_error_pct_min_waits": {model: {} for model in MODEL_FILES},
    }
    for metric in cfg.PRIMARY_METRICS:
        group = [r for r in rows if r["metric"] == metric]
        for model, key in (("poisson", "mmc_mean_relative_error_pct"), ("constant", "dmc_mean_relative_error_pct")):
            errors = [float(r[prefix[model] + "relative_error_pct"]) for r in group]
            result[key][metric] = sum(errors) / len(errors)
            kept = [float(r[prefix[model] + "relative_error_pct"]) for r in group
                    if waits(r, model) >= MIN_WAITS_FOR_RELATIVE_ERROR]
            result["mean_relative_error_pct_min_waits"][model][metric] = sum(kept) / len(kept) if kept else None
    manifest["validation"] = result
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    counts = ", ".join(f"{n:,}" for n in result["measured_arrivals_per_run"])
    reps = result["replications_per_point"][0]
    kept_points = {model: sum(1 for r in rows if r["metric"] == "avg_wait_s"
                              and waits(r, model) >= MIN_WAITS_FOR_RELATIVE_ERROR) for model in MODEL_FILES}
    pairs = len(rows) // len(cfg.PRIMARY_METRICS)
    pct = lambda value: "—" if value is None else f"{value:.3f}%"
    lines = ["# Kết quả M/M/c/∞ và D/M/c/∞ trên ns-3", "",
             f"- ns-3 {NS3_VERSION}: **{len(summaries)} cấu hình**, **{len(runs)} lần chạy**.",
             f"- Đúng **{counts} yêu cầu được đo/lần chạy** sau warmup.",
             f"- Tổng được đo: **{result['total_measured_arrivals']:,}**; kể cả khởi động: **{result['total_generated_arrivals']:,}**.",
             f"- UDP gửi/nhận: **{result['total_network_sent']:,}/{result['total_network_received']:,}**.",
             f"- Trễ mạng lớn nhất: **{1e6 * result['max_network_delay_s']:.3f} µs**.",
             "- Bảo toàn yêu cầu, hoàn tất đủ mẫu, seed và tổng hợp mean/std/SE/CI từ dữ liệu gốc: đạt.",
             "", "## Kiểm chứng hai mô hình bằng lý thuyết", "",
             "- **M/M/c**: Erlang C (Chương 3, slide 44–50).",
             "- **D/M/c**: xích Markov nhúng tại các thời điểm đến của hàng GI/M/c (Kulkarni, mục 7.6.2). "
             "Giữa hai lượt đến, hệ chỉ có rời đi với tốc độ min(n, c)μ. σ là nghiệm trong (0, 1) của σ = e^{−(1−σ)/ρ}.",
             "",
             "| | M/M/c | D/M/c |", "|---|---:|---:|",
             f"| Giá trị lý thuyết nằm trong KTC 95% từng điểm | {result['mmc_theory_in_ci95']}/{len(rows)} "
             f"| {result['dmc_theory_in_ci95']}/{len(rows)} |",
             f"| Cấu hình có ≥ {MIN_WAITS_FOR_RELATIVE_ERROR} lượt chờ trong {reps} lần chạy "
             f"| {kept_points['poisson']}/{pairs} | {kept_points['constant']}/{pairs} |",
             "", "Sai số tương đối trung bình giữa trung bình mô phỏng và lý thuyết:", "",
             f"| Chỉ tiêu | M/M/c, mọi điểm | M/M/c, ≥ {MIN_WAITS_FOR_RELATIVE_ERROR} lượt chờ "
             f"| D/M/c, mọi điểm | D/M/c, ≥ {MIN_WAITS_FOR_RELATIVE_ERROR} lượt chờ |",
             "|---|---:|---:|---:|---:|"]
    labels = ("Xác suất chờ", "Số yêu cầu chờ", "Thời gian chờ", "Thời gian trong hệ thống")
    by_model = result["mean_relative_error_pct_min_waits"]
    for metric, label in zip(cfg.PRIMARY_METRICS, labels):
        lines.append(f"| {label} | {pct(result['mmc_mean_relative_error_pct'][metric])} "
                     f"| {pct(by_model['poisson'][metric])} | {pct(result['dmc_mean_relative_error_pct'][metric])} "
                     f"| {pct(by_model['constant'][metric])} |")
    lines += ["", f"Điểm có < {MIN_WAITS_FOR_RELATIVE_ERROR} lượt chờ: "
              + (", ".join(f"`{p}`" for p in result["low_wait_points"]) or "không có") + ". "
              "Ở đó lý thuyết gần 0 nên một vài lượt chờ đã làm sai số tương đối rất lớn."]
    if result["zero_wait_observed_points"]:
        lines.append("Điểm không quan sát được lượt chờ nào có KTC suy biến [0, 0], nên không thể chứa giá trị lý thuyết dương: "
                     + ", ".join(f"`{p}`" for p in result["zero_wait_observed_points"]) + ".")

    single = sorted((r for r in rows if r["experiment"] == "load_sweep" and int(r["servers"]) == 1),
                    key=lambda r: float(r["rho"]))
    if single:
        sigma = {round(float(row["rho"]), 9): float(row["sigma"]) for row in
                 load_rows(root / ANALYTICAL_TABLES["constant"]) if int(row["servers"]) == 1
                 and row["experiment"] == "load_sweep"}
        lines += ["", "## Đối chiếu D/M/1 với công thức đóng của Kulkarni", "",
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

    lines += ["", "## So sánh hai nguồn ở cùng λ, μ, c", "",
              "| Thí nghiệm | ρ | c | Tq M/M/c ns-3 (s) | Tq D/M/c ns-3 (s) | Tq D/M/c lý thuyết (s) "
              "| Giảm theo mô phỏng | Giảm theo lý thuyết |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in rows:
        if row["metric"] == "avg_wait_s":
            reduction = f"{float(row['reduction_pct']):.2f}%" if row["reduction_pct"] != "" else "—"
            theory = 100 * (1 - float(row["constant_theory"]) / float(row["theory"]))
            lines.append(f"| {row['experiment']} | {float(row['rho']):.2f} | {row['servers']} | "
                         f"{float(row['poisson_mean']):.6f} | {float(row['constant_mean']):.6f} | "
                         f"{float(row['constant_theory']):.6f} | {reduction} | {theory:.2f}% |")
    least = min((r for r in all_simulated if r["arrival_model"] == "constant"),
                key=lambda r: int(r["total_waited_arrivals"]))
    lines += ["", f"Điểm D/M/c ít lượt chờ nhất: **{least['point_id']}**, quan sát "
              f"**{int(least['total_waited_arrivals']):,}/{int(least['total_measured_arrivals']):,}** yêu cầu phải chờ. "
              "Khi số lượt chờ rất ít, ước lượng độ trễ/xác suất chờ và CI kém chắc chắn; dùng cột lý thuyết để đọc mức giảm ở các điểm này."]
    lines += ["", "## Cách diễn giải", "",
              "- CI Student-t 95% dùng các lần chạy độc lập làm mẫu; đây là CI từng điểm, không phải bảo đảm đồng thời cho mọi điểm.",
              "- Cột “Giảm theo mô phỏng” so sánh trung bình mẫu; cột “Giảm theo lý thuyết” so Erlang C với lý thuyết D/M/c.",
              "- Ở tải thấp, rất ít hoặc không quan sát được yêu cầu chờ trong D/M/c; trung bình/CI bằng 0 không chứng minh xác suất chờ thực sự bằng 0.",
              "- Các độ trễ được đo từ lúc ứng dụng server nhận gói, không cộng độ trễ mạng. Trung bình số yêu cầu chờ được tích phân theo thời gian, không suy ra từ công thức Little.",
              "- Số yêu cầu trong hệ thống của D/M/c không còn là quá trình sinh–tử Markov như M/M/c, nhưng số yêu cầu mà mỗi lượt đến nhìn thấy là một xích Markov rời rạc (Kulkarni, Định lý 7.14). Lý thuyết D/M/c dựa trên xích này.",
              "",
              f"Xem [lý thuyết M/M/c]({ANALYTICAL_TABLES['poisson'].as_posix()}), "
              f"[lý thuyết D/M/c]({ANALYTICAL_TABLES['constant'].as_posix()}), "
              f"[mô phỏng M/M/c](simulation/{MODEL_FILES['poisson']}.csv), "
              f"[mô phỏng D/M/c](simulation/{MODEL_FILES['constant']}.csv) "
              "và [từng lần chạy](raw/replications.csv).", ""]
    (root / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Measured {result['total_measured_arrivals']:,} arrivals in {len(runs)} ns-3 runs; "
          f"theory inside 95% CIs: M/M/c {result['mmc_theory_in_ci95']}/{len(rows)}, "
          f"D/M/c {result['dmc_theory_in_ci95']}/{len(rows)}.", flush=True)
    return result
