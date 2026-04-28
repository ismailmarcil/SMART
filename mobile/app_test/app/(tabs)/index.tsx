import { useRef, useState, useEffect } from 'react';
import {
  View,
  Button,
  Text,
  StyleSheet,
  Image,
  Platform,       
  Dimensions
} from 'react-native';
import * as Location from 'expo-location';
import * as FileSystem from 'expo-file-system/legacy';
import * as ImageManipulator from 'expo-image-manipulator';
import { CameraView, useCameraPermissions } from 'expo-camera';

const API_URL =  "http://10.56.15.89:8000/test-image";  // Endpoint de test pour vérifier l'envoi
const SQUARE_SCREEN_SIZE = 224;
const OUTPUT_SIZE        = 448;  // Réduit pour alléger l'envoi

export default function CameraScreen() {   
  const [permission, requestPermission] = useCameraPermissions();
  const cameraRef = useRef(null);
  const [photoUri,  setPhotoUri]  = useState(null);
  const [photoInfo, setPhotoInfo] = useState(null);
  const [apiResponse, setApiResponse] = useState(null);
  const [apiError, setApiError] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [currentLocation, setCurrentLocation] = useState(null);
  const [locationPermission, setLocationPermission] = useState(false);

  // ── Initialisation GPS au démarrage ──────────────────────────────────────
  useEffect(() => {
    let locationSubscription = null;

    const initLocation = async () => {
      try {
        const { status } = await Location.requestForegroundPermissionsAsync();
        setLocationPermission(status === 'granted');
        
        if (status === 'granted') {
          // Obtenir la position initiale
          const location = await Location.getCurrentPositionAsync({
            accuracy: Location.Accuracy.BestForNavigation
          });
          setCurrentLocation({
            lat: location.coords.latitude,
            lon: location.coords.longitude,
            accuracy_m: location.coords.accuracy
          });

          // Surveiller les changements de position en continu
          locationSubscription = await Location.watchPositionAsync(
            {
              accuracy: Location.Accuracy.Balanced,
              distanceInterval: 10, // Mise à jour tous les 10 mètres
            },
            (location) => {
              setCurrentLocation({
                lat: location.coords.latitude,
                lon: location.coords.longitude,
                accuracy_m: location.coords.accuracy
              });
            }
          );
        }
      } catch (error) {
        console.log("Error initializing location:", error.message);
      }
    };

    initLocation();

    // Nettoyage à la fermeture du composant
    return () => {
      if (locationSubscription) {
        locationSubscription.remove();
      }
    };
  }, []);

  if (!permission) return <View />;

  if (!permission.granted) {
    return (
      <View style={styles.center}>
        <Text>No access to camera</Text>
        <Button title="Grant permission" onPress={requestPermission} />
      </View>
    );
  }

  const takeAndSendPhoto = async () => {
    try {
      setApiResponse(null);
      setApiError(null);
      setIsLoading(false);
      
      if (!cameraRef.current) return;

      const photo = await cameraRef.current.takePictureAsync({
        shutterSound: false
      });

      // ── Calcul du crop ──────────────────────────────────────────────────
      const screenWidth  = Dimensions.get('window').width;
      const screenHeight = Dimensions.get('window').height;

      const scaleX = photo.width  / screenWidth;
      const scaleY = photo.height / screenHeight;

      const squareInImagePixels = SQUARE_SCREEN_SIZE * Math.min(scaleX, scaleY);

      const originX = (photo.width  - squareInImagePixels) / 2;
      const originY = (photo.height - squareInImagePixels) / 2;

      // ── Crop + Resize ───────────────────────────────────────────────────
      const manipulated = await ImageManipulator.manipulateAsync(
        photo.uri,
        [
          {
            crop: {
              originX: Math.round(originX),
              originY: Math.round(originY),
              width:   Math.round(squareInImagePixels),
              height:  Math.round(squareInImagePixels),
            }
          },
          {
            resize: {
              width:  OUTPUT_SIZE,
              height: OUTPUT_SIZE,
            }
          }
        ],
        {
          compress: 0.7,  // Plus de compression pour alléger
          format: ImageManipulator.SaveFormat.JPEG
        }
      );

      setPhotoUri(manipulated.uri);

      // ── Base64 ──────────────────────────────────────────────────────────
      const base64Image = await FileSystem.readAsStringAsync(manipulated.uri, {
        encoding: FileSystem.EncodingType.Base64
      });

      // ── GPS (utilise la position pré-chargée) ───────────────────────────
      const gpsData = currentLocation || { lat: null, lon: null, accuracy_m: null };

      setPhotoInfo({
        lat:        gpsData.lat,
        lon:        gpsData.lon,
        accuracy_m: gpsData.accuracy_m,
        width:      manipulated.width,
        height:     manipulated.height,
        timestamp:  new Date().toISOString()
      });

      // ── Envoi API ────────────────────────────────────────────────────────
      setIsLoading(true);
      console.log("📤 Envoi vers:", API_URL);
      console.log("📦 Taille image base64:", base64Image.length, "caractères");
      
      const body = {
        image: base64Image,
        gps:   gpsData,
        metadata: {
          timestamp:    new Date().toISOString(),
          image_width:  manipulated.width,
          image_height: manipulated.height,
        }
      };

      // Timeout de 30 secondes
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 30000);

      const response = await fetch(API_URL, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(body),
        signal:  controller.signal
      });

      clearTimeout(timeoutId);
      setIsLoading(false);
      const result = await response.json();
      console.log("✅ Response:", result);
      
      if (response.ok) {
        setApiResponse(result);
      } else {
        setApiError(result);
      }

    } catch (error) {
      setIsLoading(false);
      console.log("❌ Error:", error.message);
      
      let errorMessage = error.message;
      if (error.name === 'AbortError') {
        errorMessage = "Timeout (30s) - Image trop lourde ou réseau lent";
      } else if (error.message.includes('Network request failed')) {
        errorMessage = "Connexion impossible - Vérifier IP et WiFi";
      }
      
      setApiError({ 
        error: errorMessage, 
        name: error.name,
        stack: error.toString() 
      });
    }
  };

  // ── Aperçu photo ────────────────────────────────────────────────────────
  if (photoUri) {
    return (
      <View style={styles.container}>
        <Image source={{ uri: photoUri }} style={styles.preview} />

        {photoInfo && (
          <View style={styles.infoOverlay}>
            <Text style={styles.infoText}>
              📍 {photoInfo.lat?.toFixed(6)}, {photoInfo.lon?.toFixed(6)}
            </Text>
            <Text style={styles.infoText}>
              🎯 Précision : {photoInfo.accuracy_m != null
                ? `±${Math.round(photoInfo.accuracy_m)} m`
                : 'N/A'}
            </Text>
            <Text style={styles.infoText}>
              📐 {photoInfo.width} × {photoInfo.height} px
            </Text>
            <Text style={styles.infoText}>
              🕐 {photoInfo.timestamp.replace('T', ' ').slice(0, 19)}
            </Text>
          </View>
        )}

        {isLoading && (
          <View style={styles.loadingOverlay}>
            <Text style={styles.loadingText}>⏳ Envoi au backend...</Text>
            <Text style={styles.loadingSubtext}>Cela peut prendre 10-20s</Text>
          </View>
        )}

        {apiResponse && (
          <View style={styles.responseOverlay}>
            <Text style={styles.successText}>✅ Backend OK</Text>
            <Text style={styles.responseDetail}>
              {JSON.stringify(apiResponse, null, 2)}
            </Text>
          </View>
        )}

        {apiError && (
          <View style={styles.errorOverlay}>
            <Text style={styles.errorText}>❌ Erreur connexion</Text>
            <Text style={styles.errorDetail}>{JSON.stringify(apiError, null, 2)}</Text>
          </View>
        )}

        <View style={styles.buttons}>
          <Button
            title="Retake"
            onPress={() => { 
              setPhotoUri(null); 
              setPhotoInfo(null); 
              setApiResponse(null);
              setApiError(null);
              setIsLoading(false);
            }}
          />
        </View>
      </View>
    );
  }

  // ── Caméra ──────────────────────────────────────────────────────────────────
  return (
    <View style={styles.container}>
      <CameraView ref={cameraRef} style={styles.camera} />

      <View style={styles.overlay}>
        <View style={styles.square} />
      </View>

      <View style={styles.bottomBar}>
        <Button title="📸 Take Picture" onPress={takeAndSendPhoto} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container:   { flex: 1 },
  camera:      { flex: 1 },
  bottomBar:   { position: 'absolute', bottom: 50, width: '100%', alignItems: 'center' },
  center:      { flex: 1, justifyContent: 'center', alignItems: 'center' },
  preview:     { flex: 1, resizeMode: 'contain' },
  buttons:     { position: 'absolute', bottom: 50, width: '100%', alignItems: 'center' },
  overlay:     { ...StyleSheet.absoluteFillObject, justifyContent: 'center', alignItems: 'center' },
  square:      { width: SQUARE_SCREEN_SIZE, height: SQUARE_SCREEN_SIZE, borderWidth: 3, borderColor: 'white', backgroundColor: 'transparent' },
  infoOverlay: { position: 'absolute', top: 12, left: 12, backgroundColor: 'rgba(0,0,0,0.55)', borderRadius: 8, padding: 10, gap: 4 },
  infoText:    { color: 'white', fontSize: 13, fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace' },
  loadingOverlay: { position: 'absolute', top: 12, right: 12, backgroundColor: 'rgba(59,130,246,0.85)', borderRadius: 8, padding: 12 },
  loadingText: { color: 'white', fontSize: 14, fontWeight: 'bold' },
  loadingSubtext: { color: 'white', fontSize: 11, marginTop: 4 },
  responseOverlay: { position: 'absolute', top: 12, right: 12, backgroundColor: 'rgba(34,197,94,0.85)', borderRadius: 8, padding: 12, maxWidth: '50%', maxHeight: '60%' },
  successText: { color: 'white', fontSize: 14, fontWeight: 'bold', marginBottom: 6 },
  responseDetail: { color: 'white', fontSize: 10, fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace' },
  errorOverlay: { position: 'absolute', bottom: 120, left: 12, right: 12, backgroundColor: 'rgba(220,38,38,0.85)', borderRadius: 8, padding: 12, gap: 4 },
  errorText: { color: 'white', fontSize: 14, fontWeight: 'bold' },
  errorDetail: { color: 'white', fontSize: 11, fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace' }
});