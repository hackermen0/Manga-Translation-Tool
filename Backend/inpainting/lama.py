"""Redrawing masked pixels with LaMa, run through an ONNX session."""

import cv2
import numpy as np

STRIDE = 8  # LaMa needs dimensions divisible by this
FIXED_MODEL_SIZE = 512  # used when an exported model rejects dynamic shapes


def redraw(session, patch: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Return a copy of a BGR patch with only its masked pixels redrawn."""
    height, width = patch.shape[:2]
    # Mirrored padding rather than resizing, which would resample screentone.
    pad = (0, -height % STRIDE, 0, -width % STRIDE)
    padded = cv2.copyMakeBorder(patch, *pad, cv2.BORDER_REFLECT)
    padded_mask = cv2.copyMakeBorder(mask, *pad, cv2.BORDER_REFLECT)

    try:
        drawn = _run(session, padded, padded_mask)[:height, :width]
    except Exception as error:
        if not _is_shape_error(error):
            raise
        size = (FIXED_MODEL_SIZE, FIXED_MODEL_SIZE)
        small = cv2.resize(patch, size, interpolation=cv2.INTER_LINEAR)
        small_mask = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST)
        drawn = cv2.resize(
            _run(session, small, small_mask), (width, height), interpolation=cv2.INTER_LINEAR
        )

    result = patch.copy()
    result[mask > 0] = drawn[mask > 0]
    return result


def _run(session, patch: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Map a BGR patch and its mask onto the model's NCHW inputs, and back."""
    rgb = cv2.cvtColor(patch, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    image_tensor = np.transpose(rgb, (2, 0, 1))[None]
    mask_tensor = (mask > 0).astype(np.float32)[None, None]

    inputs = {}
    for node in session.get_inputs():
        name = node.name.lower()
        if "mask" in name:
            is_mask = True
        elif "image" in name or "img" in name:
            is_mask = False
        else:
            is_mask = node.shape[1] == 1
        inputs[node.name] = mask_tensor if is_mask else image_tensor

    output = np.transpose(session.run(None, inputs)[0][0], (1, 2, 0))
    drawn = np.clip(np.rint(output * 255.0), 0, 255).astype(np.uint8)
    return cv2.cvtColor(drawn, cv2.COLOR_RGB2BGR)


def _is_shape_error(error: Exception) -> bool:
    message = str(error)
    return any(
        hint in message
        for hint in ("invalid dimensions", "invalid input", "Expected: 512", "Expected: 1")
    )
