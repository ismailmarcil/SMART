/**
 * Role du fichier :
 * - Definit l'ecran principal de reconnaissance automatique de monuments.
 *
 * Entrees :
 * - Permissions camera via expo-camera.
 * - Position GPS fournie par useLocation.
 * - Service de reconnaissance automatique useMonumentRecognition.
 *
 * Sorties :
 * - Interface camera avec reconnaissance continue automatique.
 * - Affichage du monument reconnu avec label, image et description.
 * - Possibilite de relancer une nouvelle reconnaissance.
 *
 * Role precis :
 * - Lance automatiquement la reconnaissance au demarrage.
 * - Prend des photos a intervalles reguliers et les envoie au backend.
 * - Arrete automatiquement a la premiere reconnaissance reussie.
 * - Permet de relancer manuellement pour identifier un nouveau monument.
 */
import { useRef } from 'react';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { Button, Image, Platform, StyleSheet, ScrollView, Text, View } from 'react-native';

import { SQUARE_SCREEN_SIZE } from '../../constants/config';
import { useLocation } from '../../services/useLocation';
import { useMonumentRecognition } from '../../services/useMonumentRecognition';

export default function CameraScreen() {
  const [permission, requestPermission] = useCameraPermissions();
  const cameraRef = useRef(null);
  const { currentLocation } = useLocation();

  // Service de reconnaissance automatique
  const {
    state,
    recognizedMonument,
    lastError,
    isProcessing,
    restartRecognition,
  } = useMonumentRecognition({
    cameraRef,
    currentLocation,
    scanInterval: 2000, // Capture toutes les 2 secondes
    autoStart: true, // Démarre automatiquement
  });

  if (!permission) return <View />;

  if (!permission.granted) {
    return (
      <View style={styles.center}>
        <Text>No access to camera</Text>
        <Button title="Grant permission" onPress={requestPermission} />
      </View>
    );
  }

  // Affichage quand un monument est reconnu (arrêt sur image avec ScrollView)
  if (state === 'recognized' && recognizedMonument) {
    const monumentData = recognizedMonument.monumentData;
    const recognized = monumentData?.recognized;
    const label = monumentData?.label;
    const confidence = monumentData?.confidence;
    const description = monumentData?.description;

    return (
      <ScrollView 
        style={styles.container} 
        contentContainerStyle={styles.scrollContent}
        centerContent={true}
      >
        {/* Label + confidence */}
        <View style={styles.labelContainer}>
          {recognized && label && (
            <Text style={styles.labelText}>
              {label}
              {confidence && (
                <Text style={styles.confidenceText}> ({Math.round(confidence * 100)}%)</Text>
              )}
            </Text>
          )}
          {!recognized && (
            <Text style={styles.labelTextUnknown}>Monument non reconnu</Text>
          )}
        </View>

        {/* Photo capturée */}
        <Image 
          source={{ uri: recognizedMonument.capturedImage.uri }} 
          style={styles.previewNew} 
        />

        {/* Description */}
        {recognized && description && (
          <View style={styles.descriptionContainer}>
            <Text style={styles.descriptionText}>{description}</Text>
          </View>
        )}

        {/* Bouton Retake pour relancer une nouvelle reconnaissance */}
        <View style={styles.retakeContainer}>
          <Button title="Retake" onPress={restartRecognition} />
        </View>
      </ScrollView>
    );
  }

  // Mode scanning : caméra active avec reconnaissance automatique
  return (
    <View style={styles.container}>
      <CameraView ref={cameraRef} style={styles.camera} />

      {/* Cadre de visée */}
      <View style={styles.overlay}>
        <View style={styles.square} />
      </View>

      {/* Informations GPS et état du scan */}
      <View style={styles.infoOverlay}>
        <Text style={styles.infoText}>
          📍 GPS: {currentLocation?.lat?.toFixed(6) ?? 'N/A'}, {currentLocation?.lon?.toFixed(6) ?? 'N/A'}
        </Text>
        {state === 'scanning' && (
          <Text style={[styles.infoText, styles.scanningText]}>
            🔍 Recherche en cours...
          </Text>
        )}
        {isProcessing && (
          <Text style={[styles.infoText, styles.processingText]}>
            ⏳ Analyse...
          </Text>
        )}
      </View>

      {/* Affichage des erreurs */}
      {lastError && (
        <View style={styles.errorOverlay}>
          <Text style={styles.errorText}>⚠️ Erreur de connexion</Text>
          <Text style={styles.errorDetail}>
            {typeof lastError === 'string' ? lastError : JSON.stringify(lastError, null, 2)}
          </Text>
        </View>
      )}

      {/* Instructions */}
      <View style={styles.instructionsOverlay}>
        <Text style={styles.instructionsText}>
          Positionnez votre téléphone face au monument
        </Text>
        <Text style={styles.instructionsSubtext}>
          La reconnaissance se fait automatiquement
        </Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  camera: { flex: 1 },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center' },
  
  // Overlay de la caméra en mode scanning
  overlay: { 
    ...StyleSheet.absoluteFillObject, 
    justifyContent: 'center', 
    alignItems: 'center' 
  },
  square: {
    width: SQUARE_SCREEN_SIZE,
    height: SQUARE_SCREEN_SIZE,
    borderWidth: 3,
    borderColor: 'white',
    backgroundColor: 'transparent',
  },
  
  // Bouton en bas pour le mode scanning
  bottomBar: { 
    position: 'absolute', 
    bottom: 50, 
    width: '100%', 
    alignItems: 'center' 
  },
  
  // Informations GPS et état en mode scanning
  infoOverlay: {
    position: 'absolute',
    top: 12,
    left: 12,
    backgroundColor: 'rgba(0,0,0,0.75)',
    borderRadius: 8,
    padding: 10,
    gap: 4,
  },
  infoText: {
    color: 'white',
    fontSize: 13,
    fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace',
  },
  scanningText: {
    color: '#3b82f6',
    fontWeight: 'bold',
    fontSize: 14,
  },
  processingText: {
    color: '#f59e0b',
    fontWeight: 'bold',
    fontSize: 14,
  },
  
  // Instructions en mode scanning
  instructionsOverlay: {
    position: 'absolute',
    bottom: 100,
    left: 20,
    right: 20,
    alignItems: 'center',
  },
  instructionsText: {
    color: 'white',
    fontSize: 16,
    fontWeight: 'bold',
    textAlign: 'center',
    textShadowColor: 'rgba(0, 0, 0, 0.75)',
    textShadowOffset: { width: -1, height: 1 },
    textShadowRadius: 10,
  },
  instructionsSubtext: {
    color: 'rgba(255,255,255,0.8)',
    fontSize: 12,
    textAlign: 'center',
    marginTop: 4,
    textShadowColor: 'rgba(0, 0, 0, 0.75)',
    textShadowOffset: { width: -1, height: 1 },
    textShadowRadius: 10,
  },
  
  // Erreurs en mode scanning
  errorOverlay: {
    position: 'absolute',
    bottom: 120,
    left: 12,
    right: 12,
    backgroundColor: 'rgba(220,38,38,0.9)',
    borderRadius: 8,
    padding: 12,
    gap: 4,
  },
  errorText: { 
    color: 'white', 
    fontSize: 14, 
    fontWeight: 'bold' 
  },
  errorDetail: {
    color: 'white',
    fontSize: 11,
    fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace',
  },
  
  // Styles ScrollView pour l'affichage du résultat (mode recognized)
  scrollContent: {
    flexGrow: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingBottom: 40,
    width: '100%',
  },
  labelContainer: { 
    width: '100%', 
    paddingHorizontal: 20, 
    paddingTop: 24, 
    paddingBottom: 12, 
    alignItems: 'center' 
  },
  labelText: { 
    fontSize: 22, 
    fontWeight: '700', 
    color: '#1a1a1a', 
    textAlign: 'center' 
  },
  confidenceText: { 
    fontSize: 16, 
    fontWeight: '400', 
    color: '#666' 
  },
  labelTextUnknown: { 
    fontSize: 20, 
    fontWeight: '600', 
    color: '#999', 
    textAlign: 'center' 
  },
  previewNew: { 
    width: '100%', 
    aspectRatio: 1, 
    resizeMode: 'cover' 
  },
  descriptionContainer: { 
    paddingHorizontal: 20, 
    paddingTop: 16 
  },
  descriptionText: { 
    fontSize: 15, 
    color: '#333', 
    lineHeight: 22, 
    textAlign: 'justify' 
  },
  retakeContainer: { 
    marginTop: 28, 
    marginBottom: 12 
  },
});
