"""Plot saved runs: python -m opinionlab.analysis.plots INPUT OUTPUT."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from opinionlab.schemas import OpinionSnapshot
from opinionlab.storage import read_csv


def plot_trajectories(ax, directory, title, xlabel, field):
    rows = read_csv(directory / "snapshots.csv", OpinionSnapshot)
    rows.sort(key=lambda row: (row.sweep, row.agent_id))
    n = len({row.agent_id for row in rows})
    opinions = np.array([getattr(row, field) for row in rows]).reshape(-1, n)
    time = np.arange(len(opinions))
    ax.plot(time, opinions, color="#2563a6", alpha=0.5, linewidth=1)
    ax.axhline(0, color="#9ca3af", linewidth=0.6)
    ax.set(title=title, xlabel=xlabel.format(n=n))
    ax.spines[["top", "right"]].set_visible(False)
    return n


if __name__ == "__main__":
    plt.switch_backend("Agg")
    directory = Path(sys.argv[1])
    if (directory / "snapshots.csv").is_file():
        fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
        plot_trajectories(ax, directory, "Trajektorie opinii agentów LLM", "Runda", "opinion_bin")
        ax.set(ylabel="Kategoria opinii", yticks=range(-2, 3), ylim=(-2.15, 2.15))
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
