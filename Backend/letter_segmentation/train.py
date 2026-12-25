"""Train the letter segmentation model. Stop and start again at any time.

    python -m letter_segmentation.train --index index --images images --output run --books 4
    python -m letter_segmentation.train --index index --images images --output run_full

The first is a short trial on a few books. Repeating a command goes on from its
last checkpoint, which suits Kaggle's and Colab's limited sessions.
"""

import argparse
import json
import time
from pathlib import Path

import torch
from torch.nn import functional as F
from torch.utils.data import DataLoader, WeightedRandomSampler

from .data import IGNORE, LetterCrops, load_index
from .model import LetterNet


def loss_of(logits: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    """Cross-entropy plus Dice, without the pixels marked to be ignored."""
    logits, known = logits[:, 0], (target != IGNORE).float()
    truth = (target == 1).float()
    entropy = F.binary_cross_entropy_with_logits(logits, truth, reduction="none")
    guess = torch.sigmoid(logits) * known
    shared = (guess * truth).sum((1, 2))
    dice = 1 - (2 * shared + 1) / (guess.sum((1, 2)) + truth.sum((1, 2)) + 1)
    return (entropy * known).sum() / known.sum().clamp(min=1) + dice.mean()


@torch.no_grad()
def score(predict, crops: LetterCrops, batch: int = 8, workers: int = 0, slack: int = 0) -> dict:
    """Overlap, missed letter pixels and wrongly marked artwork, by kind.

    `predict` maps a batch of inputs, and the kind of each, to masks that are
    above 0 on letters. Pixels within `slack` of a letter are never wrong.
    Counts are summed over all crops, so large lettering weighs more.
    """
    sums = {kind: torch.zeros(3, dtype=torch.float64) for kind in ("text", "sfx")}
    kinds = [crops.pages[page]["letters"][index]["kind"] for page, index in crops.items]
    done = 0
    for planes, target in DataLoader(crops, batch, num_workers=workers):
        marked = predict(planes, kinds[done : done + len(target)]).cpu() > 0
        letter = target == 1
        near = F.max_pool2d(letter[:, None].float(), 2 * slack + 1, 1, slack)[:, 0] > 0
        known = (target != IGNORE) & (~near | letter)
        for row in range(len(target)):
            hit = (marked[row] & letter[row]).sum()
            sums[kinds[done]] += torch.stack(
                [hit, letter[row].sum() - hit, (marked[row] & ~letter[row] & known[row]).sum()]
            )
            done += 1
    result = {}
    for kind, (hit, missed, wrong) in sums.items():
        if hit + missed > 0:
            result[kind] = {
                "overlap": round(float(hit / (hit + missed + wrong)), 4),
                "missed": round(float(missed / (hit + missed)), 4),
                "wrong": round(float(wrong / max(hit + wrong, 1)), 4),
            }
    return result


def gold_crops(pages: list[dict], images: Path) -> LetterCrops:
    """Crops around the lettering whose masks a person painted or chose."""
    crops = LetterCrops(pages, images, augment=False)
    crops.items = [
        (page, index) for page, index in crops.items if crops.pages[page]["letters"][index]["gold"]
    ]
    return crops


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--index", type=Path, required=True, help="folder written by prepare")
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="checkpoints and scores")
    parser.add_argument("--fonts", type=Path, help="Japanese fonts for synthetic lettering")
    parser.add_argument("--books", type=int, help="train on this many books only")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--crops", type=int, default=16000, help="crops shown per epoch")
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--rate", type=float, default=1e-3)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--hours", type=float, default=11.0, help="stop before this long")
    args = parser.parse_args()

    started = time.time()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    pages = load_index(args.index / "train.jsonl")
    if args.books:
        chosen = sorted({page["book"] for page in pages})[: args.books]
        pages = [page for page in pages if page["book"] in chosen]
    crops = LetterCrops(pages, args.images, augment=True, fonts=args.fonts)
    checked = LetterCrops(load_index(args.index / "validation.jsonl"), args.images, augment=False)
    checked.items = checked.items[:: max(1, len(checked.items) // 1000)]
    print(f"{len(crops)} pieces of lettering, {len(crops.fonts)} fonts, on {device}")

    model = LetterNet().to(device)
    optimizer = torch.optim.AdamW(model.parameters(), args.rate, weight_decay=1e-4)
    steps = args.epochs * (args.crops // args.batch)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimizer, args.rate, total_steps=steps)
    scaler = torch.amp.GradScaler(device, enabled=device == "cuda")
    args.output.mkdir(parents=True, exist_ok=True)
    checkpoint, best, first = args.output / "last.pt", -1.0, 0
    if checkpoint.exists():
        saved = torch.load(checkpoint, map_location=device, weights_only=True)
        if saved["steps"] != steps:
            raise SystemExit("Epochs, crops or batch differ from the saved run; use a new --output.")
        model.load_state_dict(saved["model"])
        optimizer.load_state_dict(saved["optimizer"])
        schedule.load_state_dict(saved["schedule"])
        scaler.load_state_dict(saved["scaler"])
        best, first = saved["best"], saved["epoch"] + 1
        print(f"Going on from epoch {first}")

    longest = 0.0
    for epoch in range(first, args.epochs):
        if time.time() - started + 1.2 * longest > args.hours * 3600:
            print("Out of time. Run the same command again to go on.")
            break
        began = time.time()
        sampler = WeightedRandomSampler(crops.weights(), args.crops)
        loader = DataLoader(
            crops, args.batch, sampler=sampler, num_workers=args.workers, drop_last=True
        )
        model.train()
        total = 0.0
        for planes, target in loader:
            with torch.autocast(device, enabled=device == "cuda"):
                logits = model(planes.to(device))
            loss = loss_of(logits.float(), target.to(device))
            optimizer.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            schedule.step()
            total += loss.item()

        model.eval()
        result = score(lambda planes, _: model(planes.to(device))[:, 0], checked, args.batch, args.workers)
        mean = sum(kind["overlap"] for kind in result.values()) / max(len(result), 1)
        longest = max(longest, time.time() - began)
        line = {"epoch": epoch, "loss": round(total / len(loader), 4), **result}
        print(json.dumps(line), flush=True)
        with (args.output / "scores.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(line) + "\n")
        if mean > best:
            best = mean
            torch.save(model.state_dict(), args.output / "best.pt")
        # Written aside first, so a session that ends here can't spoil it.
        partial = checkpoint.with_suffix(".tmp")
        torch.save(
            {
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "schedule": schedule.state_dict(),
                "scaler": scaler.state_dict(),
                "steps": steps,
                "epoch": epoch,
                "best": best,
            },
            partial,
        )
        partial.replace(checkpoint)


if __name__ == "__main__":
    main()
