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
