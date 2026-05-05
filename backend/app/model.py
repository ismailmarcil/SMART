import torch
import torch.nn.functional as F
from torchvision import transforms
from PIL import Image
import numpy as np

_MODEL_INSTANCE = None

def load_model() -> torch.nn.Module:
    model = torch.hub.load('facebookresearch/dinov2', 'dinov2_vits14')
    model.eval()
    return model

def get_model() -> torch.nn.Module:
    global _MODEL_INSTANCE
    if _MODEL_INSTANCE is None:
        _MODEL_INSTANCE = load_model()
    return _MODEL_INSTANCE

def get_transform() -> transforms.Compose:
    return transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])


def embed_image(image: Image.Image, tracker=None) -> np.ndarray:
    """Prend une image PIL, applique les transformations nécessaires, et retourne l'embedding DINOv2.
    Transformations appliquées : Redimensionnement (256) -> Crop central (224) -> Normalisation
    L'embedding est normalisé pour permettre une comparaison par similarité cosinus."""

    if tracker:
        with tracker.step("get_model"):
            model = get_model()
        with tracker.step("get_transform"):
            transform = get_transform()
            # Resize(256) : Plus petit côté = 256p, plus long = calculé proportionnellement
            # CenterCrop(224) : crop central de 224x224 (pour garder la partie centrale de l'image, souvent la plus informative)
    

    else:
        model = get_model()
        transform = get_transform()

    if tracker:
        # Preprocess image and add batch dimension
        with tracker.step("image_preprocessing"):
            x = transform(image).unsqueeze(0)
    else:
        x = transform(image).unsqueeze(0)

    with torch.no_grad():
        if tracker:
            with tracker.step("dino_forward"):
                # DINOv2 returns a tensor of shape (batch, 384) directly from model(x)
                # or we could extract features. For dinov2, model(x) gives the CLS token directly.
                embedding = model(x)

            with tracker.step("embedding_normalization"):
                embedding = F.normalize(embedding, p=2, dim=-1)
        else:
            embedding = model(x)
            # Normalize to allow cosine similarity matching via inner product or cosine distance
            embedding = F.normalize(embedding, p=2, dim=-1)

    return embedding.squeeze(0).cpu().numpy()