import argparse
import json
from pathlib import Path
from collections import defaultdict


def load_log_file(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# def analyze_logs(log_dir: Path):
#     step_durations = defaultdict(list)
#     total_durations = []
#     db_sizes = []
#     gps_values = []

#     json_files = list(log_dir.glob("*.json"))

#     if not json_files:
#         print(f"Aucun fichier JSON trouvé dans {log_dir}")
#         return

#     for file_path in json_files:
#         try:
#             log = load_log_file(file_path)

#             total_durations.append(log.get("total_duration_ms", 0.0))

#             if "db_size" in log:
#                 db_sizes.append(log["db_size"])

#             if "gps_enabled" in log:
#                 gps_values.append(log["gps_enabled"])

#             for step in log.get("steps", []):
#                 name = step.get("name")
#                 duration = step.get("duration_ms")

#                 if name is not None and duration is not None:
#                     step_durations[name].append(duration)

#         except Exception as e:
#             print(f"Erreur lors de la lecture de {file_path}: {e}")

#     print("\n===== Synthèse des logs de latence =====")
#     print(f"Nombre de fichiers analysés : {len(json_files)}")

#     if db_sizes:
#         print(f"Taille moyenne de la base : {sum(db_sizes) / len(db_sizes):.1f} documents")

#     if gps_values:
#         gps_on = sum(1 for v in gps_values if v)
#         gps_off = len(gps_values) - gps_on
#         print(f"GPS activé : {gps_on} requêtes")
#         print(f"GPS désactivé : {gps_off} requêtes")

#     if total_durations:
#         avg_total = sum(total_durations) / len(total_durations)
#         print(f"\nTemps total moyen : {avg_total:.2f} ms")

#     print("\nMoyenne par étape :")
#     for step_name, durations in sorted(step_durations.items()):
#         avg = sum(durations) / len(durations)
#         min_val = min(durations)
#         max_val = max(durations)

#         print(
#             f"- {step_name:<25} "
#             f"moyenne = {avg:>8.2f} ms | "
#             f"min = {min_val:>8.2f} ms | "
#             f"max = {max_val:>8.2f} ms | "
#             f"n = {len(durations)}"
#         )

def analyze_logs(log_dir: Path):
    step_durations = defaultdict(list)
    total_durations = []
    db_sizes = []
    gps_values = []

    json_files = list(log_dir.glob("*.json"))

    if not json_files:
        print(f"Aucun fichier JSON trouvé dans {log_dir}")
        return

    analyzed_count = 0
    skipped_warmup_count = 0

    for file_path in json_files:
        try:
            log = load_log_file(file_path)

            # Ignorer les logs où le modèle a été chargé
            # Ces logs correspondent à une latence à froid, non représentative.
            skip_log = False
            for step in log.get("steps", []):
                if step.get("name") == "get_model" and step.get("duration_ms", 0) > 0:
                    skip_log = True
                    break

            if skip_log:
                skipped_warmup_count += 1
                continue

            analyzed_count += 1

            total_durations.append(log.get("total_duration_ms", 0.0))

            if "db_size" in log:
                db_sizes.append(log["db_size"])

            if "gps_enabled" in log:
                gps_values.append(log["gps_enabled"])

            for step in log.get("steps", []):
                name = step.get("name")
                duration = step.get("duration_ms")

                if name is not None and duration is not None:
                    step_durations[name].append(duration)

        except Exception as e:
            print(f"Erreur lors de la lecture de {file_path}: {e}")

    print("\n===== Synthèse des logs de latence =====")
    print(f"Nombre de fichiers trouvés : {len(json_files)}")
    print(f"Nombre de fichiers analysés : {analyzed_count}")
    print(f"Logs ignorés car chargement du modèle : {skipped_warmup_count}")

    if db_sizes:
        print(f"Taille moyenne de la base : {sum(db_sizes) / len(db_sizes):.1f} documents")

    if gps_values:
        gps_on = sum(1 for v in gps_values if v)
        gps_off = len(gps_values) - gps_on
        print(f"GPS activé : {gps_on} requêtes")
        print(f"GPS désactivé : {gps_off} requêtes")

    if total_durations:
        avg_total = sum(total_durations) / len(total_durations)
        print(f"\nTemps total moyen : {avg_total:.2f} ms")

    print("\nMoyenne par étape :")
    for step_name, durations in sorted(step_durations.items()):
        avg = sum(durations) / len(durations)
        min_val = min(durations)
        max_val = max(durations)

        print(
            f"- {step_name:<25} "
            f"moyenne = {avg:>8.2f} ms | "
            f"min = {min_val:>8.2f} ms | "
            f"max = {max_val:>8.2f} ms | "
            f"n = {len(durations)}"
        )

def main():
    parser = argparse.ArgumentParser(
        description="Analyse un dossier de logs JSON et calcule les moyennes de latence."
    )
    parser.add_argument(
        "log_dir",
        type=str,
        help="Chemin vers le dossier contenant les fichiers JSON de logs.",
    )

    args = parser.parse_args()
    log_dir = Path(args.log_dir)

    if not log_dir.exists():
        print(f"Erreur : le dossier {log_dir} n'existe pas.")
        return

    analyze_logs(log_dir)


if __name__ == "__main__":
    main()