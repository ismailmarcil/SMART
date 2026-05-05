### Installation des dépendances

#### Activation de l'environnement virtuel

Depuis Plateforme/backend :

```bash
python -m venv .venv # (une seule fois)
.venv\Scripts\Activate.ps1
```
Installation des dépendances:

```bash

pip install -r requirements.txt
```

### Initialisation BDD

L'ingestion unifiée des données permet de parser un dossier (ex: `data_lyon`), formater en mémoire, augmenter les images, extraire les patchs et populer ChromaDB en un seul appel (sans écraser la base existante) :
```bash
python data_pipeline/ingest_data.py data_lyon --augmentation --patch
```
*Options utiles :*
- `--augmentation` : génère des rotations et zooms.
- `--patch` : découpe en grille 3x3.
- `--save-output-dir` : sauvegarde les transformations sur disque (ex: `data/augmented/2024.../`).

### Administration de la BDD (CLI)
Le script `admin_db.py` permet de manipuler facilement la base vectorielle :
```bash
# Visualiser tous les vecteurs et métadonnées
python data_pipeline/admin_db.py --visualize

# Supprimer par identifiants
python data_pipeline/admin_db.py --delete-ids ID_1 ID_2

# Supprimer par monuments
python data_pipeline/admin_db.py --delete-monuments opera_de_lyon

# Réinitialiser complètement la base
python data_pipeline/admin_db.py --reset
```

### Test sur 1 image :
Visualisation des vecteurs récupérées avec metadata (nom, score, etc.)

Sur backend:
```
python tests/test_image.py chemin/vers/photo.jpg
```

### Test de l'API 

Sur un premier terminal :
```

cd backend

python main.py
```

(Le serveur écoutera sur http://localhost:8000)



Sur un second terminal :
```

pip install requests  # (Au cas où le module minimal ne soit pas installé de base)

python tests/test_api.py chemin/vers/votre/image/test.jpg
```

### Évaluation du modèle

Le script `evaluate.py` permet d'évaluer les performances du modèle de reconnaissance. Il va réinitialiser la base de données vectorielle, ingérer une proportion des images, puis tester la reconnaissance sur les images restantes.

```bash
# Lancer une évaluation avec 80% des images ingérées, sans augmentation ni filtrage GPS :
python evaluation/evaluate.py data_lyon

# Lancer une évaluation avec augmentation, patch et 70% des images en base, ainsi que le filtre GPS activé pour le test :
python evaluation/evaluate.py data_lyon --proportion 70 --augmentation --patch --filter-gps
```

*Options utiles :*
- `--proportion` : pourcentage d'images de chaque monument à insérer dans la base (défaut 80%). Le reste (20%) sert de base de test.
- `--augmentation` : génère des rotations et zooms lors de l'ingestion.
- `--patch` : découpe les images en grille 3x3 lors de l'ingestion.
- `--filter-gps` : simule le filtrage par GPS lors de l'évaluation (désactivé par défaut).
- `--detailed-eval` : active l'évaluation détaillée qui enregistre les `top_k` résultats pour chaque test (désactivé par défaut).
- `--top_k` : nombre de résultats à récupérer pour `--detailed-eval` (défaut 1).
- `--patch_test` : découpe les images de test en patch 3x3 et teste chaque patch individuellement (désactivé par défaut).
- `--augmentation_test` : applique des augmentations (rotation, zoom) aux images de test avant la reconnaissance (désactivé par défaut).
- `--save-output-dir` : sauvegarde les images générées pendant l'évaluation dans un sous-dossier (avec structure `database` et `tests`). Les images non reconnues sont préfixées par `X_`.

Les résultats détaillés (vrai monument vs prédit) de chaque exécution sont enregistrés sous la forme `evaluation/results/result_MMDD_HHMMSS.json`. Un résumé est également ajouté au fichier `evaluation/logs.txt`.

### Visualisation des résultats

Le script `visualize.py` permet de générer des graphiques d'analyse à partir d'un fichier de résultats détaillé (`--detailed-eval` requis lors de l'évaluation). 

```bash
# Générer les graphiques pour un fichier de résultat spécifique
python evaluation/visualize.py result_0504_101555.json
```

Il crée un sous-dossier `evaluation/graphs/graph_TIMESTAMP/` contenant :
1. L'histogramme des scores (reconnaissance vs non-reconnaissance) avec leurs moyennes.
2. La matrice de confusion du Top-1.
3. La précision Top-1 par monument.
4. La courbe de croissance de l'accuracy en fonction du Top-K.
5. La distribution (boxplot) des scores corrects par monument.
