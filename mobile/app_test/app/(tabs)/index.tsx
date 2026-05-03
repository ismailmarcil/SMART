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
import { Button, Image, Platform, StyleSheet, Text, View } from 'react-native';

import { SQUARE_SCREEN_SIZE } from '../../constants/config';
import { sendToBackend } from '../../services/apiClient';
import { useCamera } from '../../services/useCamera';
import { useLocation } from '../../services/useLocation';

export default function CameraScreen() {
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
        setApiError(err);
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
    return (
      <View style={styles.container}>
        <Image source={{ uri: processedImage.uri }} style={styles.preview} />

        <View style={styles.infoOverlay}>
          <Text style={styles.infoText}>
            GPS: {currentLocation?.lat?.toFixed(6) ?? 'N/A'}, {currentLocation?.lon?.toFixed(6) ?? 'N/A'}
          </Text>
          <Text style={styles.infoText}>
            Precision: {currentLocation?.accuracy_m != null ? `+/-${Math.round(currentLocation.accuracy_m)} m` : 'N/A'}
          </Text>
          <Text style={styles.infoText}>
            Image: {processedImage.width} x {processedImage.height} px
          </Text>
        </View>

        {isSending && (
          <View style={styles.loadingOverlay}>
            <Text style={styles.loadingText}>Envoi au backend...</Text>
          </View>
        )}

        {apiResponse && (
          <View style={styles.responseOverlay}>
            <Text style={styles.successText}>Backend OK</Text>
            <Text style={styles.responseDetail}>{JSON.stringify(apiResponse, null, 2)}</Text>
          </View>
        )}

        {apiError && (
          <View style={styles.errorOverlay}>
            <Text style={styles.errorText}>Erreur connexion</Text>
            <Text style={styles.errorDetail}>{JSON.stringify(apiError, null, 2)}</Text>
          </View>
        )}

        <View style={styles.buttons}>
          <Button title="Retake" onPress={retake} />
        </View>
      </View>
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
});
