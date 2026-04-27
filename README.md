# (c'est quoi le nom de l'appli les stuffs ?)

Application mobile de visite interactive de ville. Pointez votre téléphone vers un bâtiment : son nom et sa description s'affichent en temps réel sur le flux vidéo.

---

## Comment ça marche

```
Téléphone (Expo Go)                  Ordinateur (réseau local)
─────────────────────                ─────────────────────────
Flux caméra en continu
  │
  ├─ Capture image (chaque x s)
  ├─ Resize → 448×448 px
  ├─ + GPS               
  └─ Envoi HTTP     POST /recognize ──▶  FastAPI 
                                        ├─ DINOv2 embedding
                                        ├─ ChromaDB (filtré GPS)                                    
                                        └─ Score cosinus→ label                       
                    ◀── label + score

Overlay affiché 
sur la vidéo                                 
  │
```

---

## Structure du repo

```
smart/
├── mobile/          # App React Native (Expo Go)
├── backend/         # API Python (FastAPI + DINOv2)
├── data/            # Catalogue d'images + scripts d'ingestion
├── api-contract.md  # Contrat d'interface front ↔ back (source de vérité)
└── README.md
```

---

## Prérequis

| Outil | Version min | Vérification |
|---|---|---|
| Node.js | 18+ | `node --version` |
| Python | 3.10+ | `python --version` |
| Expo CLI | dernière | `npx expo --version` |
| Application Expo Go | dernière | iOS / Android |

Téléphone et ordinateur doivent être **sur le même réseau Wi-Fi**.

---

## Installation

### 1. Cloner le repo

```bash
git clone https://github.com/ismailmarcil/SMART.git
cd cityscope
```

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
```

Lancer le serveur :

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

> `--host 0.0.0.0` est indispensable pour que le téléphone puisse joindre le serveur sur le réseau local.

Vérifier que le serveur tourne :

```bash
curl http://localhost:8000/health
# {"status": "ok"}
```

### 3. Application mobile

```bash
cd mobile
npm install
```

Copier l'IP de l'ordinateur dans la config :

```bash
# mobile/src/config.ts
export const API_BASE_URL = 'http://<IP_DE_VOTRE_ORDI>:8000';
```

> Pour trouver votre IP locale : `ipconfig` (Windows) ou `ifconfig | grep inet` (Mac/Linux).

Lancer l'app :

```bash
npx expo start
```

Scanner le QR code avec l'application Expo Go sur votre téléphone.

### 4. Catalogue de données

```bash
cd data
python ingest.py --folder ./images --collection cityscope
```

Les images doivent être au format `448×448 px JPEG` et accompagnées d'un fichier `labels.csv` :

```csv
filename,label,monument_id,lat,lon
batiment_a_01.jpg,Bâtiment A — INSA Lyon,insa-batA-001,45.7813,4.8716
batiment_a_02.jpg,Bâtiment A — INSA Lyon,insa-batA-001,45.7813,4.8716
```

---

## Utilisation

1. Lancer le backend (`uvicorn ...`)
2. Lancer l'app mobile (`npx expo start`)
3. Scanner le QR code avec Expo Go
4. Pointer la caméra vers un bâtiment du catalogue
5. Le label s'affiche en overlay sur le flux vidéo

**Conseils pour une bonne reconnaissance :**
- Vue de face, angle inférieur à 30° par rapport à la façade
- Bâtiment occupant au moins 60 % du cadre
- Bonne luminosité — éviter le contre-jour

---

## Contrat API

Le contrat complet (format des requêtes, réponses, codes d'erreur, exemples de code) est dans [`api-contract.md`](./api-contract.md).

Résumé :

```
GET  /health       → {"status": "ok"}
POST /recognize    → {"recognized": bool, "label": str, "confidence": float, ...}
POST /contribute   → {"status": "ok", "contribution_id": str}   (sprint 2)
```

---

## Stack technique

| Couche | Technologie | Rôle |
|---|---|---|
| Mobile | React Native + Expo Go | Capture, UI, overlay |
| Backend | Python — FastAPI | API REST, orchestration |
| Modèle | DINOv2 (ViT-S/14) | Embeddings visuels |
| Base vectorielle | ChromaDB | Recherche par similarité + filtre GPS |
| Transport | JSON + base64 | Image → backend |

---

## Développement

### Lancer les tests backend

```bash
cd backend
pytest
```

### Simuler une requête sans téléphone

```bash
curl -X POST http://localhost:8000/recognize \
  -H "Content-Type: application/json" \
  -d '{
    "image": "'$(base64 -w0 data/images/test.jpg)'",
    "gps": {"lat": 45.7813, "lon": 4.8716},
    "metadata": {"timestamp": "2024-01-15T10:00:00Z", "image_width": 448, "image_height": 448}
  }'
```

### Variables d'environnement backend

| Variable | Défaut | Description |
|---|---|---|
| `CONFIDENCE_THRESHOLD` | `0.75` | Score minimum pour considérer une reconnaissance valide |
| `GPS_RADIUS_M` | `500` | Rayon de filtrage GPS en mètres |
| `CHROMA_COLLECTION` | `cityscope` | Nom de la collection ChromaDB |
| `PORT` | `8000` | Port d'écoute du serveur |

Créer un fichier `backend/.env` pour les surcharger localement.

---

## Contribuer au catalogue

Il est possible d'enrichir le catalogue directement depuis l'application (fonctionnalité crowdsourcing — sprint 2) ou manuellement :

1. Prendre des photos du bâtiment (minimum 5, angles variés)
2. Les nommer `<monument_id>_<index>.jpg` et les redimensionner à 448×448 px
3. Ajouter les lignes correspondantes dans `data/labels.csv`
4. Relancer `python data/ingest.py`




## Équipe

Isma le goat et un hexanome 

