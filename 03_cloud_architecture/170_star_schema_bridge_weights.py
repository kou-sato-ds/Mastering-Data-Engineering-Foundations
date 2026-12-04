"""
多対多のブリッジ表と配分の重み — 担当が複数いる売上を、二重に数えずに配る。

背景:
    1件の売上に担当営業が2人付いているとき、営業ごとの売上を出そうと素直に結合すると、
    その売上が2回数えられる。全社の合計が実際より多くなるのに、エラーは出ない。
    スター・スキーマでは、間にブリッジ表(グループ → 担当者・重み)を置いて配分する。

方針:
    - ブリッジ表の検査: グループごとの重みの合計が 1、負の重みが無い、同じ組が2行ない
    - 配分: 金額 × 重み を担当者ごとに足す。配分前と配分後の合計は同じになる
    - 知らないグループの売上、検査に通らないブリッジ表では配分しない
"""
from __future__ import annotations

from collections import defaultdict

Bridge = list[tuple[str, str, float]]


def check_bridge(bridge: Bridge, tolerance: float = 1e-9) -> list[str]:
    """ブリッジ表 (グループ, 担当者, 重み) の問題を返す。空なら問題なし。"""
    problems: list[str] = []
    totals: dict[str, float] = defaultdict(float)
    seen: set[tuple[str, str]] = set()
    for group, member, weight in bridge:
        if weight < 0:
            problems.append(f'{group}/{member}: negative weight {weight}')
        if (group, member) in seen:
            problems.append(f'{group}/{member}: listed twice')
        seen.add((group, member))
        totals[group] += weight
    for group in sorted(totals):
        if abs(totals[group] - 1) > tolerance:
            problems.append(f'{group}: weights sum to {totals[group]:g}, not 1')
    return problems


def allocate(facts: list[tuple[str, float]], bridge: Bridge) -> dict[str, float]:
    """(グループ, 金額) の並びを、担当者ごとの金額に配る。"""
    problems = check_bridge(bridge)
    if problems:
        raise ValueError(f'invalid bridge: {problems}')
    members: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for group, member, weight in bridge:
        members[group].append((member, weight))
    result: dict[str, float] = defaultdict(float)
    for group, amount in facts:
        if group not in members:
            raise ValueError(f'unknown group {group}')
        for member, weight in members[group]:
            result[member] += amount * weight
    return dict(result)
