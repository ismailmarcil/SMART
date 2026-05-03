/**
 * Role du fichier :
 * - Fournit un hook React pour piloter la camera depuis les ecrans de l'app.
 *
 * Entrees :
 * - Aucune entree directe : le hook utilise une reference vers CameraView.
 *
 * Sorties :
 * - cameraRef : reference a brancher sur le composant CameraView.
 * - processedImage : image capturee puis preparee pour le backend.
 * - isProcessing : indique si la photo est en cours de traitement.
 * - takePicture : fonction qui capture et traite une photo.
 * - reset : fonction qui efface l'image courante.
 *
 * Role precis :
 * - Encapsule la prise de photo et appelle imageProcessing.ts pour recadrer,
 *   redimensionner et encoder l'image en base64.
 */
import { useRef, useState } from 'react';
import { ProcessedImage, processPhoto } from '../services/imageProcessing';

export function useCamera() {
  const cameraRef = useRef(null);
  const [processedImage, setProcessedImage] = useState<ProcessedImage | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  const takePicture = async () => {
    if (!cameraRef.current) return;
    setIsProcessing(true);
    const photo = await (cameraRef.current as any).takePictureAsync({ shutterSound: false });
    const processed = await processPhoto(photo.uri, photo.width, photo.height);
    setProcessedImage(processed);
    setIsProcessing(false);
  };

  const reset = () => setProcessedImage(null);

  return { cameraRef, processedImage, isProcessing, takePicture, reset };
}
