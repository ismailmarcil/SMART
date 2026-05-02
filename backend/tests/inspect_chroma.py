import chromadb

client = chromadb.PersistentClient(path="embeddings/")
collection = client.get_collection("monuments")

# Nombre total d'entrées
print(f"{collection.count()} entrées dans le catalogue\n")

# Afficher les métadonnées de toutes les entrées
results = collection.get(include=["metadatas"])

for id_, meta in zip(results["ids"], results["metadatas"]):
    print(f"{id_:<40} | monument: {meta['monument_id']:<20} | lat: {meta['lat']}  lng: {meta['lng']}")