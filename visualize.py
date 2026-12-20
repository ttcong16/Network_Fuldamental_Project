"""Plot saved measurements or run a short, separate NetAnim demonstration."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

import config
from lab import experiment as sweep
from lab.build import NETANIM_DIR, QT_DIR
from lab.experiment import simulate_once
from lab.report import read_sweep

# Each panel: (metric column, y-axis label, panel title, scale factor for display).
PANELS = (
    ("wait_prob", "Probability of waiting (%)", "Requests that must wait", 100.0),
    ("avg_queue", "Requests in queue", "Average queue length", 1.0),
    ("avg_wait_s", "Waiting time (s)", "Average waiting time", 1.0),
    ("avg_response_s", "Time in system (s)", "Waiting + service time", 1.0),
)
# The other four metrics, shown only in worker_sweep.png.
EXTRA_PANELS = (
    ("avg_system", "Requests in system", "Total occupancy", 1.0),
    ("utilization", "Utilization (%)", "Worker utilization", 100.0),
    ("throughput_rps", "Requests/s", "Completion throughput", 1.0),
    ("avg_service_s", "Service time (s)", "Average service time", 1.0),
)
BLUE, ORANGE, GREEN, INK = "#2563eb", "#d85b21", "#14866d", "#18283c"
# Column that holds each model's theoretical value in a comparison row.
THEORY_COLUMNS = {"poisson": "theory", "constant": "constant_theory"}


def save_figure(fig, path):
    """Save a PNG in the result directory and release the Matplotlib figure.

    Returns:
        The path that was written.
    """
    import matplotlib.pyplot as plt

    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)
    print(f"Saved figure: {path}", flush=True)
    return path


def plot_load_matrix(rows, settings, path):
    """Compare waiting over a grid of offered loads and worker counts.

    Draws compare_models.png: four heat maps with rows c and columns rho. Top: mean
    waiting time of each source. Bottom: Poisson minus constant, in seconds and in
    percentage points of P(wait).

    Args:
        rows: load-sweep comparison rows from read_sweep.
        settings: the "settings" entry of run_info.json (for the caption).
        path: output PNG path.
    """
    import matplotlib.pyplot as plt
    from matplotlib.colors import PowerNorm, TwoSlopeNorm
    import numpy as np

    # Arrange the rows as matrices: one row per c, one column per rho.
    workers = sorted({int(row["servers"]) for row in rows})
    loads = sorted({round(float(row["rho"]), 10) for row in rows})
    results = {(row["metric"], int(row["servers"]), round(float(row["rho"]), 10)): row for row in rows}
    waiting = [[results["avg_wait_s", c, rho] for rho in loads] for c in workers]
    probability = [[results["wait_prob", c, rho] for rho in loads] for c in workers]
    poisson = np.array([[float(row["poisson_mean"]) for row in group] for group in waiting])
    constant = np.array([[float(row["constant_mean"]) for row in group] for group in waiting])
    probability_gap = np.array([
        [100 * (float(row["poisson_mean"]) - float(row["constant_mean"])) for row in group]
        for group in probability
    ])
    time_gap = poisson - constant
    # Both waiting-time maps share one color scale so they can be compared directly.
    delay_scale = PowerNorm(gamma=0.55, vmin=0, vmax=max(poisson.max(), constant.max(), 1e-9))
    panels = (
        (poisson, "Poisson arrivals (M/M/c)", "Waiting time (s)", "Blues", delay_scale, ".2f"),
        (constant, "Evenly spaced arrivals (D/M/c)", "Waiting time (s)", "Blues", delay_scale, ".2f"),
        (time_gap, "Mean waiting time saved", "Poisson − even (s)", "PuOr_r", None, ".2f"),
        (probability_gap, "Waiting probability gap", "Poisson − even (percentage points)", "PuOr_r", None, ".1f"),
    )
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 8.9), layout="constrained")
    fig.suptitle("Waiting by offered load and number of workers", fontsize=17, fontweight="bold")
    for ax, (values, title, unit, palette, norm, precision) in zip(axes.flat, panels):
        if norm is None:  # difference maps: diverging scale centered on 0
            bound = max(float(np.abs(values).max()), 1e-9)
            norm = TwoSlopeNorm(vmin=-bound, vcenter=0, vmax=bound)
        heatmap = ax.imshow(values, aspect="auto", cmap=palette, norm=norm)
        # Write each value in its cell, in white on dark cells and dark ink on light ones.
        for (row, column), value in np.ndenumerate(values):
            rgb = heatmap.cmap(norm(value))[:3]
            brightness = sum(weight * channel for weight, channel in zip((.2126, .7152, .0722), rgb))
            ax.text(column, row, format(value, precision), ha="center", va="center",
                    color="white" if brightness < .55 else INK, fontsize=9)
        ax.set_title(title, loc="left", fontweight="bold", pad=9)
        ax.set_xticks(range(len(loads)), labels=[f"{rho:.2f}" for rho in loads])
        ax.set_yticks(range(len(workers)), labels=workers)
        ax.set_xlabel(r"Offered load $\rho=\lambda/(c\mu)$")
        ax.set_ylabel("Workers, c")
        ax.grid(False)
        fig.colorbar(heatmap, ax=ax, shrink=.88, pad=.025, label=unit)
    fig.supxlabel(
        f"Rounded ns-3 sample means over {settings['replications']} runs per model and point. "
        f"{settings['measurement_arrivals']:,} arrivals per run. "
        "A positive gap means less waiting with evenly spaced arrivals.",
        fontsize=9, color="#52647a",
    )
    return save_figure(fig, path)


def plot_experiment(experiment, output_dir=config.OUTPUT_DIR, *, filename=None):
    """Draw the comparison plots for the recorded grid and metrics.

    The load sweep becomes the heat maps of plot_load_matrix. The server sweep
    becomes worker_sweep.png: eight panels, each with both theories as solid lines
    and both ns-3 means with 95% CIs as markers.

    Args:
        experiment: "load_sweep" or "server_sweep".
        output_dir: result directory with saved tables and run_info.json.
        filename: PNG name in figures/ (default: "<experiment>.png").
    """
    import matplotlib
    matplotlib.use("Agg")  # draw to files only; no window is needed
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator
    import numpy as np

    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": "#c9d2de", "axes.labelcolor": INK,
        "text.color": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.grid": True, "grid.alpha": 0.5, "grid.color": "#dce3ed",
        "axes.axisbelow": True,
    })
    root = Path(output_dir)
    rows = read_sweep(root, experiment)
    manifest = json.loads((root / "raw/run_info.json").read_text(encoding="utf-8"))
    settings = manifest["settings"]
    path = root / "figures" / (filename or f"{experiment}.png")
    if experiment == "load_sweep":
        return plot_load_matrix(rows, settings, path)

    # Server sweep: x axis = number of workers.
    first = rows[0]
    rows.sort(key=lambda r: int(r["servers"]))
    subtitle = f"Worker sweep | arrivals = {float(first['lambda_per_minute']):g} requests/min"
    subtitle += f" | service = {float(first['mu_per_minute']):g} requests/min/worker"
    panels = PANELS + EXTRA_PANELS
    fig, axes = plt.subplots(2, len(panels) // 2, figsize=(17.8, 8.0))
    fig.suptitle("Two arrival models vs their theory", x=0.065, y=0.975, ha="left", fontsize=17, fontweight="bold")
    fig.text(0.065, 0.925, subtitle, fontsize=10, color="#52647a")
    colors = {"poisson": ORANGE, "constant": GREEN}
    theory_colors = {"poisson": BLUE, "constant": GREEN}
    # Legend entries: one theory line and one ns-3 marker style per model.
    handles = [Line2D([], [], color=theory_colors[model], lw=2, alpha=.55 if model == "constant" else 1,
                      label=f"{config.MODEL_LABELS[model]} theory ({config.THEORY_LABELS[model]})")
               for model in config.ARRIVAL_MODELS]
    markers = {"poisson": "o", "constant": "s"}
    for model in config.ARRIVAL_MODELS:
        handles.append(Line2D([], [], color=colors[model], marker=markers[model],
                              markerfacecolor="white", ls="--", lw=1.2,
                              label=f"{config.MODEL_LABELS[model]} ns-3 + 95% CI"))
    for ax, (metric, ylabel, title, scale) in zip(axes.flat, panels):
        group = [r for r in rows if r["metric"] == metric]
        x = np.array([int(r["servers"]) for r in group])
        # Theory lines first, then simulation means with asymmetric CI error bars.
        for model in config.ARRIVAL_MODELS:
            ax.plot(x, [float(r[THEORY_COLUMNS[model]]) * scale for r in group], color=theory_colors[model],
                    lw=2, alpha=.55 if model == "constant" else 1, marker=".")
        for model in config.ARRIVAL_MODELS:
            y = np.array([float(r[f"{model}_mean"]) * scale for r in group])
            lo = np.array([float(r[f"{model}_ci95_low"]) * scale for r in group])
            hi = np.array([float(r[f"{model}_ci95_high"]) * scale for r in group])
            ax.errorbar(x, y, yerr=np.vstack((y - lo, hi - y)), fmt=markers[model] + "--",
                        color=colors[model], ecolor=colors[model], ms=4.8, capsize=3, lw=1.2,
                        markerfacecolor="white", markeredgewidth=1.4, zorder=3)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        if metric == "wait_prob":  # dotted line at WAIT_PROB_TARGET from config.py
            ax.axhline(100 * config.WAIT_PROB_TARGET, color="#a63a50", lw=1, ls=":")
            ax.text(.98, .97, f"Design target: {config.WAIT_PROB_TARGET:.0%}", transform=ax.transAxes,
                    ha="right", va="top", color="#a63a50", fontsize=9)
        ax.set_title(title, loc="left", fontsize=11, pad=10)
        ax.set_xlabel("Number of workers, c")
        ax.set_ylabel(ylabel)
        ax.set_ylim(0, ax.get_ylim()[1] * 1.07)
        ax.margins(x=.055)
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .043),
               ncol=len(handles), frameon=False, fontsize=9)
    note = (f"{settings['replications']} runs/point; {settings['measurement_arrivals']:,} arrivals/run. "
            "D/M/c theory: arrival-epoch Markov chain of the GI/M/c queue (Kulkarni, Sec. 7.6.2).")
    fig.text(.065, .022, note, fontsize=8.2, color="#52647a")
    fig.tight_layout(rect=(.025, .09, .99, .90), h_pad=2.1, w_pad=2)
    return save_figure(fig, path)


def plot_model_group(root, rows, kind, model):
    """Plot the load sweep by model for theory, simulation or validation.

    Args:
        root: result directory.
        rows: load-sweep comparison rows from read_sweep.
        kind: "analytical" (theory lines), "simulation" (ns-3 points with CIs)
            or "validate" (both on one plot).
        model: "poisson" or "constant".

    Returns:
        Path of figures/<kind>_<MMc|DMc>.png.
    """
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    import numpy as np

    label = config.MODEL_LABELS[model]
    model_file = config.MODEL_FILES[model]
    reference = config.THEORY_LABELS[model]
    subtitle = {
        "analytical": f"{reference} reference",
        "simulation": "ns-3 simulation with 95% confidence intervals",
        "validate": f"{reference} reference and ns-3 validation",
    }[kind]
    workers = sorted({int(row["servers"]) for row in rows})
    loads = sorted({round(float(row["rho"]), 10) for row in rows})
    colors = plt.get_cmap("tab10").colors
    fig, axes = plt.subplots(2, 2, figsize=(11.5, 8.0))
    fig.suptitle(f"{label} — {subtitle}", x=.065, y=.975, ha="left", fontsize=17, fontweight="bold")
    fig.text(.065, .925, f"Load sweep | μ = {float(rows[0]['mu_per_minute']):g} requests/min per worker",
             fontsize=10, color="#52647a")

    # One panel per primary metric, one color per number of workers.
    for ax, (metric, ylabel, title, scale) in zip(axes.flat, PANELS):
        for index, c in enumerate(workers):
            color = colors[index % len(colors)]
            group = sorted((row for row in rows if row["metric"] == metric and int(row["servers"]) == c),
                           key=lambda row: float(row["rho"]))
            x = np.array([float(row["rho"]) for row in group])
            if kind in ("analytical", "validate"):
                ax.plot(x, [float(row[THEORY_COLUMNS[model]]) * scale for row in group], color=color, lw=1.7)
            if kind in ("simulation", "validate"):
                mean = np.array([float(row[f"{model}_mean"]) * scale for row in group])
                low = np.array([float(row[f"{model}_ci95_low"]) * scale for row in group])
                high = np.array([float(row[f"{model}_ci95_high"]) * scale for row in group])
                style = "--o" if kind == "simulation" else "o"
                ax.errorbar(x, mean, yerr=np.vstack((mean - low, high - mean)), fmt=style,
                            color=color, lw=1.2, ms=4.5, capsize=2.6, markerfacecolor="white")
        ax.set_title(title, loc="left", fontsize=11, pad=9)
        ax.set_xticks(loads, labels=[f"{rho:.2f}" for rho in loads])
        ax.set_xlabel(r"Offered load $\rho=\lambda/(c\mu)$")
        ax.set_ylabel(ylabel)
        ax.set_ylim(bottom=0)
        ax.margins(x=.05)

    handles = [Line2D([], [], color=colors[i % len(colors)], lw=1.7, label=f"c = {c}")
               for i, c in enumerate(workers)]
    if kind == "validate":
        handles.extend((Line2D([], [], color=INK, label=reference),
                        Line2D([], [], color=INK, marker="o", ls="", markerfacecolor="white",
                               label="ns-3 + 95% CI")))
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .037),
               ncol=min(len(handles), 7), frameon=False, fontsize=9)
    fig.tight_layout(rect=(.025, .095, .99, .90), h_pad=2.1, w_pad=2)
    return save_figure(fig, root / "figures" / f"{kind}_{model_file}.png")


def make_all_figures(output_dir=config.OUTPUT_DIR):
    """Save figures by model and a side-by-side model comparison.

    Returns:
        The paths of the eight PNG files written to figures/.
    """
    root = Path(output_dir)
    figures = [
        plot_experiment("load_sweep", root, filename="compare_models.png"),
        plot_experiment("server_sweep", root, filename="worker_sweep.png"),
    ]
    rows = read_sweep(root, "load_sweep")
    for kind in ("analytical", "simulation", "validate"):
        for model in config.ARRIVAL_MODELS:
            figures.append(plot_model_group(root, rows, kind, model))
    return figures


def generate_animation(output_dir, model, *, servers=config.DEMO_SERVERS, rho=config.DEMO_RHO,
                       arrivals=config.DEMO_ARRIVALS, run=config.DEMO_RUN, seed=config.DEFAULT_SEED):
    """Create one short XML replay, independently of the measured experiment.

    The demo has no warmup and uses its own run number, so it never changes the
    measured results. Defaults come from the DEMO_* values in config.py.

    Args:
        output_dir: result directory; the file goes to animation/<model>.xml.
        model: "poisson" or "constant".
        servers, rho, arrivals: size and load of the demo queue.
        run, seed: ns-3 run number and base seed.

    Returns:
        Path of the NetAnim XML file.
    """
    point = sweep.Scenario("animation_demo", "load_sweep", servers,
                         rho * servers * config.SERVICE_RATE_PER_MINUTE,
                         config.SERVICE_RATE_PER_MINUTE, model)
    xml = Path(output_dir) / "animation" / f"{model}.xml"
    xml.parent.mkdir(parents=True, exist_ok=True)
    settings = sweep.SimulationSettings(warmup_arrivals=0, measurement_arrivals=arrivals, seed=seed)
    simulate_once(point, run, settings, animation_file=xml)
    print(f"ns-3 generated: {xml}", flush=True)
    return xml


def main():
    """Generate the selected replay and open NetAnim unless requested otherwise."""
    # Command-line options default to the DEMO_* values in config.py.
    parser = argparse.ArgumentParser(description="Small M/M/c or D/M/c demo for NetAnim")
    parser.add_argument("--arrival-model", choices=config.ARRIVAL_MODELS, default="poisson")
    parser.add_argument("--servers", type=int, default=config.DEMO_SERVERS)
    parser.add_argument("--rho", type=float, default=config.DEMO_RHO)
    parser.add_argument("--arrivals", type=int, default=config.DEMO_ARRIVALS)
    parser.add_argument("--run", type=int, default=config.DEMO_RUN)
    parser.add_argument("--no-open", action="store_true", help="generate files without opening the GUI")
    args = parser.parse_args()
    if args.arrivals < 1 or not 0 < args.run < 2**51:
        parser.error("arrivals must be positive; run must be in 1..2**51-1")
    xml = generate_animation(config.OUTPUT_DIR, args.arrival_model, servers=args.servers,
                             rho=args.rho, arrivals=args.arrivals, run=args.run)
    if args.no_open:
        return
    print("NetAnim: click the Open folder (top left), select that XML, then press Play.", flush=True)
    print("Server label: FIFO = requests waiting; Busy = active workers / capacity.", flush=True)
    print("Stats > Counter Tables: Application FIFO length, Busy workers, Completed requests.", flush=True)
    print("This replays an ns-3 trace; it does not run the simulator interactively.", flush=True)
    # Prefer the viewer built by main.py --build-netanim, else one on PATH.
    local = NETANIM_DIR / "NetAnim"
    binary = str(local) if local.exists() else (shutil.which("NetAnim") or shutil.which("netanim"))
    if not binary:
        raise RuntimeError("NetAnim is missing. Run: .venv/bin/python main.py --build-netanim")
    # Let the viewer find the locally unpacked Qt libraries.
    env = os.environ.copy()
    qt_lib = QT_DIR / "usr/lib/x86_64-linux-gnu"
    env["LD_LIBRARY_PATH"] = str(qt_lib) + os.pathsep + env.get("LD_LIBRARY_PATH", "")
    # Detach the viewer so the terminal returns while the GUI stays open.
    process = subprocess.Popen([binary], cwd=xml.parent, env=env, start_new_session=True)
    try:  # if it is still running after 0.5 s, it started correctly
        code = process.wait(timeout=0.5)
        raise RuntimeError(f"NetAnim exited ({code})")
    except subprocess.TimeoutExpired:
        print(f"NetAnim opened (PID {process.pid}).", flush=True)


if __name__ == "__main__":
    main()
