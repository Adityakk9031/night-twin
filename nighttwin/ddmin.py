"""Delta debugging: the smallest group that still causes the change."""


def ddmin(items, fires):
    """`fires(items)` must already be true. Returns a group where every member is needed."""
    items, parts = list(items), 2
    while len(items) >= 2:
        size = -(-len(items) // parts)
        chunks = [items[i:i + size] for i in range(0, len(items), size)]
        smaller = next((c for c in chunks if fires(c)), None)
        if smaller is not None:
            items, parts = smaller, 2
            continue
        rests = [[i for i in items if i not in c] for c in chunks] if len(chunks) > 2 else []
        smaller = next((r for r in rests if fires(r)), None)
        if smaller is not None:
            items, parts = smaller, max(parts - 1, 2)
        elif parts >= len(items):
            break
        else:
            parts = min(parts * 2, len(items))
    return items
