/**
 * Role du fichier :
 * - Definit l'ecran principal de prise de photo de l'application mobile.
 *
 * Entrees :
 * - Permissions camera via expo-camera.
 * - Donnees camera fournies par useCamera.
 * - Position GPS fournie par useLocation.
 * - Reponse du backend apres envoi de l'image traite, ou erreur de connexion.
 *
 * Sorties :
 * - Interface utilisateur camera, apercu de la photo traitee, et etats
 *   d'envoi/reponse/erreur du backend.
 *
 * Role precis :
 * - Affiche la camera et un cadre de capture.
 * - Lance la prise de photo via useCamera.
 * - Envoie automatiquement l'image traitee au backend avec les donnees GPS.
 * - Affiche la reponse du backend ou l'erreur de connexion.
 */
import { useEffect, useState } from 'react';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { Button, Image, Platform, StyleSheet, ScrollView, Text, View } from 'react-native';

import { SQUARE_SCREEN_SIZE } from '../../constants/config';
import { sendToBackend } from '../../services/apiClient';
import { useCamera } from '../../services/useCamera';
import { useLocation } from '../../services/useLocation';

export default function CameraScreen() {
  const [permission, requestPermission] = useCameraPermissions();
  const { cameraRef, processedImage, isProcessing, takePicture, reset } = useCamera();
  const { currentLocation } = useLocation();
  const [apiResponse, setApiResponse] = useState<any>(null);
  const [apiError, setApiError] = useState<any>(null);
  const [isSending, setIsSending] = useState(false);

  useEffect(() => {
    if (!processedImage) return;

    const send = async () => {
      setIsSending(true);
      setApiResponse(null);
      setApiError(null);

      try {
        const result = await sendToBackend({
          base64: processedImage.base64,
          gps: currentLocation ?? { lat: null, lon: null, accuracy_m: null },
          width: processedImage.width,
          height: processedImage.height,
          timestamp: new Date().toISOString(),
        });
        setApiResponse(result);
      } catch (err: any) {
        console.log('ERR name:', err?.name);
        console.log('ERR message:', err?.message);
        console.log('ERR full:', JSON.stringify(err));
        setApiError({
          message: err?.message ?? 'Erreur inconnue',
          name: err?.name,
        });
      } finally {
        setIsSending(false);
      }
    };

    send();
  }, [processedImage]);

  const retake = () => {
    reset();
    setApiResponse(null);
    setApiError(null);
  };

  if (!permission) return <View />;

  if (!permission.granted) {
    return (
      <View style={styles.center}>
        <Text>No access to camera</Text>
        <Button title="Grant permission" onPress={requestPermission} />
      </View>
    );
  }

  if (processedImage) {
    const recognized = apiResponse?.recognized;
    const label      = apiResponse?.label;
    const confidence = apiResponse?.confidence;
    const description = apiResponse?.description;

    return (
      <ScrollView 
        style={styles.container} 
        contentContainerStyle={styles.scrollContent}
        centerContent={true}  
    >
        {/* Label + confidence */}
        <View style={styles.labelContainer}>
          {isSending && <Text style={styles.labelText}>Analyse en cours...</Text>}
          {!isSending && recognized && (
            <Text style={styles.labelText}>
              {label}
              <Text style={styles.confidenceText}> ({Math.round(confidence * 100)}%)</Text>
            </Text>
          )}
          {!isSending && apiResponse && !recognized && (
            <Text style={styles.labelTextUnknown}>Monument non reconnu</Text>
          )}
          {!isSending && apiError && (
            <Text style={styles.labelTextUnknown}>Erreur de connexion</Text>
          )}
        </View>

        {/* Photo */}
        <Image source={{ uri: processedImage.uri }} style={styles.previewNew} />

        {/* Description */}
        {!isSending && recognized && description && (
          <View style={styles.descriptionContainer}>
            <Text style={styles.descriptionText}>{description}</Text>
          </View>
        )}
        {apiError && (
          <View style={styles.errorOverlay}>
            <Text style={styles.errorText}>Erreur connexion</Text>
            <Text style={styles.errorDetail}>
              {apiError?.message ?? apiError?.error ?? JSON.stringify(apiError)}
            </Text>
          </View>
        )}

        {/* Retake */}
        <View style={styles.retakeContainer}>
          <Button title="Retake" onPress={retake} />
        </View>

      </ScrollView>
    );
  }

  return (
    <View style={styles.container}>
      <CameraView ref={cameraRef} style={styles.camera} />

      <View style={styles.overlay}>
        <View style={styles.square} />
      </View>

      <View style={styles.bottomBar}>
        <Button
          title={isProcessing ? 'Processing...' : 'Take Picture'}
          onPress={takePicture}
          disabled={isProcessing}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  camera: { flex: 1 },
  bottomBar: { position: 'absolute', bottom: 50, width: '100%', alignItems: 'center' },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center' },
  preview: { flex: 1, resizeMode: 'contain' },
  buttons: { position: 'absolute', bottom: 50, width: '100%', alignItems: 'center' },
  overlay: { ...StyleSheet.absoluteFillObject, justifyContent: 'center', alignItems: 'center' },
  square: {
    width: SQUARE_SCREEN_SIZE,
    height: SQUARE_SCREEN_SIZE,
    borderWidth: 3,
    borderColor: 'white',
    backgroundColor: 'transparent',
  },
  infoOverlay: {
    position: 'absolute',
    top: 12,
    left: 12,
    backgroundColor: 'rgba(0,0,0,0.55)',
    borderRadius: 8,
    padding: 10,
    gap: 4,
  },
  infoText: {
    color: 'white',
    fontSize: 13,
    fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace',
  },
  loadingOverlay: {
    position: 'absolute',
    top: 12,
    right: 12,
    backgroundColor: 'rgba(59,130,246,0.85)',
    borderRadius: 8,
    padding: 12,
  },
  loadingText: { color: 'white', fontSize: 14, fontWeight: 'bold' },
  responseOverlay: {
    position: 'absolute',
    top: 12,
    right: 12,
    backgroundColor: 'rgba(34,197,94,0.85)',
    borderRadius: 8,
    padding: 12,
    maxWidth: '50%',
    maxHeight: '60%',
  },
  successText: { color: 'white', fontSize: 14, fontWeight: 'bold', marginBottom: 6 },
  responseDetail: {
    color: 'white',
    fontSize: 10,
    fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace',
  },
  errorOverlay: {
    position: 'absolute',
    bottom: 120,
    left: 12,
    right: 12,
    backgroundColor: 'rgba(220,38,38,0.85)',
    borderRadius: 8,
    padding: 12,
    gap: 4,
  },
  errorText: { color: 'white', fontSize: 14, fontWeight: 'bold' },
  errorDetail: {
    color: 'white',
    fontSize: 11,
    fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace',
  },
  scrollContent: {
  flexGrow: 1,
  alignItems: 'center',
  justifyContent: 'center',
  paddingBottom: 40,
  width: '100%',
  }, 
  labelContainer:       { width: '100%', paddingHorizontal: 20, paddingTop: 24, paddingBottom: 12, alignItems: 'center' },
  labelText:            { fontSize: 22, fontWeight: '700', color: '#1a1a1a', textAlign: 'center' },
  confidenceText:       { fontSize: 16, fontWeight: '400', color: '#666' },
  labelTextUnknown:     { fontSize: 20, fontWeight: '600', color: '#999', textAlign: 'center' },
  previewNew:           { width: '100%', aspectRatio: 1, resizeMode: 'cover' },
  descriptionContainer: { paddingHorizontal: 20, paddingTop: 16 },
  descriptionText:      { fontSize: 15, color: '#333', lineHeight: 22, textAlign: 'justify' },
  retakeContainer:      { marginTop: 28, marginBottom: 12 },
});
