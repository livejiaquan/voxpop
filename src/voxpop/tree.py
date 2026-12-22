"""Breadth-first comment budgeting: with a limit of N comments, keep the N closest to the post
(all top-level replies first, then their replies), so one long sub-thread cannot crowd out the rest."""
from __future__ import annotations

from collections import deque
from typing import Any, Callable

from .models import Item


def build_tree(root_node: Any, to_item: Callable[[Any], Item | None], children: Callable[[Any], list],
               budget: int) -> tuple[Item | None, bool]:
    root = to_item(root_node)
    if root is None:
        return None, False
    queue = deque([(root_node, root)])
    left, truncated = budget, False
    while queue:
        node, item = queue.popleft()
        for ch in children(node) or []:
            if left <= 0:
                truncated = True
                break
            it = to_item(ch)
            if it is None:
                continue
            item.replies.append(it)
            left -= 1
            queue.append((ch, it))
    return root, truncated
