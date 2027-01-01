"""Turns "whole file", "first N" or "1-3, 7" into a list of 1-based page numbers."""


class PageSelectionError(ValueError):
    pass


def resolve_pages(kind: str, page_count: int, limit: int, first: int | None, ranges: str) -> list:
    if kind == "all":
        pages = list(range(1, page_count + 1))
    elif kind == "first":
        if not first or first < 1:
            raise PageSelectionError("Enter how many pages to test.")
        pages = list(range(1, min(first, page_count) + 1))
    else:
        pages = parse_ranges(ranges, page_count)
    if len(pages) > limit:
        raise PageSelectionError(
            f"You selected {len(pages)} pages. This server allows {limit} per benchmark."
        )
    return pages


def parse_ranges(text: str, page_count: int) -> list[int]:
    chosen: set[int] = set()
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if not parts:
        raise PageSelectionError("Enter pages such as 1-3, 7.")
    for part in parts:
        start, dash, end = (piece.strip() for piece in part.partition("-"))
        if not (start.isascii() and start.isdigit()) or (
            dash and not (end.isascii() and end.isdigit())
        ):
            raise PageSelectionError(f"“{part[:20]}” is not a page or a range such as 1-3.")
        if len(start) > 6 or len(end) > 6:
            raise PageSelectionError(f"This PDF has pages 1 to {page_count}.")
        low, high = int(start), int(end) if dash else int(start)
        if low < 1 or high > page_count:
            raise PageSelectionError(f"This PDF has pages 1 to {page_count}.")
        if low > high:
            raise PageSelectionError(f"“{part}” runs backwards.")
        chosen.update(range(low, high + 1))
    return sorted(chosen)
