from __future__ import annotations

import math
from typing import Iterable


def _top(items: list[str], k: int) -> list[str]:
    if k <= 0:
        return []
    return items[:k]


def precision_at_k(retrieved: list[str], relevant: Iterable[str], k: int) -> float:
    top = _top(retrieved, k)
    if not top:
        return 0.0
    relevant_set = set(relevant)
    hits = sum(1 for item in top if item in relevant_set)
    return hits / len(top)


def recall_at_k(retrieved: list[str], relevant: Iterable[str], k: int) -> float:
    relevant_set = set(relevant)
    if not relevant_set:
        return 1.0
    top = _top(retrieved, k)
    hits = sum(1 for item in top if item in relevant_set)
    return hits / len(relevant_set)


def mean_reciprocal_rank(retrieved: list[str], relevant: Iterable[str]) -> float:
    relevant_set = set(relevant)
    for index, item in enumerate(retrieved, start=1):
        if item in relevant_set:
            return 1.0 / index
    return 0.0


def dcg_at_k(retrieved: list[str], relevant: Iterable[str], k: int) -> float:
    relevant_set = set(relevant)
    score = 0.0
    for index, item in enumerate(_top(retrieved, k), start=1):
        relevance = 1.0 if item in relevant_set else 0.0
        score += relevance / math.log2(index + 1)
    return score


def ndcg_at_k(retrieved: list[str], relevant: Iterable[str], k: int) -> float:
    relevant_set = set(relevant)
    if not relevant_set:
        return 1.0
    ideal_hits = min(len(relevant_set), max(k, 0))
    ideal = sum(1.0 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
    if ideal == 0.0:
        return 0.0
    return dcg_at_k(retrieved, relevant_set, k) / ideal


def average(values: Iterable[float]) -> float:
    values = list(values)
    if not values:
        return 0.0
    return sum(values) / len(values)


def rate(flags: Iterable[bool]) -> float:
    flags = list(flags)
    if not flags:
        return 0.0
    return sum(1 for flag in flags if flag) / len(flags)
