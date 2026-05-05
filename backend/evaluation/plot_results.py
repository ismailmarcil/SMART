import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def load_results(json_path: Path):
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


def extract_top1_data(results):
    scores_correct = []
    scores_incorrect = []
    gaps = []

    for item in results:
        # Nouveau format recommandé
        if "recognized_monuments_top_k" in item:
            top_k = item.get("recognized_monuments_top_k", [])
            if not top_k:
                continue

            top1 = top_k[0]
            score = top1.get("score", 0.0)
            is_correct = item.get("top_1_correct", False)

            if is_correct:
                scores_correct.append(score)
            else:
                scores_incorrect.append(score)

            if "gap" in item and item["gap"] is not None:
                gaps.append(item["gap"])

        # Ancien format actuel
        elif "recognized_monument" in item:
            pred_id = item["recognized_monument"].get("id")
            true_id = item["true_monument"].get("id")
            score = item["recognized_monument"].get("score", 0.0)

            if pred_id == true_id:
                scores_correct.append(score)
            else:
                scores_incorrect.append(score)

    return scores_correct, scores_incorrect, gaps


def plot_score_histogram(scores_correct, scores_incorrect, output_dir: Path):
    bins = np.arange(0.0, 1.1, 0.1)

    plt.figure(figsize=(9, 6))

    plt.hist(
        scores_correct,
        bins=bins,
        alpha=0.5,
        label="Reconnaissance correcte",
        edgecolor="black",
    )

    plt.hist(
        scores_incorrect,
        bins=bins,
        alpha=0.5,
        label="Reconnaissance incorrecte",
        edgecolor="black",
    )

    plt.xlabel("Score de similarité")
    plt.ylabel("Nombre d'images")
    plt.title("Distribution des scores de reconnaissance")
    plt.xticks(bins)
    plt.legend()
    plt.grid(axis="y", alpha=0.3)

    output_path = output_dir / "score_histogram.png"
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

    print(f"Histogramme des scores sauvegardé : {output_path}")


def plot_gap_histogram(gaps, output_dir: Path):
    if not gaps:
        print("Aucun gap trouvé dans le JSON : histogramme des gaps ignoré.")
        return

    plt.figure(figsize=(9, 6))

    plt.hist(
        gaps,
        bins=20,
        alpha=0.7,
        edgecolor="black",
    )

    plt.xlabel("Gap = score bonne classe - score meilleure mauvaise classe")
    plt.ylabel("Nombre d'images")
    plt.title("Distribution du gap entre bonne classe et meilleure mauvaise classe")
    plt.grid(axis="y", alpha=0.3)

    output_path = output_dir / "gap_histogram.png"
    plt.tight_layout()
    plt.savefig(output_path, dpi=300)
    plt.close()

    print(f"Histogramme des gaps sauvegardé : {output_path}")


def print_summary(scores_correct, scores_incorrect, gaps):
    total = len(scores_correct) + len(scores_incorrect)

    print("\n===== Résumé des résultats =====")
    print(f"Nombre total d'images évaluées : {total}")
    print(f"Reconnaissances correctes : {len(scores_correct)}")
    print(f"Reconnaissances incorrectes : {len(scores_incorrect)}")

    if total > 0:
        accuracy = len(scores_correct) / total * 100
        print(f"Accuracy top-1 : {accuracy:.2f}%")

    if scores_correct:
        print(f"Score moyen correct : {np.mean(scores_correct):.4f}")

    if scores_incorrect:
        print(f"Score moyen incorrect : {np.mean(scores_incorrect):.4f}")

    if gaps:
        print(f"Gap moyen : {np.mean(gaps):.4f}")


def main():
    parser = argparse.ArgumentParser(
        description="Génère des graphiques à partir d'un result_*.json d'évaluation."
    )
    parser.add_argument(
        "result_json",
        type=str,
        help="Chemin vers le fichier result_*.json",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="evaluation/plots",
        help="Dossier où sauvegarder les graphiques",
    )

    args = parser.parse_args()

    json_path = Path(args.result_json)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results = load_results(json_path)

    scores_correct, scores_incorrect, gaps = extract_top1_data(results)

    print_summary(scores_correct, scores_incorrect, gaps)
    plot_score_histogram(scores_correct, scores_incorrect, output_dir)
    plot_gap_histogram(gaps, output_dir)


if __name__ == "__main__":
    main()