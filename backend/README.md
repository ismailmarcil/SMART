### Initialisation BDD

#### 1. Copier et convertir les images vers data/raw/
python scripts/prepare_raw.py

#### 2. Appliquer les rotations/zooms vers data/augmented/
python scripts/build_dataset.py

#### 3. Calculer les embeddings et alimenter ChromaDB
python scripts/build_index.py

### Test sur 1 image : Visualisation des vecteurs récupérées avec metadata (nom, score, etc.)

Sur backend:

python scripts/test_image.py chemin/vers/photo.jpg

### Test de l'API 

Sur un premier terminal :
cd backend

python main.py

(Le serveur écoutera sur http://localhost:8000)



Sur un second terminal :

pip install requests  # (Au cas où le module minimal ne soit pas installé de base)

python scripts/test_api.py chemin/vers/votre/image/test.jpg