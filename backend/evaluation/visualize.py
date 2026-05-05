import os
import sys
import json
import argparse
import re
from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

def parse_results(filepath: Path):
    """
    Parse le fichier JSON de résultats et retourne un DataFrame pandas.
    """
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)
        
    records = []
    for item in data:
        test_img = item.get("test_image")
        true_monument = item.get("true_monument", {})
        true_id = true_monument.get("id")
        
        # S'assurer que les données viennent bien de --detailed-eval
        recognized = item.get("recognized_monuments", [])
        if not recognized:
            # Fallback si format simple (pas detailed-eval)
            rec_single = item.get("recognized_monument")
            if rec_single and rec_single.get("id"):
                recognized = [rec_single]
                
        # Extraction du score du premier correct, et premier incorrect
        first_correct_score = None
        first_incorrect_score = None
        
        # Pour top-k accuracy
        rank_correct = None
        
        # Pour la matrice de confusion (top 1 pred)
        top1_pred_id = recognized[0]["monument_id"] if recognized else None
        
        for idx, rec in enumerate(recognized):
            pred_id = rec.get("monument_id")
            score = rec.get("score", 0.0)
            
            if pred_id == true_id:
                if first_correct_score is None:
                    first_correct_score = score
                if rank_correct is None:
                    rank_correct = idx + 1
            else:
                if first_incorrect_score is None:
                    first_incorrect_score = score
                    
        records.append({
            "test_image": test_img,
            "true_id": true_id,
            "top1_pred_id": top1_pred_id,
            "first_correct_score": first_correct_score,
            "first_incorrect_score": first_incorrect_score,
            "rank_correct": rank_correct,
            "k_max": len(recognized)
        })
        
    return pd.DataFrame(records)


def generate_graphs(df: pd.DataFrame, output_dir: Path, timestamp: str):
    """
    Génère et sauvegarde tous les graphiques d'analyse dans le dossier output_dir.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Configuration globale Seaborn
    sns.set_theme(style="whitegrid")
    
    # 1. Graphe 1 : Évaluation du seuil de score (Histogramme)
    plt.figure(figsize=(10, 6))
    
    correct_scores = df["first_correct_score"].dropna()
    incorrect_scores = df["first_incorrect_score"].dropna()
    
    if not correct_scores.empty or not incorrect_scores.empty:
        min_score = min(
            correct_scores.min() if not correct_scores.empty else 1.0,
            incorrect_scores.min() if not incorrect_scores.empty else 1.0
        )
        # Arrondir au centième inférieur pour le premier bin
        min_score_bin = np.floor(min_score * 100) / 100
        bins = np.arange(min_score_bin, 1.01, 0.01)
    else:
        bins = np.arange(0, 1.01, 0.01)
    
    plt.hist(correct_scores, bins=bins, color='green', alpha=0.5, label='Reconnaissance (1er correct)', edgecolor='black')
    plt.hist(incorrect_scores, bins=bins, color='red', alpha=0.5, label='Non reconnaissance (1er incorrect)', edgecolor='black')
    
    # Moyennes
    if len(correct_scores) > 0:
        mean_corr = correct_scores.mean()
        plt.axvline(mean_corr, color='darkgreen', linestyle='dashed', linewidth=2, label=f'Moyenne Correct ({mean_corr:.2f})')
    if len(incorrect_scores) > 0:
        mean_incorr = incorrect_scores.mean()
        plt.axvline(mean_incorr, color='darkred', linestyle='dashed', linewidth=2, label=f'Moyenne Incorrect ({mean_incorr:.2f})')
        
    plt.title("Distribution des scores : Reconnaissance vs Non Reconnaissance")
    plt.xlabel("Score de similarité")
    plt.ylabel("Nombre d'images")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_dir / f"1_histogram_scores_{timestamp}.png", dpi=300)
    plt.close()
    
    # 2. Matrice de confusion
    plt.figure(figsize=(12, 10))
    conf_matrix = pd.crosstab(df['true_id'], df['top1_pred_id'], dropna=False)
    
    sns.heatmap(conf_matrix, annot=True, fmt='d', cmap='Blues')
    plt.title("Matrice de Confusion (Top-1)")
    plt.xlabel("Monument Prédit")
    plt.ylabel("Vrai Monument")
    plt.xticks(rotation=45, ha='right')
    plt.yticks(rotation=0)
    plt.tight_layout()
    plt.savefig(output_dir / f"2_confusion_matrix_{timestamp}.png", dpi=300)
    plt.close()
    
    # 3. Précision par monument
    plt.figure(figsize=(12, 6))
    df['is_correct_top1'] = df['true_id'] == df['top1_pred_id']
    accuracy_per_monument = df.groupby('true_id')['is_correct_top1'].mean() * 100
    
    accuracy_per_monument.sort_values(ascending=False).plot(kind='bar', color='skyblue', edgecolor='black')
    plt.title("Précision (Top-1) par Monument")
    plt.xlabel("Monument")
    plt.ylabel("Précision (%)")
    plt.ylim(0, 105)
    plt.xticks(rotation=45, ha='right')
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig(output_dir / f"3_accuracy_per_monument_{timestamp}.png", dpi=300)
    plt.close()
    
    # 4. Croissance de l'accuracy Top-K
    plt.figure(figsize=(8, 5))
    max_k = df['k_max'].max()
    if pd.isna(max_k) or max_k < 1:
        max_k = 1
    max_k = int(max_k)
    
    top_k_accuracies = []
    for k in range(1, max_k + 1):
        # Considéré correct si le rang du correct est <= k
        acc = (df['rank_correct'] <= k).mean() * 100
        top_k_accuracies.append(acc)
        
    plt.plot(range(1, max_k + 1), top_k_accuracies, marker='o', linestyle='-', color='purple', linewidth=2)
    plt.title("Croissance de l'Accuracy en fonction du Top-K")
    plt.xlabel("Top-K")
    plt.ylabel("Accuracy globale (%)")
    plt.ylim(0, 105)
    plt.xticks(range(1, max_k + 1))
    plt.grid(True, linestyle='--', alpha=0.7)
    plt.tight_layout()
    plt.savefig(output_dir / f"4_topk_accuracy_{timestamp}.png", dpi=300)
    plt.close()
    
    # 5. Distribution des scores par monument (Boxplot)
    plt.figure(figsize=(12, 6))
    # On ne prend que les scores des bonnes reconnaissances
    df_correct = df.dropna(subset=['first_correct_score'])
    
    if not df_correct.empty:
        sns.boxplot(x='true_id', y='first_correct_score', data=df_correct, hue='true_id', legend=False, palette='Set2')
        plt.title("Distribution des scores de reconnaissance correcte par Monument")
        plt.xlabel("Monument")
        plt.ylabel("Score de similarité (Correct)")
        
        # Ajustement de la limite de l'axe des scores (qui est l'axe vertical Y)
        min_score_val = df_correct['first_correct_score'].min()
        plt.ylim(max(0, min_score_val - 0.02), 1)
        
        plt.xticks(rotation=45, ha='right')
    else:
        plt.title("Aucune reconnaissance correcte trouvée.")
        
    plt.tight_layout()
    plt.savefig(output_dir / f"5_score_distribution_{timestamp}.png", dpi=300)
    plt.close()

def main():
    parser = argparse.ArgumentParser(description="Génère des visualisations à partir d'un fichier results.json de l'évaluation détaillée.")
    parser.add_argument("result_file", type=str, help="Nom ou chemin du fichier json (ex: result_0504_101555.json)")
    
    args = parser.parse_args()
    
    filepath = Path(args.result_file)
    if not filepath.exists():
        # Essayer de trouver dans evaluation/results/ ou dans le dossier courant
        base_dir = Path(__file__).resolve().parent
        alt_path = base_dir / "results" / filepath.name
        if alt_path.exists():
            filepath = alt_path
        else:
            print(f"Erreur : Le fichier {filepath} n'existe pas.")
            sys.exit(1)
            
    # Extraction du timestamp du nom de fichier
    # Format attendu : result_MMDD_HHMMSS.json
    match = re.search(r'result_(.*)\.json', filepath.name)
    timestamp = match.group(1) if match else "unknown"
    
    print(f"Analyse du fichier : {filepath}")
    
    df = parse_results(filepath)
    if df.empty:
        print("Erreur : Aucune donnée exploitable trouvée dans le fichier JSON.")
        sys.exit(1)
        
    base_dir = Path(__file__).resolve().parent
    output_dir = base_dir / "graphs" / f"graph_{timestamp}"
    
    print(f"Génération des graphiques dans : {output_dir}")
    generate_graphs(df, output_dir, timestamp)
    print("Génération terminée avec succès !")

if __name__ == "__main__":
    main()
