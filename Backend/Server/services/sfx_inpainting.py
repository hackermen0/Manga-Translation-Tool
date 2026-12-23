"""LaMa-based removal of sound effects drawn directly over artwork."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
import numpy as np

from sfx_detection.masker import generate_single_sfx_mask

CONTEXT_PADDING = 24  # px of surrounding artwork given to the model
FIXED_MODEL_SIZE = 512  # used when an exported model rejects dynamic shapes


def erase_sfx(image: np.ndarray, regions: list[list[dict]], session) -> np.ndarray:
    """Erase every SFX polygon from a BGR page, returning the modified image."""
    for points in regions:
        raw_mask = generate_single_sfx_mask(
            image_bgr=image,
            points=points,
            padding=6,
            block_size=21,
            C=5,
            min_area=10,
            dilation_kernel_size=0,  # keep the sharp stroke mask
        )
        _erase_region(image, raw_mask, session)
    return image


def _erase_region(image: np.ndarray, raw_mask: np.ndarray, session) -> None:
    ys, xs = np.where(raw_mask > 0)
    if len(xs) == 0:
        return

    h, w = image.shape[:2]
    xmin, xmax = int(xs.min()), int(xs.max())
    ymin, ymax = int(ys.min()), int(ys.max())

    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, _dilation_kernel_size(xmax - xmin, ymax - ymin)
    )
    dilated_mask = cv2.dilate(raw_mask, kernel, iterations=1)

    window = np.s_[
        max(0, ymin - CONTEXT_PADDING) : min(h, ymax + CONTEXT_PADDING),
        max(0, xmin - CONTEXT_PADDING) : min(w, xmax + CONTEXT_PADDING),
    ]
    patch = image[window].copy()
    if patch.size == 0:
        return

    restored = _run_lama(session, patch, dilated_mask[window])
    stencil = cv2.dilate(raw_mask[window], kernel, iterations=1)
    image[window] = _blend(patch, restored, stencil)


def _dilation_kernel_size(width: int, height: int) -> tuple[int, int]:
    """Larger lettering gets a wider safety margin around its strokes."""
    diagonal = np.sqrt(width**2 + height**2)
    if diagonal > 150:
        return (11, 11)
    if diagonal > 75:
        return (7, 7)
    return (5, 5)


def _run_lama(session, patch: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Inpaint a BGR patch and return it at its original size."""
    height, width = patch.shape[:2]
    # LaMa needs dimensions divisible by 8.
    size = (int(np.ceil(width / 8) * 8), int(np.ceil(height / 8) * 8))

    try:
        output = session.run(None, _build_inputs(session, patch, mask, size))[0]
    except Exception as error:
        if not _is_shape_error(error):
            raise
        size = (FIXED_MODEL_SIZE, FIXED_MODEL_SIZE)
        output = session.run(None, _build_inputs(session, patch, mask, size))[0]

    rgb = np.transpose(output[0], (1, 2, 0))
    rgb = np.clip(rgb * 255.0, 0, 255).astype(np.uint8)
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    return cv2.resize(bgr, (width, height), interpolation=cv2.INTER_LINEAR)


def _build_inputs(session, patch, mask, size: tuple[int, int]) -> dict:
    """Resize to (width, height) and map NCHW tensors onto the model's input names."""
    image = cv2.resize(patch, size, interpolation=cv2.INTER_LINEAR)
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
    image_tensor = np.transpose(image, (2, 0, 1))[None]

    mask = cv2.resize(mask, size, interpolation=cv2.INTER_NEAREST)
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
    return inputs


def _is_shape_error(error: Exception) -> bool:
    message = str(error)
    return any(
        hint in message
        for hint in ("invalid dimensions", "invalid input", "Expected: 512", "Expected: 1")
    )


def _blend(patch: np.ndarray, restored: np.ndarray, stencil: np.ndarray) -> np.ndarray:
    """Feather the restored strokes into the page while protecting screentone."""
    alpha = cv2.GaussianBlur(stencil, (5, 5), 0).astype(np.float32) / 255.0

    # Slight grain so the filled area does not look airbrushed.
    noise = np.random.normal(loc=0.0, scale=1.5, size=restored.shape).astype(np.float32)
    restored = np.clip(restored.astype(np.float32) + noise, 0.0, 255.0).astype(np.uint8)

    # Away from strong edges only a faint blend is applied, which keeps LaMa's
    # smoother output from overwriting clean screentone.
    edges = cv2.Canny(cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY), 50, 150)
    edges = cv2.dilate(edges, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3)), iterations=1)
    alpha[edges == 0] *= 0.15
    alpha = alpha[..., None]

    blended = alpha * restored.astype(np.float32) + (1.0 - alpha) * patch.astype(np.float32)
    return np.clip(blended, 0.0, 255.0).astype(np.uint8)
