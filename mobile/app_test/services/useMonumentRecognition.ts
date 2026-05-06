/**
 * Role du fichier :
 * - Gère la reconnaissance automatique et continue de monuments.
 *
 * Entrees :
 * - Référence à la caméra pour capturer des photos périodiques.
 * - Position GPS de l'utilisateur.
 *
 * Sorties :
 * - État du scan : 'idle' | 'scanning' | 'recognized'
 * - Monument reconnu avec ses informations
 * - Fonction pour démarrer/relancer le scan
 * - Snapshot de l'image au moment de la reconnaissance
 *
 * Role precis :
 * - Lance automatiquement des captures périodiques dès le démarrage
 * - Envoie chaque photo au backend pour reconnaissance
 * - S'arrête automatiquement à la première reconnaissance réussie
 * - Permet de relancer manuellement une nouvelle reconnaissance
 */
import { useEffect, useRef, useState } from 'react';
import { sendToBackend, GpsData } from './apiClient';
import { processPhoto } from './imageProcessing';
import * as FileSystem from 'expo-file-system/legacy';

export type RecognitionState = 'idle' | 'scanning' | 'recognized';

export interface RecognizedMonument {
  monumentData: any;
  capturedImage: {
    uri: string;
    width: number;
    height: number;
  };
  timestamp: string;
  gps: GpsData;
}

interface UseMonumentRecognitionOptions {
  cameraRef: React.RefObject<any>;
  currentLocation: GpsData | null;
  scanInterval?: number; // Intervalle en ms entre chaque capture (défaut: 2000ms)
  autoStart?: boolean; // Démarrer automatiquement au montage (défaut: true)
}

export function useMonumentRecognition({
  cameraRef,
  currentLocation,
  scanInterval = 2000,
  autoStart = true,
}: UseMonumentRecognitionOptions) {
  const [state, setState] = useState<RecognitionState>('idle');
  const [recognizedMonument, setRecognizedMonument] = useState<RecognizedMonument | null>(null);
  const [lastError, setLastError] = useState<any>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [lastElapsed, setLastElapsed] = useState<number | null>(null);
  const [zoom, setZoom] = useState(0);
  const baseZoomRef = useRef(0);



  const scanIntervalRef = useRef<number | null>(null);
  const isMountedRef = useRef(true);
  const isProcessingRef = useRef(false); // Ref synchrone pour éviter les captures parallèles

  // Fonction pour capturer et analyser une photo
  const captureAndAnalyze = async () => {
    // Ne pas capturer si déjà en cours de traitement ou pas de caméra (vérification synchrone avec ref)
    if (!cameraRef.current || isProcessingRef.current) {
      return;
    }

    try {
      isProcessingRef.current = true; // Bloquer immédiatement les autres captures
      setIsProcessing(true);
      setLastError(null);

      console.log('📸 [Recognition] Capture en cours...');

      // Vérifier à nouveau que la caméra est disponible (peut avoir changé pendant l'attente)
      if (!cameraRef.current) {
        console.log('⚠️ [Recognition] Caméra non disponible, abandon de la capture');
        isProcessingRef.current = false;
        setIsProcessing(false);
        return;
      }

      // Prendre la photo
      const photo = await (cameraRef.current as any).takePictureAsync({
        shutterSound: false,
        quality: 0.7,
      });

      // Traiter l'image
      const processed = await processPhoto(photo.uri, photo.width, photo.height);

      console.log('🔍 [Recognition] Envoi au backend...');

      // Envoyer au backend
      const start = Date.now();
      const result = await sendToBackend({
        base64: processed.base64,
        gps: currentLocation ?? { lat: null, lon: null, accuracy_m: null },
        width: processed.width,
        height: processed.height,
        timestamp: new Date().toISOString(),
      });
      const elapsed = Date.now() - start;
      setLastElapsed(elapsed);
      console.log('⏱️ [Recognition] Temps de réponse:', elapsed, 'ms');
      // Ecrire le temps de réponse dans le fichier texte ../logs/processTime.txt
      const logEntry = JSON.stringify({
        recognized: result?.recognized ?? false,
        timeResponse: elapsed,
      }) + '\n';

      const logsDir = FileSystem.documentDirectory + 'logs/';
      const logFile = logsDir + 'processTime.json';
      await FileSystem.makeDirectoryAsync(logsDir, { intermediates: true });
      const logInfo = await FileSystem.getInfoAsync(logFile);
      const previousLogs = logInfo.exists
        ? await FileSystem.readAsStringAsync(logFile, { encoding: FileSystem.EncodingType.UTF8 })
        : '';
      await FileSystem.writeAsStringAsync(
        logFile,
        previousLogs + logEntry,
        { encoding: FileSystem.EncodingType.UTF8 }
      );
      console.log('✅ [Recognition] Réponse reçue:', result);

      // Vérifier si un monument a été reconnu (backend retourne recognized: true)
      const isMonumentRecognized = result && result.recognized === true;

      if (isMonumentRecognized && isMountedRef.current) {
        console.log('🎯 [Recognition] Monument reconnu !');

        // Arrêter le scan automatique IMMÉDIATEMENT
        if (scanIntervalRef.current) {
          clearInterval(scanIntervalRef.current);
          scanIntervalRef.current = null;
        }

        // Réinitialiser l'erreur (en cas d'erreur précédente)
        setLastError(null);

        // Changer l'état pour masquer la caméra
        setState('recognized');

        // Sauvegarder les données du monument reconnu
        setRecognizedMonument({
          monumentData: result,
          capturedImage: {
            uri: processed.uri,
            width: processed.width,
            height: processed.height,
          },
          timestamp: new Date().toISOString(),
          gps: currentLocation ?? { lat: null, lon: null, accuracy_m: null },
        });
      }
    } catch (err: any) {
      console.error('❌ [Recognition] Erreur:', err);
      // Ne pas afficher l'erreur si c'est une erreur de capture après reconnaissance
      if (state !== 'recognized') {
        setLastError(err);
      }
    } finally {
      if (isMountedRef.current) {
        isProcessingRef.current = false;
        setIsProcessing(false);
      }
    }
  };

  // Fonction pour démarrer le scan continu
  const startScanning = () => {
    console.log('▶️ [Recognition] Démarrage du scan...');

    // Réinitialiser l'état
    setRecognizedMonument(null);
    setLastError(null);
    setLastElapsed(null);
    setState('scanning');

    // Première capture immédiate
    captureAndAnalyze();

    // Puis captures périodiques
    scanIntervalRef.current = window.setInterval(() => {
      captureAndAnalyze();
    }, scanInterval);
  };

  // Fonction pour arrêter le scan
  const stopScanning = () => {
    console.log('⏸️ [Recognition] Arrêt du scan');

    if (scanIntervalRef.current) {
      clearInterval(scanIntervalRef.current);
      scanIntervalRef.current = null;
    }

    if (state === 'scanning') {
      setState('idle');
    }
  };

  const onPinchStart = () => {
    baseZoomRef.current = zoom;
  };

  const onPinchUpdate = (scale: number) => {
    setZoom(Math.min(1, Math.max(0, baseZoomRef.current + (scale - 1) * 0.5)));
  };


  // Fonction pour relancer une nouvelle reconnaissance
  const restartRecognition = () => {
    console.log('🔄 [Recognition] Relance de la reconnaissance');
    
    // Arrêter le scan en cours
    if (scanIntervalRef.current) {
      clearInterval(scanIntervalRef.current);
      scanIntervalRef.current = null;
    }
    
    // Réinitialiser tous les états
    setRecognizedMonument(null);
    setLastError(null);
    setLastElapsed(null);
    isProcessingRef.current = false;
    setIsProcessing(false);
    setState('scanning');
    
    // Attendre un tick pour que les états soient mis à jour, puis démarrer
    setTimeout(() => {
      console.log('🔄 [Recognition] États réinitialisés, démarrage...');
      
      // Première capture immédiate
      captureAndAnalyze();
      
      // Puis captures périodiques
      scanIntervalRef.current = window.setInterval(() => {
        captureAndAnalyze();
      }, scanInterval);
    }, 100);
  };

  // Démarrage automatique au montage si activé
  useEffect(() => {
    if (autoStart) {
      startScanning();
    }

    return () => {
      isMountedRef.current = false;
      stopScanning();
    };
  }, []); // Seulement au montage/démontage

  return {
    state,
    recognizedMonument,
    lastError,
    lastElapsed,
    isProcessing,
    zoom,
    onPinchStart,
    onPinchUpdate,
    startScanning,
    stopScanning,
    restartRecognition,
  };
}
