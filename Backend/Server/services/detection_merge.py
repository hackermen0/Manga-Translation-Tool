"""Adding what detection finds to a page, without touching what is on it already."""

# pyrefly: ignore [missing-import]
import cv2
# pyrefly: ignore [missing-import]
import numpy as np

# Share of a found region that must be free of others for it to be new.
FREE = 0.5
# A smaller region inside a found one is what the user made of it, unless it is only a speck.
SPECK = 0.1
MOST_DELETED = 300


def only_new(
    found: list[list[dict]], existing: list[list[dict]], deleted: list[list[dict]]
) -> list[list[dict]]:
    """
    The found outlines that the page doesn't have yet. One counts as there if other regions cover
    most of it, as after a split, or if one lies inside it, as after making it smaller. Places
    where the user deleted something stay empty.
    """
    outlines = [o for o in (*found, *existing, *deleted) if len(o) >= 3]
    if not outlines:
        return []
    width = int(max(p["x"] for o in outlines for p in o)) + 2
    height = int(max(p["y"] for o in outlines for p in o)) + 2

    def filled(outline: list[dict]) -> np.ndarray:
        mask = np.zeros((height, width), np.uint8)
        if len(outline) >= 3:
            cv2.fillPoly(mask, [np.array([(p["x"], p["y"]) for p in outline], np.int32)], 1)
        return mask.astype(bool)

    there = [filled(o) for o in existing]
    covered = np.zeros((height, width), bool)
    for mask in (*there, *map(filled, deleted)):
        covered |= mask

    new = []
    for outline in found:
        region = filled(outline)
        size = region.sum()
        is_covered = (region & covered).sum() > (1 - FREE) * size
        has_one_inside = any(
            mask.sum() >= SPECK * size and (region & mask).sum() > 0.5 * mask.sum()
            for mask in there
        )
        if size and not is_covered and not has_one_inside:
            new.append(outline)
    return new


def remember_deleted(page: dict, outline: list[dict]) -> None:
    page["deleted"] = [*page.get("deleted", []), outline][-MOST_DELETED:]
