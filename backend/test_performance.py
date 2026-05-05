"""
Script de test pour évaluer les performances du pipeline de reconnaissance.
Lance le serveur FastAPI et envoie quelques requêtes pour mesurer les latences.
"""

import requests
import base64
import json
import time
import sys
from pathlib import Path
from PIL import Image
import io

# Chemins
BACKEND_URL = "http://localhost:8000"
TEST_IMAGES_DIR = Path(__file__).resolve().parent / "data" / "test"

def load_test_image(monument_name: str) -> str:
    """Charge une image de test et la convertit en base64."""
    # Chercher une image dans le répertoire test
    monument_dir = TEST_IMAGES_DIR / monument_name
    if not monument_dir.exists():
        print(f"⚠ Dossier {monument_name} non trouvé dans {TEST_IMAGES_DIR}")
        return None
    
    images = list(monument_dir.glob("*.jpg")) + list(monument_dir.glob("*.jpeg")) + list(monument_dir.glob("*.png"))
    if not images:
        print(f"⚠ Pas d'images trouvées dans {monument_dir}")
        return None
    
    image_path = images[0]
    print(f"  📷 Utilisant: {image_path.name}")
    
    with open(image_path, "rb") as f:
        image_b64 = base64.b64encode(f.read()).decode("utf-8")
    
    return image_b64

def test_recognize_with_gps():
    """Test la reconnaissance avec GPS activé."""
    print("\n" + "="*70)
    print("TEST 1: Reconnaissance AVEC GPS activé")
    print("="*70)
    
    image_b64 = load_test_image("bat_bs")
    if not image_b64:
        print("❌ Pas d'image disponible")
        return
    
    payload = {
        "image": image_b64,
        "gps": {
            "lat": 45.7640,
            "lon": 4.8357,
            "accuracy_m": 10
        },
        "metadata": {
            "timestamp": time.time(),
            "image_width": 1920,
            "image_height": 1440
        }
    }
    
    try:
        print("\n🚀 Envoi de la requête...")
        response = requests.post(f"{BACKEND_URL}/recognize", json=payload, timeout=60)
        print(f"\n✅ Réponse reçue (HTTP {response.status_code})")
        print(f"Résultat: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    except Exception as e:
        print(f"❌ Erreur: {e}")

def test_recognize_without_gps():
    """Test la reconnaissance sans GPS (désactivé)."""
    print("\n" + "="*70)
    print("TEST 2: Reconnaissance SANS GPS (filtre désactivé)")
    print("="*70)
    
    image_b64 = load_test_image("bat_gen")
    if not image_b64:
        print("❌ Pas d'image disponible")
        return
    
    payload = {
        "image": image_b64,
        # Pas de GPS → filtre désactivé
        "metadata": {
            "timestamp": time.time(),
            "image_width": 1920,
            "image_height": 1440
        }
    }
    
    try:
        print("\n🚀 Envoi de la requête...")
        response = requests.post(f"{BACKEND_URL}/recognize", json=payload, timeout=60)
        print(f"\n✅ Réponse reçue (HTTP {response.status_code})")
        print(f"Résultat: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    except Exception as e:
        print(f"❌ Erreur: {e}")

def main():
    print("\n" + "="*70)
    print("🎬 ÉVALUATION DES PERFORMANCES — Script de Test")
    print("="*70)
    print(f"\nURL Backend: {BACKEND_URL}")
    print(f"Répertoire test images: {TEST_IMAGES_DIR}")
    
    # Vérifier que le serveur est actif
    try:
        resp = requests.get(f"{BACKEND_URL}/health", timeout=5)
        if resp.status_code == 200:
            print("✅ Serveur backend actif")
        else:
            print(f"⚠ Serveur répond avec {resp.status_code}")
    except Exception as e:
        print(f"❌ Impossible de contacter le serveur: {e}")
        print("\n💡 Conseil: Lance le serveur avec `python main.py`")
        return
    
    # Lancer les tests
    test_recognize_with_gps()
    time.sleep(1)
    test_recognize_without_gps()
    
    print("\n" + "="*70)
    print("✅ Tests complétés!")
    print("📁 Vérifiez les logs dans le dossier: backend/logs/")
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
