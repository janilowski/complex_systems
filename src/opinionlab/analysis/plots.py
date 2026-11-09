"""Plot saved runs: python -m opinionlab.analysis.plots INPUT OUTPUT."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from opinionlab.schemas import OpinionSnapshot
from opinionlab.storage import read_csv

if __name__ == "__main__":
    plt.switch_backend("Agg")

    fig, axes = plt.subplots(1, 3, figsize=(11, 4), sharey=True, layout="constrained")
    labels = ("Rundy (N prób par)", "Aktualizacje synchroniczne", "Czas ODE")
    for ax, model, label in zip(axes, ("deffuant", "hk", "baumann"), labels):
        rows = read_csv(Path(sys.argv[1]) / model / "snapshots.csv", OpinionSnapshot)
        rows.sort(key=lambda row: (row.sweep, row.agent_id))
        opinions = np.array([row.opinion_raw for row in rows]).reshape(-1, len({row.agent_id for row in rows}))
        time = np.arange(len(opinions))
        ax.plot(time, opinions, color="#2563a6", alpha=0.5, linewidth=1)
        ax.axhline(0, color="#9ca3af", linewidth=0.6)
        ax.set(title={"deffuant": "Deffuant", "hk": "Hegselmann–Krause", "baumann": "Baumann"}[model],
               xlabel=label.replace("N", str(opinions.shape[1])), xlim=(time[0], time[-1]))
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Opinia (wartość surowa)")
    fig.suptitle(f"Pilotaż: {opinions.shape[1]} agentów, wspólne opinie początkowe")
    fig.supxlabel("Każda linia to agent. Osie czasu modeli nie są równoważne.", fontsize=10)
    fig.savefig(sys.argv[2], dpi=160)
