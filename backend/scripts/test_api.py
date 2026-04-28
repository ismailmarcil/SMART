import sys
import base64
import requests
import json
from pathlib import Path

def test_api(image_path: str, url: str = "http://localhost:8000/recognize"):
    print(f"Test de l'endpoint : {url}")
    print(f"Image chargée : {image_path}")
    
    if not Path(image_path).exists():
        print("Erreur : Le fichier image n'existe pas.")
        sys.exit(1)
        
    # 1. Encodage de l'image en base64
    with open(image_path, "rb") as f:
        image_bytes = f.read()
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")
    
    # 2. Construction du payload selon le contrat API
    payload = {
        "image": image_b64,
        "gps": {
            "lat": 45.760,  # Coordonnées fictives (centre de Lyon environ)
            "lon": 4.830,
            "accuracy_m": 15.0
        },
        "metadata": {
            "timestamp": "2024-04-28T12:00:00Z"
        }
    }
    
    # 3. Envoi de la requête POST
    print("Envoi de la requête en cours...")
    try:
        response = requests.post(url, json=payload)
        response.raise_for_status()  # Lève une exception si HTTP != 200
        
        # 4. Affichage du résultat
        result = response.json()
        print("\n--- RÉPONSE DE L'API ---")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        
    except requests.exceptions.RequestException as e:
        print(f"\nErreur lors de l'appel à l'API : {e}")
        if e.response is not None:
            print("Détails :", e.response.text)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_api.py <chemin_vers_image>")
        sys.exit(1)
        
    img_path = sys.argv[1]
    
    # Vous pouvez surcharger l'URL si besoin via un second argument
    api_url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000/recognize"
    
    test_api(img_path, api_url)
