#Pipeline 

# - charger config
# - charger images test
# - appliquer transformations
# - appeler DINO + ChromaDB
# - comparer avec vérité
# - calculer métriques
# - afficher résultats

# scripts/evaluate.py

import argparse
import yaml
import time
import csv
from pathlib import Path
from PIL import Image, ImageFilter
import numpy as np

from app.model import embed_image
from app.retrieval import search


def load_config(path):
    with open(path, "r") as f:
        return yaml.safe_load(f)


def rotate_image(image, angle):
    return image.rotate(angle, expand=True)


def zoom_image(image, factor):
    if factor == 1.0:
        return image

    w, h = image.size
    new_w = int(w / factor)
    new_h = int(h / factor)

    left = (w - new_w) // 2
    top = (h - new_h) // 2
    right = left + new_w
    bottom = top + new_h

    cropped = image.crop((left, top, right, bottom))
    return cropped.resize((w, h))


def apply_transformations(image, rotation=0, zoom=1.0):
    img = image.copy()

    if rotation != 0:
        img = rotate_image(img, rotation)

    if zoom != 1.0:
        img = zoom_image(img, zoom)

    return img


def get_test_images(test_path):
    """
    Structure attendue :
    data/test/
      monument_1/
        img1.jpg
        img2.jpg
      monument_2/
        img1.jpg
    """
    test_path = Path(test_path)
    samples = []

    for class_dir in test_path.iterdir():
        if class_dir.is_dir():
            true_label = class_dir.name
            for img_path in class_dir.glob("*"):
                if img_path.suffix.lower() in [".jpg", ".jpeg", ".png"]:
                    samples.append((img_path, true_label))

    return samples


def compute_gap(results, true_label):
    """
    results doit contenir les top_k résultats retournés par ChromaDB.
    L’objectif est de comparer :
    - meilleur score de la bonne classe
    - meilleur score d’une mauvaise classe
    """
    score_correct = None
    score_best_wrong = None

    for r in results:
        label = r["monument_id"]
        score = r["score"]

        if label == true_label:
            if score_correct is None or score > score_correct:
                score_correct = score
        else:
            if score_best_wrong is None or score > score_best_wrong:
                score_best_wrong = score

    if score_correct is None:
        score_correct = 0.0

    if score_best_wrong is None:
        score_best_wrong = 0.0

    return score_correct, score_best_wrong, score_correct - score_best_wrong


def evaluate(config):
    samples = get_test_images(config["test_data"]["path"])

    rotations = config["transformations"].get("rotation", [0])
    zooms = config["transformations"].get("zoom", [1.0])
    top_k = config["retrieval"].get("top_k", 5)
    threshold = config["retrieval"].get("threshold", 0.85)

    rows = []

    for img_path, true_label in samples:
        original = Image.open(img_path).convert("RGB")

        for rotation in rotations:
            for zoom in zooms:
                image = apply_transformations(original, rotation, zoom)

                start = time.time()

                embedding = embed_image(image)
                results = search(embedding, top_k=top_k)

                elapsed_ms = (time.time() - start) * 1000

                top_results = results["results"]
                predicted_label = top_results[0]["monument_id"]
                confidence = top_results[0]["score"]

                recognized = confidence >= threshold
                top_1_correct = predicted_label == true_label
                top_k_correct = any(r["monument_id"] == true_label for r in top_results)

                score_correct, score_best_wrong, gap = compute_gap(top_results, true_label)

                rows.append({
                    "image": str(img_path),
                    "true_label": true_label,
                    "predicted_label": predicted_label,
                    "rotation": rotation,
                    "zoom": zoom,
                    "confidence": confidence,
                    "recognized": recognized,
                    "top_1_correct": top_1_correct,
                    "top_k_correct": top_k_correct,
                    "score_correct": score_correct,
                    "score_best_wrong": score_best_wrong,
                    "gap": gap,
                    "processing_time_ms": elapsed_ms,
                })

    return rows


def save_csv(rows, output_path):
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not rows:
        return

    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def print_summary(rows):
    n = len(rows)
    top1 = sum(r["top_1_correct"] for r in rows) / n
    topk = sum(r["top_k_correct"] for r in rows) / n
    avg_conf = sum(r["confidence"] for r in rows) / n
    avg_gap = sum(r["gap"] for r in rows) / n
    avg_time = sum(r["processing_time_ms"] for r in rows) / n

    print("===== Evaluation summary =====")
    print(f"Samples: {n}")
    print(f"Top-1 accuracy: {top1:.3f}")
    print(f"Top-k accuracy: {topk:.3f}")
    print(f"Average confidence: {avg_conf:.3f}")
    print(f"Average gap: {avg_gap:.3f}")
    print(f"Average processing time: {avg_time:.1f} ms")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()

    config = load_config(args.config)
    rows = evaluate(config)

    save_csv(rows, config["output"]["results_csv"])
    print_summary(rows)


if __name__ == "__main__":
    main()