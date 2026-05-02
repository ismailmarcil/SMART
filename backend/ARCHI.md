# Architecture backend + fonctionnalités

## Architecture de code recommandée

```
backend/
├── data/
│   ├── raw/              # images originales par monument
│   └── augmented/        # images après rotation/scaling
├── embeddings/           # ChromaDB persisté ici
├── scripts/
│   ├── build_dataset.py  # augmentation (rotations ±30°, scales 1-2x)
│   ├── build_index.py    # génère et stocke les embeddings dans Chroma
│   ├── ingest_data.py    # nouveau script unifié d'ingestion (formatage, augmentation, patchs 3x3, indexation avec timestamp)
│   └── admin_db.py       # outil CLI pour administrer ChromaDB (visualisation, suppression, réinitialisation)
├── app/
│   ├── model.py          # chargement DINOv2, fonction embed_image()
│   ├── retrieval.py      # requête ChromaDB, retourne top-k résultats
│   └── api.py            # serveur FastAPI, expose POST /recognize
├── monuments.json        # métadonnées : id, nom, description, gps
└── requirements.txt
```

## Choix du modèle DINOv2

- Modèle : ViT-S/14

- Résolution : 224x224 (patchs de 14x14 ou 16x16)


## ChromaDB + similarité cosinus

- Les embeddings DINOv2 ne sont **pas normalisés par défaut** → normalise-les avant stockage (`F.normalize(embedding, dim=-1)`) pour que la similarité cosinus soit cohérente

- **Filtre GPS** : avec seulement 10 monuments sur Lyon, le filtre GPS est optionnel en V1. Tu peux le simuler avec un `where` ChromaDB sur les métadonnées, mais ce n'est pas le point critique au départ.




---

## Contrat API

Encodage : JSON (Content-Type: application/json). L'image est encodée en base64.

POST /recognize

Requête :
```json
{
  "image": "<string — image JPEG encodée en base64>",
  "gps": {
    "lat": 48.8566,
    "lon": 2.3522,
    "accuracy_m": 15.0
  },
  "metadata": {
    "timestamp": "2024-01-15T10:30:00Z",
    "image_width": 448,
    "image_height": 448
  }
}
```

Réponse si reconnu (200 OK) :
```json
{
  "recognized": true,
  "label": "Bâtiment A — INSA Lyon",
  "description": "Bâtiment principal des 1A.",
  "confidence": 0.91,
  "monument_id": "insa-batA-001",
  "monument_gps": { "lat": 45.7813, "lon": 4.8716 }
}
```

Réponse si non reconnu (200 OK) :
```json
{
  "recognized": false,
  "label": null,
  "description": null,
  "confidence": 0.34,
  "monument_id": null,
  "monument_gps": null
}
```

FastAPI est le bon choix ici : simple, async, génère la doc automatiquement.


## Structure monuments.json

```json
{
  "<monument_id>": {
    "name": "<nom affiché>",
    "description": "<texte affiché à l'utilisateur>",
    "gps": { "lat": <float>, "lng": <float> }
  }
}
```

Les IDs sont des slugs lisibles correspondant aux noms de dossiers dans data/raw/.


---

## Approche pour la mise en place

**Ordre recommandé :**

1. **Collecter ~10-20 images par monument** (campus INSA si tu veux itérer vite, puis Lyon). C'est le point bloquant le plus tôt.
2. `build_dataset.py` : rotations ±30° par pas de 10°, scaling → multiplier par ~7x le dataset
3. `build_index.py` : embedder tout, stocker dans Chroma
4. Tester la retrieval en script Python avant d'exposer l'API
5. Wrapper dans FastAPI une fois la retrieval validée

**Piège à éviter** : ne pas commencer par l'API avant d'avoir validé que DINOv2 discrimine bien tes monuments. Fais d'abord un script de test qui prend une image et retourne le top-3. Si le monument correct est dans le top-3 sur tes images de test, l'approche fonctionne.


## A ajouter dans périmètre V1

- **Seuil de confiance** : si le score cosinus est sous ~0.7, retourner `"monument non reconnu"` plutôt qu'un faux positif
- **Preprocessing uniforme** : même pipeline crop/resize entre build_index et la requête live (sinon les embeddings ne sont pas comparables)
- **monuments.json** : prévoir dès maintenant la structure des métadonnées pour ne pas refactorer l'API plus tard