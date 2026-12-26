"""Plot saved measurements or run a short, separate NetAnim demonstration."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess

import config
from lab import experiment as experiments
from lab.build import NETANIM_DIR, QT_DIR
from lab.experiment import simulate_once
from lab.report import PREFIX, read_experiment

# Each panel: (metric column, y-axis label, panel title, scale factor for display).
PANELS = (
    ("wait_prob", "Probability of waiting (%)", "Requests that must wait", 100.0),
    ("avg_queue", "Requests in queue", "Average queue length", 1.0),
    ("avg_wait_s", "Waiting time (s)", "Average waiting time", 1.0),
    ("avg_response_s", "Time in system (s)", "Waiting + service time", 1.0),
)
# Additional metrics for the two nine-panel comparisons.
EXTRA_PANELS = (
    ("avg_system", "Requests in system", "Total occupancy", 1.0),
    ("utilization", "Utilization (%)", "Server utilization", 100.0),
    ("throughput_rps", "Requests/s", "Completion throughput", 1.0),
    ("throughput_mbps", "Throughput (Mbps)", "Payload throughput", 1.0),
    ("avg_service_s", "Service time (s)", "Average service time", 1.0),
)
COLORS = ("#257de0", "#f47230", "#00aa87", "#e2a000", "#865cc9")
MARKERS = ("o", "s", "^", "D", "v")
LINE_STYLES = {"poisson": "-", "constant": "--", "mdc": "-."}
INK, SOFT, GRID = "#191919", "#565e68", "#e6e6e6"
# Each of these has the same theoretical value for all three models at fixed rates.
SHARED_THEORY = ("utilization", "throughput_rps", "throughput_mbps", "avg_service_s")


def new_figure(title, subtitle, size=2):
    """Use the same white background, light grid and shared legend on all plots."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": SOFT,
        "xtick.color": SOFT, "ytick.color": SOFT, "text.color": INK,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": .8, "axes.axisbelow": True,
    })
    fig, axes = plt.subplots(size, size, figsize=(11.8, 8.1) if size == 2 else (15.6, 11.2))
    fig.suptitle(title, x=.065, y=.974, ha="left", fontsize=16, fontweight="bold")
    fig.text(.065, .929 if size == 2 else .94, subtitle, color=SOFT, fontsize=10)
    return fig, axes.flat


def save_figure(fig, handles, path):
    """Place a single legend below all panels."""
    import matplotlib.pyplot as plt

    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(.5, .018),
               ncol=min(len(handles), 8), frameon=False, fontsize=10)
    fig.tight_layout(rect=(.018, .068, .99, .91 if len(fig.axes) == 4 else .925),
                     h_pad=2.2, w_pad=2.1)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)
    print(f"Saved figure: {path}", flush=True)
    return path


def finish_axes(ax, panel, x, by_load):
    metric, ylabel, title, _ = panel
    ax.set_title(title, loc="left", fontsize=11, pad=8, fontweight="normal")
    ax.set_ylabel(ylabel)
    if by_load:
        # Use shorter percentages in the narrow columns of the nine-panel figure.
        compact = len(ax.figure.axes) == 9
        ax.set_xlabel("Traffic intensity ρ (%)" if compact else "Traffic intensity ρ = λ/(cμ)")
        if compact:
            from matplotlib.ticker import PercentFormatter
            ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0, symbol=""))
        if len(x) <= 10 and (len(x) == 1 or min(b - a for a, b in zip(x, x[1:])) > .04):
            ax.set_xticks(x)
            if not compact:
                ax.set_xticklabels([f"{v:g}" for v in x], fontsize=9)
    else:
        ax.set_xlabel("Number of servers c")
        ax.set_xticks(x)
    if metric not in ("avg_service_s", "throughput_rps", "throughput_mbps"):
        ax.set_ylim(bottom=0)
    if metric == "throughput_mbps":
        ax.ticklabel_format(axis="y", style="plain", useOffset=False)
    ax.margins(x=.052)


def plot_series(ax, group, x, panel, model, color, marker, kind, *, style="-", offset=0):
    """Plot theory, simulation means, or both."""
    scale = panel[3]
    if kind in ("analytical", "comparison", "validate"):
        theory = [float(row[PREFIX[model] + "theory"]) * scale for row in group]
        ax.plot(x, theory, color=color, lw=2, ls=style,
                marker=marker if kind == "analytical" else None, ms=5, markeredgecolor="white")
    if kind in ("simulation", "comparison", "validate", "markers"):
        mean = [float(row[model + "_mean"]) * scale for row in group]
        marks = dict(marker=marker, ms=5.8, markeredgecolor="white", markeredgewidth=.7,
                     color=color, lw=1.6, zorder=3)
        positions = [v + offset for v in x]
        line_style = "-" if kind == "simulation" else "none"
        if model == "mdc":
            lower = [y - float(row[model + "_ci95_low"]) * scale for y, row in zip(mean, group)]
            upper = [float(row[model + "_ci95_high"]) * scale - y for y, row in zip(mean, group)]
            ax.errorbar(positions, mean, yerr=(lower, upper), ls=line_style, capsize=2,
                        elinewidth=1, **marks)
        else:
            ax.plot(positions, mean, ls=line_style, **marks)


def plot_model_group(root, rows, kind, model):
    """Compare worker counts for one queue, or overlay all three theoretical curves."""
    from matplotlib.lines import Line2D

    workers = sorted({int(r["servers"]) for r in rows})
    mu = float(rows[0]["mu_per_minute"])
    titles = {"analytical": "Analytical results", "simulation": "ns-3 simulation", "validate": "Theory and simulation"}
    if kind == "compare":
        title = "M/M/c/∞ vs D/M/c/∞ vs M/D/c/∞"
        note = "Analytical results   •   Colour indicates the number of servers, line style indicates queue model"
        name = "compare_models"
    else:
        title = f"{titles[kind]}  ·  {config.MODEL_LABELS[model]}/∞"
        note = {"analytical": config.THEORY_LABELS[model],
                "simulation": "simulation means",
                "validate": f"{config.THEORY_LABELS[model]} (lines) and simulation means (markers)"}[kind]
        if model == "mdc" and kind in ("simulation", "validate"):
            note += " with 95% confidence intervals"
        name = f"{kind}_{config.MODEL_FILES[model]}"
    fig, axes = new_figure(title, f"{note}   •   μ = {mu:g} requests/min per server")
    handles = []
    for ax, panel in zip(axes, PANELS):
        for index, c in enumerate(workers):
            color, marker = COLORS[index % len(COLORS)], MARKERS[index % len(MARKERS)]
            group = sorted((r for r in rows if r["metric"] == panel[0] and int(r["servers"]) == c),
                           key=lambda r: float(r["rho"]))
            x = [float(r["rho"]) for r in group]
            if kind == "compare":
                for queue, style in LINE_STYLES.items():
                    plot_series(ax, group, x, panel, queue, color, None, "analytical", style=style)
            else:
                plot_series(ax, group, x, panel, model, color, marker, kind)
            if panel == PANELS[0]:
                handles.append(Line2D([], [], color=color, marker=None if kind == "compare" else marker,
                                      lw=2, label=f"c = {c}"))
        finish_axes(ax, panel, x, by_load=True)
    if kind == "compare":
        handles += [Line2D([], [], color=INK, lw=2, ls=style, label=config.MODEL_LABELS[key])
                    for key, style in LINE_STYLES.items()]
    return save_figure(fig, handles, root / "figures" / f"{name}.png")


def plot_experiment(experiment, output_dir=config.OUTPUT_DIR, *, filename=None):
    """Compare all nine metrics with one model per colour at matched rates."""
    from matplotlib.lines import Line2D

    root = Path(output_dir)
    rows = read_experiment(root, experiment)
    by_load = experiment == config.TRAFFIC_INTENSITY_EXPERIMENT
    if by_load:
        # Exercise 3.3 has four workers. A custom grid may omit that value.
        workers = min({int(r["servers"]) for r in rows}, key=lambda c: (abs(c - 4), c))
        rows = [r for r in rows if int(r["servers"]) == workers]
        title = f"Performance by Traffic Intensity  ·  c = {workers} servers"
        default_filename = "traffic_intensity.png"
        axis = "rho"
    else:
        title = f"Performance by Number of Servers  ·  λ = {float(rows[0]['lambda_per_minute']):g} requests/min"
        default_filename = "number_of_servers.png"
        axis = "servers"
    mu = float(rows[0]["mu_per_minute"])
    note = (f"μ = {mu:g} requests/min per server, {config.REQUEST_BYTES} bytes/request. "
            "Lines show theory. Markers show simulation means. M/D/c bars show 95% CIs.")
    fig, axes = new_figure(title, note, size=3)
    for ax, panel in zip(axes, PANELS + EXTRA_PANELS):
        metric = panel[0]
        group = sorted((r for r in rows if r["metric"] == metric), key=lambda r: float(r[axis]))
        x = [float(r[axis]) for r in group]
        shared = metric in SHARED_THEORY
        if shared:
            plot_series(ax, group, x, panel, "poisson", SOFT, None, "analytical")
        for index, model in enumerate(config.QUEUE_MODELS):
            # For coincident curves, separate the three markers slightly along x.
            offset = (index - 1) * (.009 if by_load else .09) if shared else 0
            plot_series(ax, group, x, panel, model, COLORS[index], MARKERS[index],
                        "markers" if shared else "comparison", style=LINE_STYLES[model], offset=offset)
        if not by_load and metric == "wait_prob":
            target = 100 * config.WAIT_PROB_TARGET
            ax.axhline(target, color=SOFT, ls=":", lw=1.3)
            ax.text(.98, target, f"Target {target:g}%", ha="right", va="bottom", color=SOFT,
                    fontsize=9, transform=ax.get_yaxis_transform())
        finish_axes(ax, panel, x, by_load)
    handles = [Line2D([], [], color=COLORS[i], marker=MARKERS[i], ls=LINE_STYLES[model],
                      lw=2, label=config.MODEL_LABELS[model] + "/∞")
               for i, model in enumerate(config.QUEUE_MODELS)]
    handles.append(Line2D([], [], color=SOFT, lw=2, label="Shared theory"))
    return save_figure(fig, handles, root / "figures" / (filename or default_filename))


def make_all_figures(output_dir=config.OUTPUT_DIR):
    """Save three comparisons and three figures for each individual queue."""
    root = Path(output_dir)
    rows = read_experiment(root, config.TRAFFIC_INTENSITY_EXPERIMENT)
    figures = [plot_model_group(root, rows, "compare", None),
               plot_experiment(config.TRAFFIC_INTENSITY_EXPERIMENT, root),
               plot_experiment(config.SERVER_COUNT_EXPERIMENT, root)]
    for model in config.QUEUE_MODELS:
        for kind in ("analytical", "simulation", "validate"):
            figures.append(plot_model_group(root, rows, kind, model))
    return figures


def generate_animation(output_dir, model, *, servers=config.DEMO_SERVERS, rho=config.DEMO_RHO,
                       arrivals=config.DEMO_ARRIVALS, run=config.DEMO_RUN, seed=config.DEFAULT_SEED):
    """Create one short XML replay, independently of the measured experiment.

    The demo has no warmup and uses its own run number, so it never changes the
    measured results. Defaults come from the DEMO_* values in config.py.

    Args:
        output_dir: result directory; the file goes to animation/<model>.xml.
        model: "poisson", "constant" or "mdc".
        servers, rho, arrivals: size and load of the demo queue.
        run, seed: ns-3 run number and base seed.

    Returns:
        Path of the NetAnim XML file.
    """
    point = experiments.Scenario("animation_demo", config.TRAFFIC_INTENSITY_EXPERIMENT, servers,
                         rho * servers * config.SERVICE_RATE_PER_MINUTE,
                         config.SERVICE_RATE_PER_MINUTE, *config.QUEUE_MODELS[model])
    xml = Path(output_dir) / "animation" / f"{model}.xml"
    xml.parent.mkdir(parents=True, exist_ok=True)
    settings = experiments.SimulationSettings(warmup_arrivals=0, measurement_arrivals=arrivals, seed=seed)
    simulate_once(point, run, settings, animation_file=xml)
    print(f"ns-3 generated: {xml}", flush=True)
    return xml


def main():
    """Generate the selected replay and open NetAnim unless requested otherwise."""
    # Command-line options default to the DEMO_* values in config.py.
    parser = argparse.ArgumentParser(description="Small M/M/c, D/M/c or M/D/c demo for NetAnim")
    parser.add_argument("--model", "--arrival-model", choices=config.QUEUE_MODELS, default="poisson")
    parser.add_argument("--servers", type=int, default=config.DEMO_SERVERS)
    parser.add_argument("--rho", type=float, default=config.DEMO_RHO)
    parser.add_argument("--arrivals", type=int, default=config.DEMO_ARRIVALS)
    parser.add_argument("--run", type=int, default=config.DEMO_RUN)
    parser.add_argument("--no-open", action="store_true", help="generate files without opening the GUI")
    args = parser.parse_args()
    if args.arrivals < 1 or not 0 < args.run < 2**51:
        parser.error("arrivals must be positive; run must be in 1..2**51-1")
    xml = generate_animation(config.OUTPUT_DIR, args.model, servers=args.servers,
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
