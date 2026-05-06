## Principe du système de tracking des performances

Le système de tracking des performances repose sur un mécanisme permettant de mesurer le temps d’exécution des différentes étapes du pipeline de reconnaissance.

Concrètement, lorsqu’un bloc de code est encapsulé de la manière suivante :

```python
with tracker.step("dino_forward"):
    embedding = model(x)
```

**Le tracker :**
1. enregistre l’instant de début avec time.time() ;
2. exécute le code contenu dans le bloc with ;
3. enregistre l’instant de fin ;
4. calcule la différence entre les deux temps ;
5. stocke le résultat dans les logs de la requête.

#### Dans l’implémentation, cela correspond à :

```python
step_data = {
    "start_time": time.time(),
}
```
puis après exécution :

```python
step_data["duration_ms"] =
    (time.time() - step_data["start_time"]) * 1000
```
La différence est multipliée par `1000` afin d’obtenir une durée en millisecondes.

Le tracker repose sur un context manager Python (`with tracker.step(...)`) qui permet d’encadrer automatiquement une étape du pipeline sans avoir à gérer manuellement le début et la fin de la mesure.

Chaque étape mesurée est ensuite enregistrée dans un fichier JSON contenant :

1. le nom de l’étape 
2. son timestamp de début 
3. sa durée d’exécution 
4. les informations globales de la requête (GPS, taille de la base, temps total, etc.)

Enfin, à la fin de la requête, le tracker calcule également le temps total du pipeline complet entre la réception de la requête et l’envoi de la réponse.


## Les différentes étapes du traitement mesurées 

**image_decode :** 
Temps pour décoder l’image reçue : base64 → bytes → image PIL RGB.

**get_model :**
Temps pour récupérer le modèle DINOv2.
Au premier appel, il vaut environ 1000 ms, car le modèle est chargé en mémoire pour la première fois.
Au deuxième appel, il vaut 0 ms, car le singleton réutilise le modèle déjà chargé. Donc on va avoir des différences de timer énormes entre le premier et le deuxième appel.

**get_transform :**
Temps pour récupérer la pipeline de transformation image. 

**image_preprocessing :**
Temps pour appliquer resize, crop, conversion tensor et normalisation.

**dino_forward :**
Temps d’inférence réel du modèle DINOv2 : c’est le passage de l’image dans le réseau de DINO pour produire l’embedding.
(embedding = model(x) dans le code recognition.py)

**embedding_normalization :**
Temps pour normaliser l’embedding avant la comparaison cosinus.

**embedding_total :**
Temps total de toute l’étape embedding, donc :

get_model + get_transform + image_preprocessing + dino_forward + embedding_normalization

**retrieval_search :**
Temps pour rechercher l’embedding le plus proche dans ChromaDB.

**metadata_enrichment :**
Temps pour récupérer nom, description et coordonnées dans monuments.json. C'est souvent négligeable.

**result_formatting :**
Temps pour construire la réponse API.

Remarque : Pour ce qui est du temps du transfert réseau, il est affiché dans les logs côté front. Le goulot d'étranglement se situe au niveau du passage de l'image dans Dino pour produire l'embedding.