"""Plot saved runs: python -m opinionlab.analysis.plots INPUT OUTPUT."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from opinionlab.schemas import OpinionSnapshot
from opinionlab.storage import read_csv


def plot_trajectories(ax, directory, title, xlabel, field=None):
    rows = read_csv(directory / "snapshots.csv", OpinionSnapshot)
    rows.sort(key=lambda row: (row.sweep, row.agent_id))
    n = len({row.agent_id for row in rows})
    if field is None:
        # A rebuilt trajectory also has the round-zero observation method.
        if rows[0].observation_method == "llm_self_report":
            field = "opinion_norm"
            ax.set(ylabel="Deklarowana opinia", ylim=(-1.05, 1.05))
        else:
            field = "opinion_bin"
            ax.set(ylabel="Kategoria opinii", yticks=range(-2, 3), ylim=(-2.15, 2.15))
    opinions = np.array([getattr(row, field) for row in rows], dtype=float).reshape(-1, n)
    time = np.arange(len(opinions))
    ax.plot(time, opinions, color="#2563a6", alpha=0.5, linewidth=1,
            marker="." if field == "opinion_norm" else None)
    ax.axhline(0, color="#9ca3af", linewidth=0.6)
    ax.set(title=title, xlabel=xlabel.format(n=n))
    ax.spines[["top", "right"]].set_visible(False)
    return n


if __name__ == "__main__":
    plt.switch_backend("Agg")
    directory = Path(sys.argv[1])
    if (directory / "snapshots.csv").is_file():
        fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
        plot_trajectories(ax, directory, "Trajektorie opinii agentów LLM", "Runda")
    else:
        fig, axes = plt.subplots(1, 3, figsize=(11, 4), sharey=True, layout="constrained")
        for ax, (model, title, label) in zip(axes, (
            ("deffuant", "Deffuant", "Rundy ({n} prób par)"),
            ("hk", "Hegselmann–Krause", "Aktualizacje synchroniczne"),
            ("baumann", "Baumann", "Czas ODE"),
        )):
            n = plot_trajectories(ax, directory / model, title, label, "opinion_raw")
        axes[0].set_ylabel("Opinia (wartość surowa)")
        fig.suptitle(f"Pilotaż: {n} agentów, wspólne opinie początkowe")
        fig.supxlabel("Każda linia to agent. Osie czasu modeli nie są równoważne.", fontsize=10)
    fig.savefig(sys.argv[2], dpi=160)
