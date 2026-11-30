
"""Load the final gUSo MobileNetV3 Large quality classification model.

The quality-only pipeline uses quality_mobilenetv3_final.pth to predict
Fresh, Poor, or Regular. Older quality checkpoints and the old species
checkpoint are not selected by this loader.

GUSO_QUALITY_MODEL_VARIANT may be omitted (defaults to final) or set to
final. Any other value raises an error instead of selecting an older model.

Restart FastAPI after changing backend environment settings.
"""

import logging
import os
from functools import lru_cache
from pathlib import Path

import torch
import torch.nn as nn
from dotenv import load_dotenv
from torchvision import models


logger = logging.getLogger(__name__)

# -----------------------------------------------------
# ENVIRONMENT CONFIGURATION
# -----------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BACKEND_DIR / ".env")

WEIGHTS_DIR = Path(__file__).resolve().parent / "weights"

QUALITY_CLASSES = (
    "fresh",
    "poor",
    "regular",
)

MODEL_FILENAMES = {
    "final": "quality_mobilenetv3_final.pth",
}

QUALITY_MODEL_VARIANT = os.getenv(
    "GUSO_QUALITY_MODEL_VARIANT",
    "final",
).strip().lower()


# -----------------------------------------------------
# MODEL PATH
# -----------------------------------------------------

def _resolve_model_path() -> Path:
    if QUALITY_MODEL_VARIANT != "final":
        raise ValueError(
            "gUSo quality classification uses only the final checkpoint. "
            "Set GUSO_QUALITY_MODEL_VARIANT=final in backend/.env."
        )

    return WEIGHTS_DIR / MODEL_FILENAMES["final"]


# Preserve this constant for existing backend imports.
QUALITY_MODEL_PATH = _resolve_model_path()


# -----------------------------------------------------
# CHECKPOINT CLASS VALIDATION
# -----------------------------------------------------

def _check_class_mapping(checkpoint: dict) -> None:
    """Validate class metadata when included in the checkpoint."""

    metadata = checkpoint.get("metadata")

    sources = [checkpoint]

    if isinstance(metadata, dict):
        sources.append(metadata)

    for source in sources:

        for name in ("class_names", "classes"):
            value = source.get(name)

            if isinstance(value, (list, tuple)):
                if tuple(value) != QUALITY_CLASSES:
                    raise ValueError(
                        f"Checkpoint classes {list(value)!r} "
                        f"do not match expected classes "
                        f"{list(QUALITY_CLASSES)!r}."
                    )

        mapping = source.get("class_to_idx")

        if isinstance(mapping, dict):
            expected = {
                name: index
                for index, name in enumerate(QUALITY_CLASSES)
            }

            if mapping != expected:
                raise ValueError(
                    f"Checkpoint class mapping {mapping!r} "
                    f"does not match expected mapping "
                    f"{expected!r}."
                )

        count = source.get("num_classes")

        if isinstance(count, int):
            if count != len(QUALITY_CLASSES):
                raise ValueError(
                    f"Checkpoint has {count} classes; "
                    f"expected {len(QUALITY_CLASSES)}."
                )


# -----------------------------------------------------
# EXTRACT MODEL WEIGHTS
# -----------------------------------------------------

def _extract_state_dict(checkpoint):
    """Read a PyTorch state_dict from supported checkpoint formats."""

    if not isinstance(checkpoint, dict):
        raise ValueError(
            "Unsupported checkpoint format. "
            "Expected a PyTorch state_dict."
        )

    _check_class_mapping(checkpoint)

    for key in ("model_state_dict", "state_dict"):
        value = checkpoint.get(key)

        if isinstance(value, dict):
            state_dict = value
            break
    else:
        state_dict = checkpoint

    if not state_dict:
        raise ValueError("The model state_dict is empty.")

    if not all(
        isinstance(key, str) and isinstance(value, torch.Tensor)
        for key, value in state_dict.items()
    ):
        raise ValueError(
            "The checkpoint does not contain a valid state_dict."
        )

    # Support checkpoints saved using DataParallel.
    if all(key.startswith("module.") for key in state_dict):
        state_dict = {
            key.removeprefix("module."): value
            for key, value in state_dict.items()
        }

    return state_dict


# -----------------------------------------------------
# LOAD QUALITY MODEL
# -----------------------------------------------------

@lru_cache(maxsize=1)
def load_quality_model():
    """Load MobileNetV3 Large and return (model, device)."""

    if not QUALITY_MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Quality model checkpoint not found: "
            f"{QUALITY_MODEL_PATH}"
        )

    device = torch.device(
        "cuda" if torch.cuda.is_available() else "cpu"
    )

    # Build the architecture used by the ML teammate.
    model = models.mobilenet_v3_large(weights=None)

    in_features = model.classifier[3].in_features

    model.classifier[3] = nn.Linear(
        in_features,
        len(QUALITY_CLASSES),
    )

    # Load weights safely without deserializing model objects.
    checkpoint = torch.load(
        QUALITY_MODEL_PATH,
        map_location="cpu",
        weights_only=True,
    )

    state_dict = _extract_state_dict(checkpoint)

    try:
        model.load_state_dict(
            state_dict,
            strict=True,
        )
    except RuntimeError as exc:
        raise RuntimeError(
            "The selected checkpoint is incompatible with "
            "MobileNetV3 Large and the three gUSo quality classes."
        ) from exc

    model = model.to(device)

    # Inference mode: no training occurs in FastAPI.
    model.eval()

    logger.info(
        "gUSo quality model loaded: %s | "
        "variant=%s | device=%s",
        QUALITY_MODEL_PATH.name,
        QUALITY_MODEL_VARIANT,
        device,
    )

    return model, device
