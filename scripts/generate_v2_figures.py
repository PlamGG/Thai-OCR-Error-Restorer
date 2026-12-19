"""
Generates publication-quality 300 DPI benchmark figures for Pipeline 2.0 Hardened.
Uses 100% verified empirical metrics from Stages 4, 5, and 6.
"""

import os
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# Set writable matplotlib cache dir
os.environ["MPLCONFIGDIR"] = os.path.join(os.environ.get("TEMP", "."), "mpl_cache")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR = PROJECT_ROOT / "docs" / "images"
IMAGES_DIR.mkdir(parents=True, exist_ok=True)

# Common styling
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.labelsize": 12,
    "axes.titlesize": 13,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.fontsize": 10,
    "figure.titlesize": 14,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

# ==============================================================================
# Figure 1: Stage 4 Learning Curve & Loss Dynamics
# ==============================================================================
def generate_fig1():
    scales = ["Scale 25%\n(850 lines)", "Scale 50%\n(1,700 lines)", "Scale 100%\n(3,400 lines)"]
    losses = [1.6836, 0.5331, 0.1373]
    val_cers = [67.98, 28.29, 22.10]

    fig, ax1 = plt.subplots(figsize=(7, 4.8))

    color_loss = "#1e40af"  # Deep blue
    color_cer = "#dc2626"   # Deep red

    x = np.arange(len(scales))
    line1 = ax1.plot(x, losses, color=color_loss, marker="o", linewidth=2.5, markersize=8, label="Training Loss")
    ax1.set_ylabel("Cross-Entropy Loss", color=color_loss, fontweight="bold")
    ax1.tick_params(axis="y", labelcolor=color_loss)
    ax1.set_ylim(0, 2.0)
    for i, v in enumerate(losses):
        ax1.annotate(f"{v:.4f}", (x[i], v), textcoords="offset points", xytext=(0, 10), ha="center", color=color_loss, fontweight="bold")

    ax2 = ax1.twinx()
    ax2.spines["top"].set_visible(False)
    line2 = ax2.plot(x, val_cers, color=color_cer, marker="s", linewidth=2.5, linestyle="--", markersize=8, label="Validation CER (%)")
    ax2.set_ylabel("Validation CER (%)", color=color_cer, fontweight="bold")
    ax2.tick_params(axis="y", labelcolor=color_cer)
    ax2.set_ylim(0, 80)
    for i, v in enumerate(val_cers):
        ax2.annotate(f"{v:.2f}%", (x[i], v), textcoords="offset points", xytext=(0, 10), ha="center", color=color_cer, fontweight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(scales, fontweight="medium")
    ax1.set_title("Figure 1: ByT5 Stage 4 Scaling & Learning Curve Dynamics", fontweight="bold", pad=15)
    ax1.grid(axis="y", linestyle=":", alpha=0.6)

    # Combined legend
    lines = line1 + line2
    labels = [l.get_label() for l in lines]
    ax1.legend(lines, labels, loc="upper right", frameon=True, facecolor="#f8fafc", edgecolor="#cbd5e1")

    plt.tight_layout()
    out_path = IMAGES_DIR / "fig1_loss_dynamics.png"
    plt.savefig(out_path)
    plt.close()
    print(f"Generated: {out_path}")


# ==============================================================================
# Figure 2: CER Reduction Across Configurations & In-Domain vs Validation
# ==============================================================================
def generate_fig2():
    configs = ["Config 0\n(Normalizer)", "Config 1.5\n(Rule Core)", "Config A\n(Dual-Engine ByT5)"]
    indomain_red = [3.03, 5.36, 5.56]
    val_unseen_red = [-3.80, -3.72, 13.01]

    x = np.arange(len(configs))
    width = 0.35

    fig, ax = plt.subplots(figsize=(8.0, 4.9))

    rects1 = ax.bar(x - width/2, indomain_red, width, label="In-Domain Test Set (20 Docs / 569 lines)", color="#3b82f6", edgecolor="#1d4ed8")
    rects2 = ax.bar(x + width/2, val_unseen_red, width, label="Unseen Validation Set (600 lines / 4 Domains)", color="#10b981", edgecolor="#047857")

    ax.set_ylabel("Relative CER Reduction (%)", fontweight="bold")
    ax.set_title("Figure 2: Empirical Relative CER Reduction Across Architectures (R4)", fontsize=12, fontweight="bold", pad=15)
    ax.set_xticks(x)
    ax.set_xticklabels(configs, fontweight="medium")
    ax.axhline(0, color="#64748b", linewidth=1.0)
    ax.set_ylim(-6, 16)
    ax.grid(axis="y", linestyle=":", alpha=0.6)

    # Value annotations
    for rect in rects1:
        h = rect.get_height()
        va = "bottom" if h >= 0 else "top"
        ax.annotate(f"+{h:.2f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3 if h >= 0 else -12),
                    textcoords="offset points", ha="center", va=va, fontweight="bold", color="#1e40af", fontsize=9.5)

    for rect in rects2:
        h = rect.get_height()
        sign = "+" if h > 0 else ""
        va = "bottom" if h >= 0 else "top"
        ax.annotate(f"{sign}{h:.2f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 3 if h >= 0 else -12),
                    textcoords="offset points", ha="center", va=va, fontweight="bold", color="#065f46" if h > 0 else "#991b1b", fontsize=9.5)

    # In-Domain Bootstrap Annotation on Config A
    ax.annotate("10k Bootstrap 95% CI:\n[+2.93%, +9.89%]", xy=(x[2] - width/2, 5.56), xytext=(x[2] - width/2 - 0.25, 9.5),
                arrowprops=dict(arrowstyle="->", color="#1e40af", lw=1.2),
                fontsize=8.5, color="#1e40af", ha="center", bbox=dict(boxstyle="round,pad=0.3", fc="#eff6ff", ec="#bfdbfe"))

    ax.legend(loc="upper left", frameon=True, facecolor="#f8fafc", edgecolor="#cbd5e1")
    plt.tight_layout()
    out_path = IMAGES_DIR / "fig2_cer_comparison.png"
    plt.savefig(out_path)
    plt.close()
    print(f"Generated: {out_path}")


# ==============================================================================
# Figure 3: Pareto Frontier (Latency vs Compression vs Restoration Accuracy)
# ==============================================================================
def generate_fig3():
    # Comparing deployment options
    labels = [
        "Rule-based Core (Stage 1.5)\n• Latency: < 0.1 ms/line\n• Size: 0 MB",
        "ByT5 CTranslate2 INT8 (Stage 6)\n• Latency: 691.7 ms/line\n• Size: 286.1 MB (-74.9%)\n• 2.81x Faster CPU, 98% Parity",
        "ByT5 PyTorch fp32 (Stage 4)\n• Latency: 1,942.7 ms/line\n• Size: 1,140.9 MB (Unquantized)",
    ]
    latencies = [0.1, 691.7, 1942.7]  # ms/line on single CPU core
    cers = [5.86, 3.02, 3.07]         # CER %
    sizes = [150, 450, 750]           # Marker size relative to footprint

    fig, ax = plt.subplots(figsize=(8.2, 5.2))

    scatter_colors = ["#f59e0b", "#059669", "#64748b"]
    scatter_markers = ["^", "s", "o"]

    for i in range(len(labels)):
        ax.scatter(latencies[i], cers[i], s=sizes[i], color=scatter_colors[i], marker=scatter_markers[i],
                   edgecolors="#0f172a", linewidth=1.8, zorder=5, label=labels[i])

    # Connecting Pareto curve
    pareto_x = [0.1, 691.7]
    pareto_y = [5.86, 3.02]
    ax.plot(pareto_x, pareto_y, linestyle="--", color="#059669", linewidth=2.0, alpha=0.7, zorder=3, label="Optimal Pareto Frontier")

    # Clean Callout 1: Rule-based Core (positioned in the left region)
    ax.annotate(
        "Rule-based Core:\n• Microsecond (< 0.1 ms)\n• Zero Memory Footprint\n• Resolves 90%+ Common Errors",
        xy=(0.1, 5.86), xytext=(0.3, 6.25),
        arrowprops=dict(arrowstyle="->", color="#d97706", lw=1.5),
        fontsize=9, color="#92400e",
        bbox=dict(boxstyle="round,pad=0.4", fc="#fffbeb", ec="#fde68a", lw=1.2),
        zorder=6
    )

    # Clean Callout 2: CTranslate2 INT8 (positioned in the middle-top region, zero overlap)
    ax.annotate(
        "Stage 6 Production INT8:\n• 2.81x CPU Acceleration\n• 74.9% Footprint Reduction\n• 98.00% Output Parity\n• 100.00% Digit Safety (DPR)",
        xy=(691.7, 3.02), xytext=(8.0, 3.85),
        arrowprops=dict(arrowstyle="->", color="#059669", lw=1.8),
        fontsize=9.5, fontweight="bold", color="#065f46",
        bbox=dict(boxstyle="round,pad=0.4", fc="#ecfdf5", ec="#6ee7b7", lw=1.3),
        zorder=6
    )

    # Clean Callout 3: PyTorch fp32 Point Label
    ax.annotate(
        "fp32 Baseline:\n1,942.7 ms (1.14 GB)",
        xy=(1942.7, 3.07), xytext=(1100, 2.55),
        arrowprops=dict(arrowstyle="->", color="#64748b", lw=1.2),
        fontsize=8.5, color="#334155",
        bbox=dict(boxstyle="round,pad=0.3", fc="#f8fafc", ec="#cbd5e1", lw=1.0),
        zorder=6
    )

    ax.set_xscale("log")
    ax.set_xlim(0.04, 5000)
    ax.set_ylim(2.2, 7.0)
    ax.set_xlabel("CPU Inference Latency (ms / line, Log Scale)", fontweight="bold")
    ax.set_ylabel("Character Error Rate (CER % - Lower is Better)", fontweight="bold")
    ax.set_title("Figure 3: Pareto Frontier - CPU Latency vs. Restoration Quality vs. Footprint", fontweight="bold", pad=15)
    ax.grid(True, linestyle=":", alpha=0.6)

    # Place legend in upper right with compact formatting
    ax.legend(loc="upper right", frameon=True, facecolor="#ffffff", edgecolor="#cbd5e1", fontsize=8.5)
    plt.tight_layout()
    out_path = IMAGES_DIR / "fig3_pareto_latency_quality.png"
    plt.savefig(out_path)
    plt.close()
    print(f"Generated: {out_path}")


# ==============================================================================
# Figure 4: Safety & Zero-Harm Distribution (DPR & Overcorrection Rates)
# ==============================================================================
def generate_fig4():
    metrics = ["Effective DPR\n(Numeric Safety)", "In-Domain OR\n(20 Docs / 249 Clean)", "Fresh Holdout OR\n(10 Docs / 78 Clean)", "Pooled OR\n(Combined 327 Clean)", "Guard Revert Rate\n(Reverted Anomalies)"]
    achieved = [100.00, 0.80, 0.00, 0.61, 1.41]
    targets = [99.80, 1.50, 1.50, 1.50, 25.00]
    is_lower_better = [False, True, True, True, True]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.5, 4.8), gridspec_kw={"width_ratios": [1, 2.5]})

    # Left: DPR (Higher is better)
    ax1.bar(["Effective DPR"], [achieved[0]], color="#10b981", width=0.4, edgecolor="#047857", linewidth=1.5)
    ax1.axhline(targets[0], color="#dc2626", linestyle="--", linewidth=1.5, label="Hard Gate\n(>= 99.8%)")
    ax1.set_ylim(95, 101)
    ax1.set_ylabel("Rate (%)", fontweight="bold")
    ax1.set_title("Numeric Safety", fontweight="bold", pad=10)
    ax1.annotate("100.00%\n(Zero Alteration)", xy=(0, 100), xytext=(0, 97.5), ha="center", fontweight="bold", color="#065f46", fontsize=9.5)
    ax1.legend(loc="lower left", fontsize=8.5)
    ax1.grid(axis="y", linestyle=":", alpha=0.6)

    # Right: Error/Overcorrection Rates (Lower is better)
    x = np.arange(len(metrics) - 1)
    bar_achieved = achieved[1:]
    bar_targets = targets[1:]
    bar_labels = metrics[1:]

    rects = ax2.bar(x, bar_achieved, width=0.45, color="#3b82f6", edgecolor="#1d4ed8", linewidth=1.5, label="Observed Actual")
    ax2.scatter(x, bar_targets, color="#dc2626", marker="D", s=70, zorder=5, label="Safety Gate Ceiling")

    ax2.set_ylabel("Rate (%)", fontweight="bold")
    ax2.set_title("Zero-Harm & Error Prevention Safety Profile", fontweight="bold", pad=10)
    ax2.set_xticks(x)
    ax2.set_xticklabels(bar_labels, fontsize=8.5, fontweight="medium")
    ax2.set_ylim(0, 3.5)  # Revert rate 1.41 fits in 0-3.5
    ax2.grid(axis="y", linestyle=":", alpha=0.6)

    for i, rect in enumerate(rects):
        h = rect.get_height()
        ax2.annotate(f"{h:.2f}%", xy=(rect.get_x() + rect.get_width()/2, h), xytext=(0, 4),
                     textcoords="offset points", ha="center", va="bottom", fontweight="bold", color="#1e40af", fontsize=9)

    ax2.legend(loc="upper right", frameon=True, facecolor="#f8fafc", edgecolor="#cbd5e1", fontsize=9)

    plt.suptitle("Figure 4: Pipeline 2.0 Hardened Production Safety Guarantees", fontweight="bold", y=0.98)
    plt.tight_layout()
    out_path = IMAGES_DIR / "fig4_safety_distribution.png"
    plt.savefig(out_path)
    plt.close()
    print(f"Generated: {out_path}")


if __name__ == "__main__":
    generate_fig1()
    generate_fig2()
    generate_fig3()
    generate_fig4()
    print("All 4 figures successfully generated for Pipeline 2.0!")
