## Evaluation de la latence de chaque étape du traitement backend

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

### Remarque : Pour ce qui est du temps du transfert réseau, il est affiché dans les logs côté front. Le goulot d'étranglement se situe au niveau du passage de l'image dans Dino pour produire l'embedding.