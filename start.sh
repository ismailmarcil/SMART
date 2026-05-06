#!/bin/bash

echo "🚀 Démarrage du backend..."
cd backend
docker compose up -d --build
cd ..

echo "📱 Démarrage du frontend..."
cd mobile/app_test
npm install
npx expo start --tunnel