"""The English on all pages of a series, to change a name everywhere without translating again."""

from services import series_store
from services import workspace_store as store


def _pages(series_id: str):
    for chapter in series_store.chapters_of(series_id):
        workspace_id = chapter["workspace_id"]
        for page in store.load_state(workspace_id)["pages"]:
            yield chapter, str(int(page["page_id"].replace("page_", ""))), page


def every_text(series_id: str) -> list[dict]:
    return [
        {
            "workspace_id": chapter["workspace_id"],
            "chapter": chapter["name"],
            "page_id": page_id,
            "bubble_id": bubble["id"],
            "text": bubble["en_text"],
        }
        for chapter, page_id, page in _pages(series_id)
        for bubble in page.get("bubbles", [])
        if (bubble.get("en_text") or "").strip()
    ]


def change(series_id: str, changes: list[dict]) -> int:
    """
    Replace texts, each only if it still is what it was when the user agreed. Returns how many
    were replaced. The same change with `before` and `after` swapped undoes it.
    """
    done = 0
    with store._lock:
        own = {c["workspace_id"] for c in series_store.chapters_of(series_id)}
        by_page: dict[tuple[str, str], list[dict]] = {}
        for item in changes:
            if item["workspace_id"] in own:
                by_page.setdefault((item["workspace_id"], item["page_id"]), []).append(item)
        for (workspace_id, page_id), items in by_page.items():
            with store.edit_page(workspace_id, page_id) as page:
                for item in items:
                    for bubble in page["bubbles"]:
                        if bubble["id"] == item["bubble_id"] and bubble.get("en_text") == item["before"]:
                            bubble["en_text"] = item["after"]
                            done += 1
                    # What Gemini answered is used again for free, so it must not bring the old name back.
                    for answer in page.get("translations", []):
                        if answer["en"] == item["before"]:
                            answer["en"] = item["after"]
    return done
