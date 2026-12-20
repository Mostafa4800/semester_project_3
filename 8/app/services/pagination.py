"""Small page helper for long lists (no extra library)."""
PAGE_SIZE = 50


def page_args(raw_page, total):
    try:
        page = int(raw_page)
    except (TypeError, ValueError):
        page = 1
    pages = max(1, -(-total // PAGE_SIZE))
    page = min(max(1, page), pages)
    return {"page": page, "pages": pages, "total": total,
            "limit": PAGE_SIZE, "offset": (page - 1) * PAGE_SIZE}
