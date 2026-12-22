"""Text similarity scoring for possible lost-and-found pairs."""

from difflib import SequenceMatcher
import re

from database import Item


def _similarity(left: str, right: str) -> float:
    left_normalized = " ".join(re.findall(r"[a-z0-9]+", left.casefold()))
    right_normalized = " ".join(re.findall(r"[a-z0-9]+", right.casefold()))
    if not left_normalized or not right_normalized:
        return 0.0
    if left_normalized == right_normalized:
        return 1.0
    left_tokens = set(left_normalized.split())
    right_tokens = set(right_normalized.split())
    token_similarity = len(left_tokens & right_tokens) / len(left_tokens | right_tokens)
    return max(token_similarity, SequenceMatcher(None, left_normalized, right_normalized).ratio())


def match_score(lost_item: Item, found_item: Item) -> float:
    """Return a 0..1 score, weighting the item identity most heavily."""
    score = (
        0.55 * _similarity(lost_item.item_name, found_item.item_name)
        + 0.15 * _similarity(lost_item.category, found_item.category)
        + 0.20 * _similarity(lost_item.location, found_item.location)
        + 0.10 * _similarity(lost_item.description, found_item.description)
    )
    return round(score, 4)
