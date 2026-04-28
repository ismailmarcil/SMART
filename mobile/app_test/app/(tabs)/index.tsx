import { useRef, useState } from 'react';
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

const API_URL =  "http://localhost:8000/health";
const SQUARE_SCREEN_SIZE = 224;
const OUTPUT_SIZE        = 640;

export default function CameraScreen() {   
  const [permission, requestPermission] = useCameraPermissions();
  const cameraRef = useRef(null);
  const [photoUri,  setPhotoUri]  = useState(null);
  const [photoInfo, setPhotoInfo] = useState(null);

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
          compress: 0.85,
          format: ImageManipulator.SaveFormat.JPEG
        }
      );

      setPhotoUri(manipulated.uri);

      // ── Base64 ──────────────────────────────────────────────────────────
      const base64Image = await FileSystem.readAsStringAsync(manipulated.uri, {
        encoding: FileSystem.EncodingType.Base64
      });

      // ── GPS ─────────────────────────────────────────────────────────────
      const { status } = await Location.requestForegroundPermissionsAsync();
      let gpsData = { lat: null, lon: null, accuracy_m: null };

      if (status === 'granted') {
        const location = await Location.getCurrentPositionAsync({
          accuracy: Location.Accuracy.BestForNavigation
        });
        gpsData = {
          lat:        location.coords.latitude,
          lon:        location.coords.longitude,
          accuracy_m: location.coords.accuracy
        };
      }

      setPhotoInfo({
        lat:        gpsData.lat,
        lon:        gpsData.lon,
        accuracy_m: gpsData.accuracy_m,
        width:      manipulated.width,
        height:     manipulated.height,
        timestamp:  new Date().toISOString()
      });

      // ── Envoi API ────────────────────────────────────────────────────────
      const body = {
        image: base64Image,
        gps:   gpsData,
        metadata: {
          timestamp:    new Date().toISOString(),
          image_width:  manipulated.width,
          image_height: manipulated.height,
        }
      };

      const response = await fetch(API_URL, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(body)
      });

      const result = await response.json();
      console.log("Response:", result);

    } catch (error) {
      console.log("Error:", error.message);
    }
  };

  // ── Aperçu photo ────────────────────────────────────────────────────────────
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

        <View style={styles.buttons}>
          <Button
            title="Retake"
            onPress={() => { setPhotoUri(null); setPhotoInfo(null); }}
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
  infoText:    { color: 'white', fontSize: 13, fontFamily: Platform.OS === 'ios' ? 'Courier New' : 'monospace' }
});