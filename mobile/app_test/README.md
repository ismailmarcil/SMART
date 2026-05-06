# Bienvenue sur votre application Expo

Ce projet a été créé avec [Expo](https://expo.dev?utm_source=chatgpt.com) à l’aide de l’outil [create-expo-app](https://www.npmjs.com/package/create-expo-app?utm_source=chatgpt.com).

## Prise en main

### 1. Installer Node.js

Vérifiez d’abord si Node.js est déjà installé sur votre ordinateur avec la commande :

```bash
node -v
```

Si Node.js n’est pas installé, téléchargez-le depuis le site officiel :

[Télécharger Node.js](https://nodejs.org/en/download?utm_source=chatgpt.com)

Une fois l’installation terminée, vérifiez de nouveau que tout fonctionne correctement :

```bash
node -v
```

---

### 2. Se placer dans le dossier du projet

Avant d’installer les dépendances ou de lancer l’application, placez-vous dans le dossier du frontend :

```bash
cd mobile/app_test
```

---

### 3. Installer les dépendances

Installez d’abord Expo CLI globalement, puis les dépendances du projet :

```bash
npm install -g expo-cli
npm install
```

---

### 4. Lancer l’application

Démarrez le projet avec la commande suivante :

```bash
npx expo start
```

Une fenêtre ou un terminal Expo s’ouvrira avec un QR code permettant de lancer l’application sur votre téléphone.

Important :

* Votre téléphone et votre ordinateur (ou serveur backend) doivent être connectés au même réseau Wi-Fi.
* Cela est nécessaire à la fois pour le fonctionnement de l’application mobile et pour la communication avec le backend.

Pour permettre au backend de recevoir correctement les requêtes de l’application, renseignez également l’adresse IP de votre machine dans le fichier :

```bash
constants/config
```

en modifiant la première ligne du fichier avec votre adresse IP locale.

---

### 5. Exécuter l’application sur votre téléphone

1. Installez l’application Expo Go sur votre téléphone.
2. Ouvrez Expo Go.
3. Scannez le QR code affiché dans le terminal ou dans l’interface Expo.
4. L’application se lancera automatiquement sur votre téléphone.