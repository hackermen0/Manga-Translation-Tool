"""Score the trained model on masks checked by hand, and export it to ONNX.

    python -m letter_segmentation.export --index index --images images --run run_full

Compares it with the rule-based masks on books kept out of training. The model
is worth using only if it beats them.
"""

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import torch

from .data import LetterCrops, load_index
from .model import LetterNet
from .train import gold_crops, score

sys.path.append(str(Path(__file__).resolve().parent.parent))
from inpainting.text_mask import GROW, letter_mask  # noqa: E402


def by_rules(planes: torch.Tensor, kinds: list[str]) -> torch.Tensor:
    """The masks the app makes without a model."""
    masks = []
    for sample, kind in zip((planes.numpy() * 255).round().astype(np.uint8), kinds):
        image = np.ascontiguousarray(sample[:3].transpose(1, 2, 0))
        masks.append(letter_mask(image, sample[3], on_paper=kind == "text") > 0)
    return torch.from_numpy(np.stack(masks)).int()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True, help="folder written by train")
    parser.add_argument("--limit", type=int, default=1500, help="pieces of lettering to score")
    parser.add_argument("--earlier", type=Path, help="an exported model to score as well")
    args = parser.parse_args()

    model = LetterNet(pretrained=False)
    model.load_state_dict(torch.load(args.run / "best.pt", map_location="cpu", weights_only=True))
    model.eval()
    path = args.run / "letter_segmentation.onnx"
    size = {2: "height", 3: "width"}
    torch.onnx.export(
        model,
        torch.zeros(1, 4, 512, 512),
        str(path),
        input_names=["planes"],
        output_names=["logits"],
        dynamic_axes={"planes": size, "logits": size},
        opset_version=17,
        dynamo=False,
    )

    import onnxruntime

    session = onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    sample = np.random.default_rng(0).random((1, 4, 384, 640), np.float32)
    with torch.no_grad():
        expected = model(torch.from_numpy(sample)).numpy()
    difference = float(np.abs(session.run(None, {"planes": sample})[0] - expected).max())
    if difference > 1e-2:
        raise SystemExit(f"The exported model differs from the trained one by {difference:.4f}")

    pages = load_index(args.index / "test.jsonl")
    crops, by_hand = gold_crops(pages, args.images), True
    if not crops.items:
        # Not every book has checked masks. The rest were made by a model,
        # so they are a weaker proof, which the report has to say.
        crops, by_hand = LetterCrops(pages, args.images, augment=False), False
    chosen = []
    for kind in ("text", "sfx"):
        items = [(p, i) for p, i in crops.items if crops.pages[p]["letters"][i]["kind"] == kind]
        chosen += items[:: max(1, -(-2 * len(items) // args.limit))]
    crops.items = chosen
    seconds = []

    def by_model(session):
        def predict(planes: torch.Tensor, kinds: list[str]) -> torch.Tensor:
            masks = []
            for one in planes.numpy():
                began = time.perf_counter()
                marked = session.run(None, {"planes": one[None]})[0][0, 0] > 0
                seconds.append(time.perf_counter() - began)
                # Grown as the app grows it, and as the rules grow theirs.
                kernel = np.ones((2 * GROW + 1, 2 * GROW + 1), np.uint8)
                masks.append(cv2.dilate(marked.astype(np.uint8), kernel))
            return torch.from_numpy(np.stack(masks))

        return predict

    report = {
        "scored": len(crops),
        "against_checked_masks": by_hand,
        # Both add a border around letters, which is not held against them.
        "model": score(by_model(session), crops, slack=GROW + 1),
        "rules": score(by_rules, crops, slack=GROW + 1),
        "seconds_per_crop": round(float(np.median(seconds)), 3) if seconds else None,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    if args.earlier:
        earlier = onnxruntime.InferenceSession(str(args.earlier), providers=["CPUExecutionProvider"])
        report["earlier"] = score(by_model(earlier), crops, slack=GROW + 1)
    (args.run / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Wrote {path} ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
