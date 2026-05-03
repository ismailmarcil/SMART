/**
 * Role du fichier :
 * - Prepare une photo prise par la camera avant son envoi au backend.
 *
 * Entrees :
 * - URI locale de la photo brute.
 * - Largeur et hauteur originales de la photo.
 *
 * Sorties :
 * - Un objet ProcessedImage contenant l'URI de l'image traitee, ses dimensions
 *   finales et son contenu encode en base64.
 *
 * Role precis :
 * - Recadre la photo sur la zone carree affichee a l'ecran.
 * - Redimensionne l'image au format attendu par le backend.
 * - Lit l'image finale en base64 pour pouvoir l'envoyer dans une requete JSON.
 */
import * as ImageManipulator from 'expo-image-manipulator';
import * as FileSystem from 'expo-file-system/legacy';
import { Dimensions } from 'react-native';
import { SQUARE_SCREEN_SIZE, OUTPUT_SIZE } from '../constants/config';

export interface ProcessedImage {
  uri:    string;
  width:  number;
  height: number;
  base64: string;
}

export async function processPhoto(rawUri: string, rawWidth: number, rawHeight: number): Promise<ProcessedImage> {
  const { width: screenWidth, height: screenHeight } = Dimensions.get('window');

  const scaleX = rawWidth  / screenWidth;
  const scaleY = rawHeight / screenHeight;
  const squareInImagePixels = SQUARE_SCREEN_SIZE * Math.min(scaleX, scaleY);
  const originX = (rawWidth  - squareInImagePixels) / 2;
  const originY = (rawHeight - squareInImagePixels) / 2;

  const manipulated = await ImageManipulator.manipulateAsync(
    rawUri,
    [
      { crop: { originX: Math.round(originX), originY: Math.round(originY), width: Math.round(squareInImagePixels), height: Math.round(squareInImagePixels) } },
      { resize: { width: OUTPUT_SIZE, height: OUTPUT_SIZE } }
    ],
    { compress: 1.0, format: ImageManipulator.SaveFormat.JPEG }
  );

  const base64 = await FileSystem.readAsStringAsync(manipulated.uri, {
    encoding: FileSystem.EncodingType.Base64
  });

  return { uri: manipulated.uri, width: manipulated.width, height: manipulated.height, base64 };
}
