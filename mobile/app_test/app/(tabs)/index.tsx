import { useRef, useState } from 'react';
import {
  View,
  Button,
  Text,
  StyleSheet,
  Image
} from 'react-native';

import { CameraView, useCameraPermissions } from 'expo-camera';

export default function App() {
  const [permission, requestPermission] = useCameraPermissions();
  const cameraRef = useRef(null);

  const [photoUri, setPhotoUri] = useState(null);

  // permission pas encore chargée
  if (!permission) return <View />;

  // permission refusée
  if (!permission.granted) {
    return (
      <View style={styles.center}>
        <Text>No access to camera</Text>
        <Button
          title="Grant permission"
          onPress={requestPermission}
        />
      </View>
    );
  }

  // prendre photo
  const takePicture = async () => {
    if (cameraRef.current) {
      const photo =
        await cameraRef.current.takePictureAsync({shutterSound: false});

      setPhotoUri(photo.uri);
    }
  };

  // si photo prise -> affichage
  if (photoUri) {
    return (
      <View style={styles.container}>
        <Image
          source={{ uri: photoUri }}
          style={styles.preview}
        />

        <View style={styles.buttons}>
          <Button
            title="Retake"
            onPress={() => setPhotoUri(null)}
          />
        </View>
      </View>
    );
  }

  // affichage caméra
  return (
    <View style={styles.container}>
      <CameraView
        ref={cameraRef}
        style={styles.camera}
      />

      {/* carré guide au centre */}
      <View style={styles.overlay}>
        <View style={styles.square} />
      </View>

      <View style={styles.bottomBar}>
        <Button
          title="📸 Take Picture"
          onPress={takePicture}
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },

  camera: {
    flex: 1,
  },

  bottomBar: {
    position: 'absolute',
    bottom: 50,
    width: '100%',
    alignItems: 'center',
  },

  center: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },

  preview: {
    flex: 1,
    resizeMode: 'cover',
  },

  buttons: {
    position: 'absolute',
    bottom: 50,
    width: '100%',
    alignItems: 'center',
  },
   overlay: {
    ...StyleSheet.absoluteFillObject,
    justifyContent: 'center',
    alignItems: 'center',
  },

  square: {
    width: 224,
    height: 224,
    borderWidth: 3,
    borderColor: 'white',
    backgroundColor: 'transparent',
  }
});