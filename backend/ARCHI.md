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
│   └── build_index.py    # génère et stocke les embeddings dans Chroma
├── app/
│   ├── model.py          # chargement DINOv2, fonction embed_image()
│   ├── retrieval.py      # requête ChromaDB, retourne top-k résultats
│   └── api.py            # serveur FastAPI, expose POST /recognize
├── monuments.json        # métadonnées : id, nom, description, gps
└── requirements.txt
```

## Choix du modèle DINOv2

- Modèle : ViT-S/14

- Résolution : 224x224


## ChromaDB + similarité cosinus

- Les embeddings DINOv2 ne sont **pas normalisés par défaut** → normalise-les avant stockage (`F.normalize(embedding, dim=-1)`) pour que la similarité cosinus soit cohérente

- **Filtre GPS** : avec seulement 10 monuments sur Lyon, le filtre GPS est optionnel en V1. Tu peux le simuler avec un `where` ChromaDB sur les métadonnées, mais ce n'est pas le point critique au départ.




---

## Contrat API (à aligner avec le frontend)

```
POST /recognize
Content-Type: multipart/form-data

Body:
  image: <fichier image>
  latitude: float
  longitude: float
  accuray_m: float # facultatif : donne la précision en mètres
  timestamp: time


Response 200:
{
  "recognized": bool,
  "monument_id": "string",
  "label": "string",
  "description": "string",
  "confidence": float,      # score similarité cosinus [0, 1]
  "monument_gps": { "lat": float, "lng": float }
}
```

FastAPI est le bon choix ici : simple, async, génère la doc automatiquement.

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