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
    const response = await fetch(API_URL, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        image: payload.base64,
        gps: payload.gps,
        metadata: {
          timestamp: payload.timestamp,
          image_width: payload.width,
          image_height: payload.height,
        },
      }),
      signal: controller.signal,
    });

    const result = await response.json();
    if (!response.ok) throw result;

    return result;
  } catch (err: any) {
    if (err?.name === 'AbortError') {
      throw {
        name: 'TimeoutError',
        message: `Le backend n'a pas repondu apres ${Math.round(API_TIMEOUT_MS / 1000)} s`,
        url: API_URL,
      };
    }

    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}
