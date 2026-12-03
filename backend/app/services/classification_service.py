
"""gUSo quality classification with preliminary seaweed-content screening.

Pipeline:
    1. CLIP screens images for broad seaweed-like content.
    2. A second CLIP check verifies seaweed is the main image subject.
    3. A third CLIP check compares target Guso against Lato,
       plus a safeguard for other seaweed descriptions
       (experimental heuristic; NOT species verification).
    4. MobileNetV3 Large predicts Fresh / Regular / Poor.
    5. FastAPI stores the classification and original image in PostgreSQL.

Supported quality model variants:
    updated - Previously integrated quality checkpoint.
    final   - Newly trained and verified quality checkpoint.

The CLIP checker does NOT independently verify KAPPAPHYCUS species.

The image eligibility threshold remains preliminary and requires
further evaluation using representative real-world images.
"""

import logging
import math
from collections import defaultdict
from functools import lru_cache

import torch
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from PIL import Image
from sqlalchemy.orm import Session

from app.ml.quality_model_loader import QUALITY_MODEL_VARIANT
from app.ml.quality_predictor import predict_quality
from app.processing.feature_extraction import extract_image_features
from app.database.repository import (
    create_classification_record,
    create_classification_image,
)


logger = logging.getLogger(__name__)

# DEVELOPMENT-ONLY visibility: show screening scores in the mobile app's
# rejection message. Set False before releasing the application publicly.
CLIP_DEBUG_APP_MESSAGE = False
CLIP_DEBUG_BUILD = "guso-quality-variation-prompts-v2"

TARGET_SPECIES = "KAPPAPHYCUS"
QUALITY_MODEL_NAME = "mobilenet_v3_large_quality"
CHECKER_MODEL_NAME = "openai/clip-vit-base-patch32"
    
# Preserve the existing preliminary eligibility threshold.
REQUIRED_SCORE_GAP = 3.0

# Stage 2: the photo should clearly focus on seaweed. Requiring BOTH views
# to be above 1.0 rejected a sample where the center was a strong match
# (3.199) but the full photograph still had a slight positive gap (0.179).
# Keep a positive full-image requirement; allow an especially clear center
# view to rescue a borderline full-image result. These are provisional.
SUBJECT_SCORE_GAP = 1.0
SUBJECT_STRONG_CENTER_GAP = 2.5
SUBJECT_MIN_VIEW_GAP = 0.0

# The second check is intentionally specific to a SEAWEED SAMPLE being
# the main subject. It does not establish species identity.
# Prompts include degraded/aged samples: rejecting poor-quality guso before
# the quality classifier runs would bias the app toward fresh samples.
SUBJECT_PROMPTS = (
    (
        "seaweed_subject",
        "A close-up photograph of a pile of harvested seaweed as the main subject.",
    ),
    (
        "seaweed_subject",
        "A close-up photograph of branching red, brown, or green seaweed covering the image.",
    ),
    (
        "seaweed_subject",
        "A photograph of wet seaweed on a plate or plain surface, including aged or yellowing branching pieces.",
    ),
    (
        "seaweed_subject",
        "A close-up inspection photograph of marine algae with branching wet fronds.",
    ),
    (
        "seaweed_subject",
        "A close-up photograph of a tangled seaweed sample with wilted, discolored, or broken fronds.",
    ),
    (
        "other_subject",
        "A photograph of a person outdoors with grass and a road in the background.",
    ),
    (
        "other_subject",
        "A photograph of a person holding a bag or other objects outdoors.",
    ),
    (
        "other_subject",
        "A photograph of plastic bags, rubbish, and assorted materials on the ground.",
    ),
    (
        "other_subject",
        "A photograph of a person crouching on a grassy field.",
    ),
    (
        "other_subject",
        "A photograph of ordinary land plants, branches, and grass outdoors.",
    ),
    (
        "other_subject",
        "A photograph of a prepared meal, plastic packaging, or other objects with no visible seaweed.",
    ),
    (
        "other_subject",
        "An outdoor photograph of people and scenery rather than a close-up biological specimen.",
    ),
)

# Third-stage experimental guard: CLIP comparisons are not a validated
# Kappaphycus species classifier. Calibrate this margin using labeled Guso
# images alongside Lato/Caulerpa and other seaweeds before relying on it.
# Strict 'both views must favor Guso' logic rejected target-labeled photos
# where the center crop was slightly more Caulerpa-like. The revised
# heuristic uses stronger full-photo evidence + a tolerable center-crop
# disagreement. It still FAILS CLOSED on clearly Lato-like images.
# This is NOT proof of species. Must be validated on many labeled examples.
TARGET_GUSO_MIN_FULL_GAP = 0.25
TARGET_GUSO_MIN_CENTER_GAP = -0.75
TARGET_GUSO_FULL_WEIGHT = 0.75
TARGET_GUSO_COMBINED_GAP = 0.10

# A comparison with generic unrelated seaweed text can be noisy; a modest
# competitor advantage is tolerated, but large gaps still reject the image.
OTHER_SEAWEED_MAX_ADVANTAGE = 2.0

# Distinctive specimen-level prompts help CLIP compare branching Guso with
# bead-like Lato. This check also includes other seaweeds as hard negatives.
# The target prompts intentionally include fresh, regular and poor-looking
# specimens. This is not a species verifier and the thresholds still need
# validation against confirmed examples across all three quality grades.
# Avoid describing color alone: genuine Kappaphycus can be green, brown,
# yellowish or reddish, and color is not reliable evidence of species.
TARGET_SPECIES_PROMPTS = (
    (
        "target_guso",
        "A close-up photograph of Kappaphycus alvarezii guso seaweed, "
        "showing branching tubular fronds that may be thick or thin.",
    ),
    (
        "target_guso",
        "Harvested Eucheuma cottonii or Kappaphycus seaweed on a plate, with "
        "irregular branching stems, not spherical sea-grape beads.",
    ),
    (
        "target_guso",
        "A photo of an aging or poor-quality Kappaphycus guso sample, with "
        "yellowing, limp, tangled, or damaged branching stems.",
    ),
    (
        "target_guso",
        "Fresh or regular-quality Kappaphycus alvarezii seaweed with "
        "green, brown, or reddish branching stems on a plain surface.",
    ),
    (
        "target_guso",
        "A specimen of green, yellowish, brown, or red Kappaphycus guso seaweed "
        "with irregular branched strands and varying thickness.",
    ),
    (
        "lato_caulerpa",
        "A close-up photograph of Lato or Caulerpa lentillifera "
        "sea grapes, with many tiny spherical green beads on stems.",
    ),
    (
        "lato_caulerpa",
        "A dense bunch of bright green sea grapes seaweed "
        "covered with small round grape-like balls.",
    ),
    (
        "lato_caulerpa",
        "A photograph of Caulerpa racemosa seaweed with "
        "rounded bead-shaped ramuli clustered on thin branches.",
    ),
    (
        "lato_caulerpa",
        "Filipino lato seaweed with tightly packed green "
        "grape-shaped spheres and delicate thin stalks.",
    ),
    (
        "lato_caulerpa",
        "Fresh sea grapes Caulerpa seaweed with round green "
        "beads, looking like a cluster of miniature grapes.",
    ),
    (
        "other_seaweed_types",
        "A flat sheet of Ulva sea lettuce green seaweed.",
    ),
    (
        "other_seaweed_types",
        "A specimen of Sargassum seaweed with leaf-like blades "
        "and round air bladders.",
    ),
    (
        "other_seaweed_types",
        "A photograph of delicate Gracilaria seaweed with "
        "thin wiry branching fronds.",
    ),
    (
        "other_seaweed_types",
        "A photograph of feather-shaped Caulerpa seaweed.",
    ),
    (
        "other_seaweed_types",
        "A fan-shaped Padina brown seaweed specimen.",
    ),
)

# The existing CLIP descriptions are preserved.
PROMPTS = (
    (
        "kappaphycus",
        "A close-up photograph of green, yellow, brown, or red branching Kappaphycus guso seaweed.",
    ),
    (
        "kappaphycus",
        "A photograph of harvested Eucheuma cottonii seaweed.",
    ),
    (
        "kappaphycus",
        "Wet, tangled Kappaphycus guso seaweed on a plate, fresh or deteriorating.",
    ),
    (
        "kappaphycus",
        "A pile of green or yellowing Kappaphycus alvarezii seaweed with branching strands.",
    ),
    (
        "kappaphycus",
        "A close-up photo of poor or healthy Kappaphycus guso with branching, limp, or discolored fronds.",
    ),
    (
        "other_seaweed",
        "A close-up photograph of Caulerpa sea grapes seaweed.",
    ),
    (
        "other_seaweed",
        "A photograph of Sargassum floating marine seaweed.",
    ),
    (
        "other_seaweed",
        "A close-up photograph of green Ulva sea lettuce.",
    ),
    (
        "other_seaweed",
        "A photograph of brown Padina marine algae.",
    ),
    (
        "other_seaweed",
        "A photograph of another type of marine algae or seaweed.",
    ),
    (
        "not_seaweed",
        "A dramatic movie poster with red and black graphic art.",
    ),
    (
        "not_seaweed",
        "A movie scene with people and costumes.",
    ),
    (
        "not_seaweed",
        "An anime illustration or digitally drawn cartoon.",
    ),
    (
        "not_seaweed",
        "A photo of a person or a human face.",
    ),
    (
        "not_seaweed",
        "A photograph of a cat or dog.",
    ),
    (
        "not_seaweed",
        "A photograph of a car on the street.",
    ),
    (
        "not_seaweed",
        "A photograph of an electronic device or computer.",
    ),
    (
        "not_seaweed",
        "A photograph of flowers or ordinary land plants.",
    ),
    (
        "not_seaweed",
        "A picture of a book or printed text.",
    ),
    (
        "not_seaweed",
        "A photograph of cooked food that contains no seaweed.",
    ),
)


@lru_cache(maxsize=1)
def _load_checker():
    """Load and cache the CLIP image eligibility checker."""

    from transformers import (
        AutoModelForZeroShotImageClassification,
        AutoProcessor,
    )

    logger.info(
        "Loading image eligibility checker: %s",
        CHECKER_MODEL_NAME,
    )

    processor = AutoProcessor.from_pretrained(
        CHECKER_MODEL_NAME
    )

    model = AutoModelForZeroShotImageClassification.from_pretrained(
        CHECKER_MODEL_NAME
    )

    model.eval()

    return processor, model


def _family_scores(logits: list[float]) -> dict[str, float]:
    """Aggregate image-text scores by prompt family."""

    if len(logits) != len(PROMPTS):
        raise ValueError(
            "CLIP result does not match the eligibility prompts."
        )

    grouped = defaultdict(list)

    for (family, _), score in zip(PROMPTS, logits):
        grouped[family].append(float(score))

    scores = {}

    for family, values in grouped.items():
        largest = max(values)

        scores[family] = (
            largest
            + math.log(
                sum(math.exp(value - largest) for value in values)
            )
            - math.log(len(values))
        )

    return scores


def _decide_eligibility(
    scores: dict[str, float],
) -> tuple[str, float]:
    """Return eligibility status and seaweed-versus-other score gap."""

    seaweed = max(
        scores["kappaphycus"],
        scores["other_seaweed"],
    )

    not_seaweed = scores["not_seaweed"]

    gap = seaweed - not_seaweed

    if gap >= REQUIRED_SCORE_GAP:
        return "eligible", gap

    if gap <= -REQUIRED_SCORE_GAP:
        return "not_seaweed", gap

    return "uncertain", gap


def _subject_scores(logits: list[float]) -> dict[str, float]:
    """Compute balanced, log-mean-exp CLIP scores for the subject check."""

    if len(logits) != len(SUBJECT_PROMPTS):
        raise ValueError("CLIP result does not match subject prompts.")

    grouped: dict[str, list[float]] = defaultdict(list)
    for (family, _), score in zip(SUBJECT_PROMPTS, logits):
        grouped[family].append(float(score))

    scores = {}
    for family, values in grouped.items():
        largest = max(values)
        scores[family] = (
            largest
            + math.log(sum(math.exp(v - largest) for v in values))
            - math.log(len(values))
        )
    return scores


def _passes_subject_guard(full_gap: float, center_gap: float) -> bool:
    """Require broad positive evidence plus at least one strong view.

    The center crop can rescue an otherwise borderline *positive* full
    view; an image scoring below zero in either view stays uncertain.
    """
    both_positive = (
        full_gap >= SUBJECT_MIN_VIEW_GAP
        and center_gap >= SUBJECT_MIN_VIEW_GAP
    )
    one_strong = (
        full_gap >= SUBJECT_SCORE_GAP
        or center_gap >= SUBJECT_STRONG_CENTER_GAP
    )
    return both_positive and one_strong


def _passes_guso_guard(
    full_lato_gap: float,
    center_lato_gap: float,
    full_other_gap: float,
    center_other_gap: float,
) -> bool:
    """Conservative, unvalidated CLIP heuristic; NOT species verification.

    'Other' text is a supporting negative check; strong Guso vs Lato
    evidence must still come from the full image. A strongly Lato-like
    center crop fails even when the full photograph looks like Guso.
    """
    combined_lato_gap = (
        TARGET_GUSO_FULL_WEIGHT * full_lato_gap
        + (1.0 - TARGET_GUSO_FULL_WEIGHT) * center_lato_gap
    )
    return (
        full_lato_gap >= TARGET_GUSO_MIN_FULL_GAP
        and center_lato_gap >= TARGET_GUSO_MIN_CENTER_GAP
        and combined_lato_gap >= TARGET_GUSO_COMBINED_GAP
        and full_other_gap >= -OTHER_SEAWEED_MAX_ADVANTAGE
        and center_other_gap >= -OTHER_SEAWEED_MAX_ADVANTAGE
    )


def _check_seaweed_is_main_subject(
    rgb_image: Image.Image,
    processor,
    model,
) -> dict:
    """Check full image and center crop with fail-closed CLIP margins.

    A positive result is only a heuristic for seaweed as the main subject.
    It is NOT evidence that the species is Kappaphycus.
    """

    width, height = rgb_image.size
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions are invalid.")

    # The center crop discourages acceptance based on small image details.
    # Users should take a clear, centered close-up photo of the seaweed.
    center_crop = rgb_image.crop((
        int(width * 0.15),
        int(height * 0.15),
        max(int(width * 0.85), int(width * 0.15) + 1),
        max(int(height * 0.85), int(height * 0.15) + 1),
    ))

    inputs = processor(
        text=[description for _, description in SUBJECT_PROMPTS],
        images=[rgb_image, center_crop],
        return_tensors="pt",
        padding=True,
    )

    with torch.inference_mode():
        all_logits = model(**inputs).logits_per_image.cpu().tolist()

    margins = []
    for view_name, logits in zip(("full", "center"), all_logits):
        scores = _subject_scores(logits)
        margin = scores["seaweed_subject"] - scores["other_subject"]
        margins.append(margin)
        logger.warning(
            "gUSo CLIP SUBJECT: view=%s | seaweed=%.6f | "
            "other=%.6f | gap=%.6f | required=%.2f",
            view_name,
            scores["seaweed_subject"],
            scores["other_subject"],
            margin,
            SUBJECT_SCORE_GAP,
        )

        # Also record the strongest matching prompt in each family.
        best: dict[str, tuple[float, str]] = {}
        for (family, description), value in zip(SUBJECT_PROMPTS, logits):
            if family not in best or value > best[family][0]:
                best[family] = (float(value), description)
        for family in ("seaweed_subject", "other_subject"):
            score, description = best[family]
            logger.warning(
                "gUSo CLIP SUBJECT TOP: view=%s | family=%s | "
                "score=%.6f | text=%s",
                view_name,
                family,
                score,
                description,
            )

    if len(margins) != 2:
        raise ValueError("CLIP subject checker returned an unexpected batch.")

    return {
        "status": (
            "eligible"
            if _passes_subject_guard(margins[0], margins[1])
            else "uncertain"
        ),
        "full_gap": margins[0],
        "center_gap": margins[1],
    }


def _target_species_scores(logits: list[float]) -> dict[str, float]:
    """Aggregate target-vs-other seaweed CLIP scores by prompt family."""

    if len(logits) != len(TARGET_SPECIES_PROMPTS):
        raise ValueError("CLIP result does not match target species prompts.")

    grouped: dict[str, list[float]] = defaultdict(list)
    for (family, _), score in zip(TARGET_SPECIES_PROMPTS, logits):
        grouped[family].append(float(score))

    scores: dict[str, float] = {}
    for family, values in grouped.items():
        largest = max(values)
        scores[family] = (
            largest
            + math.log(sum(math.exp(v - largest) for v in values))
            - math.log(len(values))
        )
    return scores


def _check_target_guso_appearance(
    rgb_image: Image.Image,
    processor,
    model,
) -> dict:
    """Experimental guard: compare target Guso-like appearance in two views.

    Passing does NOT verify species; CLIP may confuse related seaweed types.
    Images not sufficiently supported are treated as uncertain and must not
    proceed to quality classification.
    """

    width, height = rgb_image.size
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions are invalid.")

    center_crop = rgb_image.crop((
        int(width * 0.15),
        int(height * 0.15),
        max(int(width * 0.85), int(width * 0.15) + 1),
        max(int(height * 0.85), int(height * 0.15) + 1),
    ))

    inputs = processor(
        text=[description for _, description in TARGET_SPECIES_PROMPTS],
        images=[rgb_image, center_crop],
        return_tensors="pt",
        padding=True,
    )

    with torch.inference_mode():
        image_logits = model(**inputs).logits_per_image.cpu().tolist()

    lato_gaps: list[float] = []
    other_gaps: list[float] = []
    for view_name, logits in zip(("full", "center"), image_logits):
        scores = _target_species_scores(logits)

        # Lato is the known high-priority confounder for this application.
        # Previous max() let the generic 'other_seaweed_types' group reject
        # the presumed genuine Guso photo even when Guso outranked Lato.
        lato_gap = scores["target_guso"] - scores["lato_caulerpa"]
        other_gap = scores["target_guso"] - scores["other_seaweed_types"]
        lato_gaps.append(lato_gap)
        other_gaps.append(other_gap)

        logger.warning(
            "gUSo CLIP GUSO GUARD: view=%s | target_guso=%.6f | "
            "lato_caulerpa=%.6f | other_seaweed=%.6f | "
            "lato_gap=%.6f | min_full=%.2f | "
            "other_gap=%.6f | other_tolerance=%.2f",
            view_name,
            scores["target_guso"],
            scores["lato_caulerpa"],
            scores["other_seaweed_types"],
            lato_gap,
            TARGET_GUSO_MIN_FULL_GAP,
            other_gap,
            OTHER_SEAWEED_MAX_ADVANTAGE,
        )

        best: dict[str, tuple[float, str]] = {}
        for (family, description), value in zip(TARGET_SPECIES_PROMPTS, logits):
            value = float(value)
            if family not in best or value > best[family][0]:
                best[family] = (value, description)
        for family in ("target_guso", "lato_caulerpa", "other_seaweed_types"):
            score, description = best[family]
            logger.warning(
                "gUSo CLIP GUSO PROMPT: view=%s | group=%s | "
                "score=%.6f | text=%s",
                view_name,
                family,
                score,
                description,
            )

    if len(lato_gaps) != 2 or len(other_gaps) != 2:
        raise ValueError("CLIP target checker returned an unexpected batch.")

    # Weight the full photo more heavily than the center crop, but reject
    # strong Lato evidence in either view. Broad other-seaweed competition
    # remains a guard. This is a provisional heuristic, NOT identification.
    eligible = _passes_guso_guard(
        lato_gaps[0], lato_gaps[1], other_gaps[0], other_gaps[1]
    )
    return {
        "status": "eligible" if eligible else "uncertain",
        "full_gap": lato_gaps[0],
        "center_gap": lato_gaps[1],
        "full_other_gap": other_gaps[0],
        "center_other_gap": other_gaps[1],
    }


def check_image_eligibility(image: Image.Image) -> dict:
    """Screen for seaweed-like content without claiming species identity."""

    processor, model = _load_checker()

    rgb_image = image.convert("RGB")

    inputs = processor(
        text=[
            description
            for _, description in PROMPTS
        ],
        images=rgb_image,
        return_tensors="pt",
        padding=True,
    )

    with torch.inference_mode():
        logits = (
            model(**inputs)
            .logits_per_image[0]
            .cpu()
            .tolist()
        )

    scores = _family_scores(logits)

    status, margin = _decide_eligibility(scores)
    debug_steps = [f"S1={status}, gap={margin:+.2f} (need +3.00)"]

    logger.warning("gUSo CLIP BUILD: %s", CLIP_DEBUG_BUILD)

    # Diagnostic logging only: leave the existing CLIP decision unchanged.
    # These are raw similarity-derived group scores, not percentages.
    logger.warning(
        "gUSo CLIP SCREEN: status=%s | gap=%.6f | threshold=%.2f | "
        "kappaphycus=%.6f | other_seaweed=%.6f | not_seaweed=%.6f",
        status,
        margin,
        REQUIRED_SCORE_GAP,
        scores["kappaphycus"],
        scores["other_seaweed"],
        scores["not_seaweed"],
    )

    # Find the highest-scoring individual prompt within each family.
    # This helps explain why an unrelated photo may pass the screening.
    best_prompts: dict[str, tuple[float, str]] = {}

    for (family, description), logit in zip(PROMPTS, logits):
        score = float(logit)
        if family not in best_prompts or score > best_prompts[family][0]:
            best_prompts[family] = (score, description)

    for family in ("kappaphycus", "other_seaweed", "not_seaweed"):
        best_score, best_description = best_prompts[family]
        logger.warning(
            "gUSo CLIP BEST PROMPT: group=%s | score=%.6f | text=%s",
            family,
            best_score,
            best_description,
        )

    # Broad CLIP similarity alone accepted an unrelated person photo in
    # testing. Require a separate, tighter SEAWEED-AS-MAIN-SUBJECT check.
    if status == "eligible":
        subject = _check_seaweed_is_main_subject(rgb_image, processor, model)
        logger.warning(
            "gUSo CLIP FINAL: broad=%s | subject=%s | "
            "full_gap=%.6f | center_gap=%.6f",
            status,
            subject["status"],
            subject["full_gap"],
            subject["center_gap"],
        )
        debug_steps.append(
            f"S2={subject['status']}, full={subject['full_gap']:+.2f}, "
            f"center={subject['center_gap']:+.2f} (both >=0, full >=1 or center >=2.5)"
        )
        if subject["status"] != "eligible":
            status = "uncertain"

    # Stage 3: being seaweed is insufficient for gUSo. Compare appearance
    # against common non-target seaweeds, especially Lato/Caulerpa. This is
    # conservative screening, NOT independent species identification.
    if status == "eligible":
        target = _check_target_guso_appearance(rgb_image, processor, model)
        logger.warning(
            "gUSo CLIP TARGET FINAL: status=%s | "
            "full_lato_gap=%.6f | center_lato_gap=%.6f | "
            "full_other_gap=%.6f | center_other_gap=%.6f",
            target["status"],
            target["full_gap"],
            target["center_gap"],
            target["full_other_gap"],
            target["center_other_gap"],
        )
        debug_steps.append(
            f"S3={target['status']}, Guso-Lato "
            f"full={target['full_gap']:+.2f}, center={target['center_gap']:+.2f} "
            f"(full >=+0.25, center >=-0.75, weighted >=+0.10); Guso-other "
            f"full={target['full_other_gap']:+.2f}, "
            f"center={target['center_other_gap']:+.2f} (both need >=-2.00)"
        )
        if target["status"] != "eligible":
            status = "uncertain"

    return {
        "status": status,
        "margin": round(margin, 3),
        "scores": scores,
        # Only consumed by the rejection message in local debug builds.
        "diagnostics": " | ".join(debug_steps),
    }


def _unverified_result(status: str, diagnostics: str = "") -> dict:
    """Return a response without producing a quality prediction."""

    if status == "not_seaweed":
        message = (
            "This image does not appear to contain seaweed. "
            "Please upload a clear photo of KAPPAPHYCUS (guso)."
        )
    else:
        message = (
            "Could not confirm that this is an appropriate KAPPAPHYCUS "
            "(guso) sample. Other seaweeds such as lato are not "
            "supported. Please upload a clear close-up photo of guso."
        )

    # Temporary in-app debug text: preserves the existing JSON response keys
    # and lets the tester see the exact rejecting stage without PowerShell.
    if CLIP_DEBUG_APP_MESSAGE and diagnostics:
        message += (
            f"\n\n[DEV CLIP {CLIP_DEBUG_BUILD}] "
            + diagnostics
        )

    return {
        "classification_id": None,
        "species": None,
        "confidence": 0.0,
        "confidence_percentage": 0.0,
        "model_name": "clip_image_eligibility_screen",
        "quality_grade": None,
        "quality_confidence": None,
        "quality_confidence_percentage": None,
        "color": None,
        "image_quality": None,
        "visual_texture": None,
        "image_features": None,
        "message": message,
        "eligibility_status": status,
    }


def classify_image(
    db: Session,
    image: Image.Image,
    image_bytes: bytes,
    file_name: str,
    mime_type: str,
    user_id: int | None = None,
):
    """Check image eligibility, predict quality, and store a draft record."""

    # STEP 146:
    # Accept the previous updated model and the newly trained final model.
    # Keep unsupported variants disabled in this classification pipeline.
    if QUALITY_MODEL_VARIANT not in ("updated", "final"):
        raise RuntimeError(
            "The gUSo quality service requires the updated or final "
            "checkpoint. Set GUSO_QUALITY_MODEL_VARIANT=updated "
            "or GUSO_QUALITY_MODEL_VARIANT=final and restart FastAPI."
        )

    # Run the existing CLIP seaweed-image eligibility checker.
    # Do not bypass this check when switching quality checkpoints.
    try:
        eligibility = check_image_eligibility(image)

    except Exception as exc:
        logger.exception(
            "Image eligibility model failed"
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "Image eligibility check is unavailable; "
                "no classification was saved."
            ),
        ) from exc

    logger.info(
        "Image eligibility result for %s: %s "
        "(score margin %s)",
        file_name,
        eligibility["status"],
        eligibility["margin"],
    )

    # Do not produce a quality result for rejected/uncertain images.
    if eligibility["status"] != "eligible":
        return _unverified_result(
            eligibility["status"],
            eligibility.get("diagnostics", ""),
        )

    # The selected MobileNetV3 checkpoint predicts quality only.
    quality_prediction = predict_quality(image_bytes)

    quality_grade = quality_prediction["quality_grade"]

    quality_confidence = quality_prediction[
        "quality_confidence"
    ]

    quality_confidence_percentage = round(
        quality_confidence * 100,
        2,
    )

    # Preserve existing image-feature extraction.
    image_features = None
    dominant_color = None
    photographic_quality = None
    visual_texture = None

    try:
        image_features = extract_image_features(image)

        dominant_color = image_features[
            "color"
        ]["dominant_color"]

        photographic_quality = image_features[
            "image_quality"
        ]["image_quality"]

        visual_texture = image_features[
            "texture"
        ]["texture_description"]

    except Exception:
        logger.exception(
            "Optional image feature extraction failed"
        )

    # Preserve the database draft/save/History workflow.
    record = create_classification_record(
        db=db,
        user_id=user_id,
        quality_grade=quality_grade,
        confidence=quality_confidence,
        model_name=QUALITY_MODEL_NAME,
    )

    create_classification_image(
        db=db,
        classification_id=record.classification_id,
        image_bytes=image_bytes,
        file_name=file_name,
        mime_type=mime_type,
    )

    # Preserve the response contract used by Flutter Web and Mobile.
    result = {
        "classification_id": record.classification_id,

        # This is the intended input species, not an AI-verification.
        "species": TARGET_SPECIES,

        "confidence": quality_confidence,
        "confidence_percentage": quality_confidence_percentage,
        "model_name": QUALITY_MODEL_NAME,

        "quality_grade": quality_grade,
        "quality_confidence": quality_confidence,
        "quality_confidence_percentage": (
            quality_confidence_percentage
        ),

        "color": dominant_color,
        "image_quality": photographic_quality,
        "visual_texture": visual_texture,
        "image_features": image_features,

        "species_verified": False,
        "species_source": "user_supplied_target_species",
        "confidence_type": "quality",
        "eligibility_status": "eligible",

        "message": "Classification successful.",
    }

    # Store the complete report in PostgreSQL.
    record.analysis_result = jsonable_encoder(result)

    db.add(record)
    db.commit()

    logger.info(
        "gUSo classification completed using "
        "quality model variant=%s, classification_id=%s",
        QUALITY_MODEL_VARIANT,
        record.classification_id,
    )

    return result
