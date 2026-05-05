import argparse
import sys
import json
from pathlib import Path

# Ajouter le backend au sys.path pour les imports absolus
base_dir = Path(__file__).resolve().parent.parent
sys.path.append(str(base_dir))

from app.retrieval import delete_embeddings, reset_db, visualize_embeddings

def main():
    parser = argparse.ArgumentParser(description="Outil d'administration pour la base de données vectorielle ChromaDB.")
    
    # Groupe d'arguments mutuellement exclusifs pour définir l'action principale
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--visualize", action="store_true", help="Affiche les métadonnées de tous les embeddings de la base.")
    group.add_argument("--delete-ids", nargs='+', metavar='ID', help="Supprime les embeddings ayant les identifiants fournis.")
    group.add_argument("--delete-monuments", nargs='+', metavar='MONUMENT', help="Supprime tous les embeddings associés aux monuments fournis.")
    group.add_argument("--reset", action="store_true", help="Réinitialise complètement la base vectorielle.")
    
    args = parser.parse_args()
    
    if args.visualize:
        print("--- Visualisation de la base vectorielle ---")
        try:
            data = visualize_embeddings()
            if not data:
                print("La base de données est vide.")
            else:
                
                for item in data:
                    print(json.dumps(item, indent=2, ensure_ascii=False))
                print(f"Total des embeddings trouvés : {len(data)}\n")
        except Exception as e:
            print(f"Erreur lors de la visualisation (base peut-être non initialisée) : {e}")
                
    elif args.delete_ids:
        print(f"--- Suppression des embeddings par IDs : {args.delete_ids} ---")
        delete_embeddings(ids=args.delete_ids)
        
    elif args.delete_monuments:
        print(f"--- Suppression des embeddings par monuments : {args.delete_monuments} ---")
        delete_embeddings(monuments=args.delete_monuments)
        
    elif args.reset:
        print("--- Réinitialisation de la base de données ---")
        reset_db()

if __name__ == "__main__":
    main()
