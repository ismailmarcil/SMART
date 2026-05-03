/**
 * Role du fichier :
 * - Fournit un hook React pour obtenir et suivre la position GPS du telephone.
 *
 * Entrees :
 * - Aucune entree directe : le hook demande la permission de localisation
 *   et lit la position via expo-location.
 *
 * Sorties :
 * - currentLocation : latitude, longitude et precision GPS, ou null si absente.
 * - locationPermission : booleen indiquant si la permission GPS est accordee.
 *
 * Role precis :
 * - Demande la permission de localisation au demarrage du hook.
 * - Recupere une position initiale.
 * - Suit les changements de position et nettoie l'abonnement a la fermeture.
 */
import { useState, useEffect } from 'react';
import * as Location from 'expo-location';
import { GpsData } from '../services/apiClient';

export function useLocation() {
  const [currentLocation,   setCurrentLocation]   = useState<GpsData | null>(null);
  const [locationPermission, setLocationPermission] = useState(false);

  useEffect(() => {
    let sub: Location.LocationSubscription | null = null;

    (async () => {
      const { status } = await Location.requestForegroundPermissionsAsync();
      setLocationPermission(status === 'granted');
      if (status !== 'granted') return;

      const loc = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.BestForNavigation });
      setCurrentLocation({ lat: loc.coords.latitude, lon: loc.coords.longitude, accuracy_m: loc.coords.accuracy });

      sub = await Location.watchPositionAsync(
        { accuracy: Location.Accuracy.Balanced, distanceInterval: 10 },
        (l) => setCurrentLocation({ lat: l.coords.latitude, lon: l.coords.longitude, accuracy_m: l.coords.accuracy })
      );
    })();

    return () => { sub?.remove(); };
  }, []);

  return { currentLocation, locationPermission };
}
