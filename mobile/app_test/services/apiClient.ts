/**
 * Role du fichier :
 * - Centralise l'appel HTTP vers l'API backend de reconnaissance.
 *
 * Entrees :
 * - Un SendPayload contenant l'image en base64, les coordonnees GPS,
 *   les dimensions de l'image et un timestamp.
 *
 * Sorties :
 * - La reponse JSON renvoyee par le backend si la requete reussit.
 * - Une erreur levee si le backend renvoie un statut HTTP d'erreur.
 * 
 * Role precis :
 * - Transforme les donnees de l'application mobile au format attendu par
 *   l'endpoint POST /recognize.
 * - Envoie la requete avec un timeout de 30 secondes.

 */
import { API_TIMEOUT_MS, API_URL } from '../constants/config';

export interface GpsData {
  lat: number | null;
  lon: number | null;
  accuracy_m: number | null;
}

export interface SendPayload {
  base64: string;
  gps: GpsData;
  width: number;
  height: number;
  timestamp: string;
}

export async function sendToBackend(payload: SendPayload): Promise<any> {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), API_TIMEOUT_MS);

  try {
    // Construire le body : n'inclure GPS que si les coordonnées sont disponibles
    const body: any = {
      image: payload.base64,
      metadata: {
        timestamp: payload.timestamp,
        image_width: payload.width,
        image_height: payload.height,
      },
    };

    // Ajouter GPS seulement si lat et lon sont disponibles (pas null)
    if (payload.gps.lat !== null && payload.gps.lon !== null) {
      body.gps = {
        lat: payload.gps.lat,
        lon: payload.gps.lon,
        accuracy_m: payload.gps.accuracy_m,
      };
      console.log('📍 [apiClient] GPS inclus:', body.gps);
    } else {
      console.log('⚠️ [apiClient] GPS non disponible, envoi sans coordonnées');
    }

    console.log('📤 [apiClient] Envoi vers:', API_URL);
    console.log('📤 [apiClient] Taille base64:', payload.base64.length);

    const response = await fetch(API_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    });

    clearTimeout(timeoutId);

    console.log('✅ [apiClient] Réponse HTTP status:', response.status);

    const result = await response.json();
    console.log('✅ [apiClient] Réponse JSON:', result);

    if (!response.ok) throw result;

    return result;
  } catch (err: any) {
    clearTimeout(timeoutId);

    if (err?.name === 'AbortError') {
      const timeoutError = {
        name: 'TimeoutError',
        message: `Le backend n'a pas repondu apres ${Math.round(API_TIMEOUT_MS / 1000)} s`,
        url: API_URL,
      };
      console.error('❌ [apiClient] Timeout:', timeoutError);
      throw timeoutError;
    }

    console.error('❌ [apiClient] Erreur:', err);
    throw err;
  }
}
