# Documentation API de Reconnaissance de Monuments

## Vue d'ensemble

L'API **Monument Recognition** est un service backend FastAPI permettant d'identifier des monuments sur la base d'une photo. Le système combine :
- **DINOv2 (ViT-S/14)** pour l'extraction de vecteurs sémantiques ("embeddings")
- **ChromaDB** pour la recherche vectorielle par similarité cosinus
- **FastAPI** pour l'exposition d'un endpoint HTTP moderne

**Pipeline simplifié :**
```
Photo (JPEG base64) → Embedding DINOv2 → Recherche ChromaDB → Métadonnées monuments.json → Réponse JSON
```

---

## Architecture générale

```
backend/
├── data/
│   ├── raw/                    # Images brutes (format JPEG, mode RGB)
│   └── augmented/              # Images augmentées (rotations ±30°, zooms 1-2x)
├── data_lyon/                  # Source en lecture seule (images originales)
├── embeddings/                 # Base ChromaDB persistée sur disque
├── scripts/
│   ├── prepare_raw.py          # Convertit data_lyon/ → data/raw/
│   ├── build_dataset.py        # Augmente data/raw/ → data/augmented/
│   ├── build_index.py          # Indexe data/augmented/ dans ChromaDB
│   ├── ingest_data.py          # Ingestion unifiée (formatage, augmentation, patchs 3x3, indexation)
│   ├── admin_db.py             # CLI d'administration ChromaDB (CRUD sur les embeddings)
│   ├── inspect_db.py           # Visualise l'état de ChromaDB
│   ├── test_image.py           # Teste une image contre ChromaDB directement
│   └── test_api.py             # Teste l'endpoint HTTP /recognize
├── app/
│   ├── model.py                # Chargement et inférence DINOv2
│   ├── retrieval.py            # Requête ChromaDB, conversion score
│   └── api.py                  # Routeur FastAPI, schémas Pydantic
├── monuments.json              # Métadonnées : nom, description, GPS
├── main.py                     # Point d'entrée serveur
└── requirements.txt            # Dépendances Python
```

---

## Rôle de chaque composant

### 1. `app/model.py` — Extraction des embeddings

**Fonctions principales :**

- **`load_model() → torch.nn.Module`**  
  Charge le modèle DINOv2 ViT-S/14 depuis PyTorch Hub et le met en mode `eval()`.  
  Appelée une seule fois au démarrage.

- **`get_model() → torch.nn.Module`** (Singleton)  
  Retourne toujours la même instance du modèle chargé.  
  Évite de recharger le modèle à chaque requête (économise RAM et GPU).

- **`get_transform() → transforms.Compose`**  
  Retourne le pipeline de preprocessing standardisé :
  - Redimensionne à 256×256
  - Crop centré à 224×224
  - Normalise avec les stats ImageNet
  
  **Point critique :** Utilisée par `build_index.py` ET par les requêtes live. Garantit la cohérence.

- **`embed_image(image: PIL.Image) → np.ndarray`**  
  Converti une image PIL en vecteur embedding :
  1. Applique `get_transform()` (preprocessing)
  2. Passe en forward par le modèle (sans gradient)
  3. Extrait le token CLS (représentation sémantique de l'image)
  4. Normalise L2 (pour cosine similarity cohérente)
  5. Retourne un numpy array de shape `(384,)`

### 2. `app/retrieval.py` — Recherche vectorielle

**Fonctions principales :**

- **`get_collection() → chromadb.Collection`** (Singleton)  
  Ouvre une connexion persistante à la base ChromaDB stockée dans `embeddings/`.  
  Crée la collection "monuments" si elle n'existe pas.  
  Configuration : distance métrique = cosine.

- **`search(embedding: np.ndarray, top_k: int = 1) → dict`**  
  Requête la collection avec un vecteur d'entrée :
  - Retourne les `top_k` résultats les plus proches
  - Convertit la distance brute ChromaDB (∈ [0, 2] pour cosine) en score ∈ [0, 1]
  - Formule : `score = 1.0 - (distance / 2.0)`
  - Lève une `RuntimeError` si la collection est vide (base non construite)

**Métadonnées stockées par document :**
```json
{
  "id": "<monument_id>/<filename_augmented>.jpg",
  "embedding": [float, float, ..., float],  // 384 dimensions
  "metadata": {
    "monument_id": "opera_de_lyon",
    "lat": 45.7678,
    "lng": 4.8358
  }
}
```

### 3. `app/api.py` — Endpoint FastAPI

**Modèles de données (Pydantic) :**

```python
class GPSData(BaseModel):
    lat: float                     # Latitude
    lon: float                     # Longitude (pas "lng")
    accuracy_m: Optional[float]    # Précision GPS en mètres

class RequestMetadata(BaseModel):
    timestamp: Optional[str]       # ISO 8601
    image_width: Optional[int]     # Résolution de l'image source
    image_height: Optional[int]

class RecognizeRequest(BaseModel):
    image: str                     # JPEG encodé en base64
    gps: GPSData                   # Localisation utilisateur
    metadata: Optional[RequestMetadata]

class MonumentGPS(BaseModel):
    lat: float
    lon: float                     # Cohérent avec RecognizeRequest

class RecognizeResponse(BaseModel):
    recognized: bool               # Vrai si score ≥ seuil ET monument existe
    label: Optional[str]           # Nom du monument (de monuments.json)
    description: Optional[str]     # Description du monument
    confidence: float              # Score de similarité ∈ [0, 1]
    monument_id: Optional[str]     # Identifiant interne
    monument_gps: Optional[MonumentGPS]  # Coordonnées du monument
```

**Endpoint `/recognize` — Pipeline complet :**

1. **Décodage base64 → PIL Image**  
   Valide et convertit le payload JSON en image RGB.

2. **Extraction d'embedding**  
   Appelle `embed_image()` du module `model`.

3. **Recherche dans ChromaDB**  
   Appelle `search()` du module `retrieval` pour obtenir `(monument_id, score)`.

4. **Enrichissement avec monuments.json**  
   Charge le fichier une seule fois au démarrage (variable globale).  
   Récupère `name`, `description`, `lat`, `lng` du monument identifié.

5. **Application du seuil de confiance**  
   `recognized = (score >= CONFIDENCE_THRESHOLD) AND (monument trouvé dans JSON)`  
   Seuil par défaut : 0.85, configurable via `CONFIDENCE_THRESHOLD` (variable d'env).

6. **Construction de la réponse**  
   Retourne la structure `RecognizeResponse` au format JSON.

**Gestion des erreurs :**
- `422` : Image base64 invalide ou non décodable
- `500` : Erreur d'embedding ou autre problème serveur
- `503` : ChromaDB vide (base non indexée)

---

## Pipeline de préparation

### 1. `scripts/prepare_raw.py`

Copie et convertit les images de `data_lyon/` vers `data/raw/` :
- Convertit tous les formats (PNG, WebP, JPEG) en JPEG RGB
- Affiche les statistiques (nombre de fichiers, formats rencontrés)
- Ne réécrit pas les fichiers existants

### 2. `scripts/build_dataset.py`

Augmente les images pour améliorer la robustesse du modèle :
- **Rotations** : -30°, -20°, -10°, 0°, +10°, +20°, +30° (fond noir)
- **Zooms** : 1.0x, 1.5x, 2.0x (crop centré à la taille originale)
- **Combinaison** : 7 rotations × 3 zooms = 21 images par source
- Nommage : `<stem>_r<angle>_s<scale>.jpg`

### 3. `scripts/build_index.py`

Indexe toutes les images augmentées dans ChromaDB :
1. Itère sur `data/augmented/<monument_id>/*.jpg`
2. Charge chaque image avec Pillow
3. Calcule son embedding via `embed_image()`
4. Stocke dans ChromaDB avec métadonnées `(monument_id, lat, lng)`
5. Vide la collection avant de reconstruire (si elle existe)
6. Affiche une barre de progression (tqdm)

### 4. `scripts/ingest_data.py` (Nouveau)

Permet une ingestion complète et granulaire en 1 seul appel :
- **Formatage** : conversion RGB.
- **Augmentation** (`--augmentation`) : génère les rotations et zooms.
- **Patchs** (`--patch`) : découpe les images en grilles 3x3.
- **Indexation** : ajoute les documents sans écraser la base existante.
- **Métadonnées** : ajoute le timestamp de l'ingestion et les données GPS.

### 5. `scripts/admin_db.py` (Nouveau)

Interface en ligne de commande pour manipuler la base vectorielle ChromaDB :
- `--visualize` : affiche toutes les métadonnées de la collection.
- `--delete-ids` : supprime des embeddings ciblés par ID.
- `--delete-monuments` : supprime tous les vecteurs associés à des monuments spécifiques.
- `--reset` : supprime totalement la collection et la recrée vierge.

---

## Scripts de test et inspection

### `scripts/inspect_db.py`

Visualise l'état de ChromaDB :
```bash
python scripts/inspect_db.py
```
Affiche le nombre total d'images indexées et un exemple de document.

### `scripts/test_image.py`

Teste une image directement contre ChromaDB (bypass API) :
```bash
python scripts/test_image.py chemin/vers/image.jpg
```
Affiche :
- Dimensions et aperçu du vecteur embedding calculé
- Top 3 des résultats ChromaDB
- Distance brute, score de similarité, monument et fichier correspondant

### `scripts/test_api.py`

Teste l'endpoint HTTP complet `/recognize` :
```bash
python scripts/test_api.py chemin/vers/image.jpg
```
Envoie une requête POST avec image base64, coordonnées GPS et métadonnées.  
Affiche la réponse JSON complète du serveur.

---

## Flux d'exécution complet

### Setup initial (une seule fois)

```bash
# 1. Installer les dépendances
pip install -r requirements.txt

# 2. Préparer les données
python scripts/prepare_raw.py      # data_lyon/ → data/raw/
python scripts/build_dataset.py    # data/raw/ → data/augmented/
python scripts/build_index.py      # data/augmented/ → ChromaDB
```

### Lancer le serveur

```bash
python main.py
# Serveur écoute sur http://localhost:8000
# Swagger UI accessible sur http://localhost:8000/docs
```

### Tester une image

```bash
# Depuis un autre terminal
python scripts/test_api.py mon_image.jpg
```

---

## Décisions d'architecture

| Aspect | Choix | Raison |
|--------|-------|--------|
| **Singletons (modèle + collection)** | Oui | Évite le rechargement à chaque requête ; économise mémoire et temps |
| **Preprocessing centralisé** | `get_transform()` dans `model.py` | Garantit cohérence entre indexation et inférence live |
| **Métadonnées séparées** | ChromaDB = données vectorielles + GPS ; JSON = contenu textuel | JSON modifiable sans recalculer les embeddings ; ChromaDB optimisé pour la recherche |
| **Score normalisé [0, 1]** | `1 - (distance / 2)` | Cosine distance ChromaDB ∈ [0, 2] ; score plus intuitif pour l'utilisateur |
| **Augmentation 7×3** | 21 images par source | Compromis robustesse/espace disque ; couvre rotations courantes et variations d'échelle |
| **Threshold configurable** | Via `os.getenv()` | Permet d'ajuster la rigueur sans modifier le code |

---

## Récapitulatif des formats

**Image entrante :**
```json
{
  "image": "iVBORw0KGgo...AAAASUVORK5CYII=",  // base64
  "gps": { "lat": 45.76, "lon": 4.83, "accuracy_m": 15 },
  "metadata": { "timestamp": "2024-04-28T12:00:00Z" }
}
```

**Réponse reconnue :**
```json
{
  "recognized": true,
  "label": "Opéra de Lyon",
  "description": "Bâtiment historique réaménagé par Jean Nouvel...",
  "confidence": 0.89,
  "monument_id": "opera_de_lyon",
  "monument_gps": { "lat": 45.7678, "lon": 4.8358 }
}
```

**Réponse non reconnue :**
```json
{
  "recognized": false,
  "label": null,
  "description": null,
  "confidence": 0.42,
  "monument_id": null,
  "monument_gps": null
}
```

---

## Améliorations futures (V2+)

- Filtrage par rayon GPS dans ChromaDB (`where` clause sur métadonnées)
- Re-ranking par distance géographique
- Support de multiples modèles (DINOv2 large, comparaison)
- Cache des embeddings utilisateur pour optimisation
- Logging structuré et métriques (prometheus)
