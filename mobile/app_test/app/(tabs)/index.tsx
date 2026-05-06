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
import { LinearGradient } from 'expo-linear-gradient'; // npx expo install expo-linear-gradient
import { GestureHandlerRootView, PinchGestureHandler } from 'react-native-gesture-handler';

import { SQUARE_SCREEN_SIZE } from '../../constants/config';
import { useLocation } from '../../services/useLocation';
import { useMonumentRecognition } from '../../services/useMonumentRecognition';

export default function CameraScreen() {
  const [permission, requestPermission] = useCameraPermissions();
  const cameraRef = useRef(null);
  const { currentLocation } = useLocation();

  const {
    state,
    recognizedMonument,
    lastError,
    isProcessing,
    restartRecognition,
    zoom,           
    onPinchStart,   
    onPinchUpdate,  
  } = useMonumentRecognition({
    cameraRef,
    currentLocation,
    scanInterval: 2000,
    autoStart: true,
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

  // ── PAGE RÉSULTAT ──────────────────────────────────────────────────────────
  if (state === 'recognized' && recognizedMonument) {
    const monumentData  = recognizedMonument.monumentData;
    const recognized    = monumentData?.recognized;
    const label         = monumentData?.label;
    const confidence    = monumentData?.confidence;
    const description   = monumentData?.description;

    return (
      // 5. Dégradé de fond crème → blanc cassé
      <LinearGradient colors={['#f5f0e8', '#ffffff']} style={styles.container}>
        <ScrollView contentContainerStyle={styles.scrollContent}>

          {/* 6. Logo en haut à gauche */}
          <View style={styles.resultHeader}>
            <Image
              source={require('../../assets/images/logo.png')}
              style={styles.logo}
            />
          </View>

          {/* Label + confidence */}
          <View style={styles.labelContainer}>
            {recognized && label ? (
              <>
                <Text style={styles.labelText}>{label}</Text>
                {confidence && (
                  <View style={styles.confidenceBadge}>
                    <Text style={styles.confidenceBadgeText}>
                      {Math.round(confidence * 100)}% de confiance
                    </Text>
                  </View>
                )}
              </>
            ) : (
              <Text style={styles.labelTextUnknown}>Monument non reconnu</Text>
            )}
          </View>

          {/* 7. Image dans un cadre avec ombre */}
          <View style={styles.imageFrame}>
            <Image
              source={{ uri: recognizedMonument.capturedImage.uri }}
              style={styles.previewNew}
            />
          </View>

          {/* 9. Description dans une carte */}
          {recognized && description && (
            <View style={styles.descriptionCard}>
              <Text style={styles.descriptionLabel}>À propos</Text>
              <Text style={styles.descriptionText}>{description}</Text>
            </View>
          )}

          {/* Bouton Retake */}
          <View style={styles.retakeContainer}>
            <View style={styles.retakeButton}>
              <Button title="Scanner un nouveau monument" onPress={restartRecognition} color="#8B6914" />
            </View>
          </View>

        </ScrollView>
      </LinearGradient>
    );
  }

  // ── PAGE CAMÉRA ────────────────────────────────────────────────────────────
  return (
    <GestureHandlerRootView style={styles.container}>
      <PinchGestureHandler
        onActivated={() => onPinchStart()}
        onGestureEvent={(e) => onPinchUpdate(e.nativeEvent.scale)}
      >
        <View style={styles.container}>
          <CameraView ref={cameraRef} style={styles.camera} zoom={zoom}/>

          {/* 1. Suppression infoOverlay — GPS retiré */}

          {/* 3. Logo en haut à gauche */}
          <View style={styles.cameraHeader}>
            <Image
              source={require('../../assets/images/logo.png')}
              style={styles.logo}
            />
          </View>

          {/* 2. Cadre avec coins arrondis */}
          <View style={styles.overlay}>
            <View style={styles.squareCornerWrapper}>
              {/* Coin haut gauche */}
              <View style={[styles.corner, styles.cornerTL]} />
              {/* Coin haut droite */}
              <View style={[styles.corner, styles.cornerTR]} />
              {/* Coin bas gauche */}
              <View style={[styles.corner, styles.cornerBL]} />
              {/* Coin bas droite */}
              <View style={[styles.corner, styles.cornerBR]} />
            </View>
          </View>

          {/* 4. Instructions sous le carré */}
          <View style={styles.instructionsOverlay}>
            {isProcessing ? (
              <View style={styles.analysingBadge}>
                <Text style={styles.analysingText}>⏳ Veuillez patienter...</Text>
              </View>
            ) : (
              <>
                <Text style={styles.instructionsText}>Cadrez le monument à l'intérieur du carré</Text>
                <Text style={styles.instructionsSubtext}>
                  La reconnaissance démarre automatiquement
                </Text>
              </>
            )}
          </View>

          {/* Erreurs */}
          {lastError && (
            <View style={styles.errorOverlay}>
              <Text style={styles.errorText}>⚠️ Erreur de connexion</Text>
            </View>
          )}
        </View>
      </PinchGestureHandler>
    </GestureHandlerRootView>

  );
}

const CORNER_SIZE = 28;
const CORNER_THICKNESS = 3;
const CORNER_RADIUS = 6;

const styles = StyleSheet.create({
  container:  { flex: 1 },
  camera:     { flex: 1 },
  center:     { flex: 1, justifyContent: 'center', alignItems: 'center' },

  // ── Caméra ──────────────────────────────────────────────────────────────
  cameraHeader: {
    position: 'absolute',
    top: 52,
    left: 20,
    zIndex: 10,
  },
  logo: {
    width: 100,
    height: 100,
    resizeMode: 'contain',
  },
  overlay: {
    ...StyleSheet.absoluteFillObject,
    justifyContent: 'center',
    alignItems: 'center',
  },

  // 2. Carré avec coins stylisés au lieu d'un simple border
  squareCornerWrapper: {
    width: SQUARE_SCREEN_SIZE,
    height: SQUARE_SCREEN_SIZE,
    position: 'relative',
  },
  corner: {
    position: 'absolute',
    width: CORNER_SIZE,
    height: CORNER_SIZE,
    borderColor: 'white',
  },
  cornerTL: {
    top: 0, left: 0,
    borderTopWidth: CORNER_THICKNESS,
    borderLeftWidth: CORNER_THICKNESS,
    borderTopLeftRadius: CORNER_RADIUS,
  },
  cornerTR: {
    top: 0, right: 0,
    borderTopWidth: CORNER_THICKNESS,
    borderRightWidth: CORNER_THICKNESS,
    borderTopRightRadius: CORNER_RADIUS,
  },
  cornerBL: {
    bottom: 0, left: 0,
    borderBottomWidth: CORNER_THICKNESS,
    borderLeftWidth: CORNER_THICKNESS,
    borderBottomLeftRadius: CORNER_RADIUS,
  },
  cornerBR: {
    bottom: 0, right: 0,
    borderBottomWidth: CORNER_THICKNESS,
    borderRightWidth: CORNER_THICKNESS,
    borderBottomRightRadius: CORNER_RADIUS,
  },

  // 4. Instructions
  instructionsOverlay: {
    position: 'absolute',
    bottom: 80,
    left: 20,
    right: 20,
    alignItems: 'center',
    gap: 6,
  },
  instructionsText: {
    color: 'white',
    fontSize: 18,
    fontWeight: '600',
    textAlign: 'center',
    textShadowColor: 'rgba(0,0,0,0.8)',
    textShadowOffset: { width: 0, height: 1 },
    textShadowRadius: 8,
  },
  instructionsSubtext: {
    color: 'rgba(255,255,255,0.75)',
    fontSize: 13,
    textAlign: 'center',
    textShadowColor: 'rgba(0,0,0,0.6)',
    textShadowOffset: { width: 0, height: 1 },
    textShadowRadius: 6,
  },
  analysingBadge: {
    backgroundColor: 'rgba(245,158,11,0.9)',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
  },
  analysingText: {
    color: 'white',
    fontWeight: '600',
    fontSize: 14,
  },

  errorOverlay: {
    position: 'absolute',
    bottom: 140,
    left: 20,
    right: 20,
    backgroundColor: 'rgba(220,38,38,0.9)',
    borderRadius: 10,
    padding: 12,
    alignItems: 'center',
  },
  errorText: { color: 'white', fontSize: 13, fontWeight: '600' },

  // ── Résultat ─────────────────────────────────────────────────────────────
  scrollContent: {
    flexGrow: 1,
    alignItems: 'center',
    paddingBottom: 48,
  },
  resultHeader: {
    width: '100%',
    paddingTop: 52,
    paddingHorizontal: 20,
    marginBottom: 8,
  },

  // Label
  labelContainer: {
    width: '100%',
    paddingHorizontal: 24,
    paddingTop: 16,
    paddingBottom: 20,
    alignItems: 'center',
    gap: 10,
  },
  labelText: {
    fontSize: 26,
    fontWeight: '700',
    color: '#1a1208',
    textAlign: 'center',
    letterSpacing: 0.3,
  },
  confidenceBadge: {
    backgroundColor: '#8B6914',
    paddingHorizontal: 12,
    paddingVertical: 4,
    borderRadius: 20,
  },
  confidenceBadgeText: {
    color: 'white',
    fontSize: 12,
    fontWeight: '600',
    letterSpacing: 0.5,
  },
  labelTextUnknown: {
    fontSize: 20,
    fontWeight: '600',
    color: '#aaa',
    textAlign: 'center',
  },

  // 7. Image dans un cadre
  imageFrame: {
    width: '88%',
    borderRadius: 16,
    overflow: 'hidden',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.15,
    shadowRadius: 12,
    elevation: 8,
  },
  previewNew: {
    width: '100%',
    aspectRatio: 1,
    resizeMode: 'cover',
  },

  // 9. Carte description
  descriptionCard: {
    width: '88%',
    marginTop: 20,
    backgroundColor: 'white',
    borderRadius: 14,
    padding: 18,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.07,
    shadowRadius: 8,
    elevation: 3,
    gap: 8,
  },
  descriptionLabel: {
    fontSize: 11,
    fontWeight: '700',
    color: '#8B6914',
    letterSpacing: 1.2,
    textTransform: 'uppercase',
  },
  descriptionText: {
    fontSize: 15,
    color: '#3a3020',
    lineHeight: 23,
    textAlign: 'left',
  },

  // Retake
  retakeContainer: {
    marginTop: 28,
    width: '88%',
  },
  retakeButton: {
    borderRadius: 12,
    overflow: 'hidden',
    borderWidth: 1.5,
    borderColor: '#8B6914',
  },
});