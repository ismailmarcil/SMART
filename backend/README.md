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


### Évaluation de la latence

Chaque requête de reconnaissance génère automatiquement un fichier de log JSON dans le dossier logs/, contenant les temps d’exécution détaillés des différentes étapes du pipeline.

Le script analyse_latency.py permet de calculer les statistiques moyennes à partir de l’ensemble de ces logs.

### Depuis le dossier backend : 

```bash
python logs/analyse_latency.py logs
```

Le script affiche :

1. le nombre de logs analysés
2. la taille moyenne de la base vectorielle
3. le nombre de requêtes avec ou sans GPS
4. le temps total moyen
5. les statistiques de chaque étape du pipeline (moyenne, min, max)

*Signification des principales étapes :*

- `image_decode` : décodage de l’image reçue par l’API.
- `image_preprocessing` : resize, crop et normalisation de l’image avant inférence.
- `dino_forward` : passage de l’image dans DINOv2 pour générer l’embedding.
- `embedding_normalization` : normalisation du vecteur d’embedding.
- `embedding_total` : temps total de génération de l’embedding.
- `retrieval_search` : recherche par similarité dans ChromaDB.
- `metadata_enrichment` : récupération des métadonnées du monument reconnu.
- `result_formatting` : construction de la réponse finale de l’API.
- `get_model` : chargement initial du modèle DINOv2 en mémoire.
- `get_transform` : chargement de la pipeline de transformations d’image.

### Pour chaque étape :

- `moyenne` correspond au temps moyen observé ;
- `min` et `max` correspondent aux temps extrêmes mesurés ;
- `n` correspond au nombre de requêtes prises en compte pour cette étape.

Les logs incluant le chargement initial du modèle (`get_model`) sont automatiquement ignorés lors du calcul des statistiques afin d’obtenir des mesures représentatives d’un usage normal du système.