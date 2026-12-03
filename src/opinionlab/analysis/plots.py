"""Plot saved runs: python -m opinionlab.analysis.plots INPUT OUTPUT."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from opinionlab.schemas import OpinionSnapshot
from opinionlab.storage import read_csv, read_json

from .classifier import CLASSIFIED_STANCES_FILE, ClassifiedStances


def plot_trajectories(
    ax, directory, title, xlabel, field=None, *, stance_source="recorded"
):
    rows = read_csv(directory / "snapshots.csv", OpinionSnapshot)
    rows.sort(key=lambda row: (row.sweep, row.agent_id))
    n = len({row.agent_id for row in rows})
    if stance_source == "classified":
        classified = read_json(directory / CLASSIFIED_STANCES_FILE, ClassifiedStances)
        scores = {
            (score.run_id, score.event_id, score.agent_id): score.stance_classified
            for score in classified.scores
        }
        values = [
            np.nan
            if row.last_update_event_id is None
            else scores[row.run_id, row.last_update_event_id, row.agent_id]
            for row in rows
        ]
        ax.set(ylabel="Opinia sklasyfikowana", ylim=(-1.05, 1.05))
    else:
        # A rebuilt trajectory also has the round-zero observation method.
        if field is None:
            if rows[0].observation_method == "llm_self_report":
                field = "opinion_norm"
                ax.set(ylabel="Deklarowana opinia", ylim=(-1.05, 1.05))
            else:
                field = "opinion_bin"
                ax.set(
                    ylabel="Kategoria opinii", yticks=range(-2, 3), ylim=(-2.15, 2.15)
                )
        values = [getattr(row, field) for row in rows]
    opinions = np.array(values, dtype=float).reshape(-1, n)
    time = np.arange(len(opinions))
    ax.plot(
        time,
        opinions,
        color="#2563a6",
        alpha=0.5,
        linewidth=1,
        marker="."
        if field == "opinion_norm" or stance_source == "classified"
        else None,
    )
    ax.axhline(0, color="#9ca3af", linewidth=0.6)
    ax.set(title=title, xlabel=xlabel.format(n=n))
    ax.spines[["top", "right"]].set_visible(False)
    return n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--stance-source", choices=("recorded", "classified"), default="recorded"
    )
    args = parser.parse_args()
    plt.switch_backend("Agg")
    directory = args.directory
    if (directory / "snapshots.csv").is_file():
        fig, ax = plt.subplots(figsize=(7, 4), layout="constrained")
        plot_trajectories(
            ax,
            directory,
            "Trajektorie opinii agentów LLM",
            "Runda",
            stance_source=args.stance_source,
        )
    else:
        if args.stance_source == "classified":
            parser.error(
                "--stance-source classified requires an LLM run with snapshots.csv"
            )
        fig, axes = plt.subplots(
            1, 3, figsize=(11, 4), sharey=True, layout="constrained"
        )
        for ax, (model, title, label) in zip(
            axes,
            (
                ("deffuant", "Deffuant", "Rundy ({n} prób par)"),
                ("hk", "Hegselmann–Krause", "Aktualizacje synchroniczne"),
                ("baumann", "Baumann", "Czas ODE"),
            ),
        ):
            n = plot_trajectories(ax, directory / model, title, label, "opinion_raw")
        axes[0].set_ylabel("Opinia (wartość surowa)")
        fig.suptitle(f"Pilotaż: {n} agentów, wspólne opinie początkowe")
        fig.supxlabel(
            "Każda linia to agent. Osie czasu modeli nie są równoważne.", fontsize=10
        )
    fig.savefig(args.output, dpi=160)
