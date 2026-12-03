"""
列の名前変更の見破り — 「1つ消えて1つ増えた」が、実は名前が変わっただけかを値で確かめる。

背景:
    取り込み元で email が mail_address に名前だけ変わると、素直な比較では
    「email が消え、mail_address が増えた」に見える。そのまま反映すれば、
    古い列のデータを捨てて新しい列を空から作ることになり、過去の値が消える。

方針:
    - 消えた列と増えた列のうち、型が同じ組だけを候補にする
    - 変更前と変更後の見本(同じ並びの行)で、同じ行の値が一致する割合を出す
      (両方 None の行は数えない)
    - 割合が min_overlap 以上の組を、高い順に1対1で選ぶ
    - 選ばれなかったものは、本当の削除・追加として返す
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

Row = dict[str, Any]


@dataclass
class RenameReport:
    """renames は (古い名前, 新しい名前, 一致の割合)。"""
    renames: list[tuple[str, str, float]] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    added: list[str] = field(default_factory=list)


def _overlap(old_rows: list[Row], new_rows: list[Row], old_col: str, new_col: str) -> float:
    """同じ行で値が一致する割合。両方 None の行は数えない。"""
    compared = same = 0
    for before, after in zip(old_rows, new_rows):
        a, b = before.get(old_col), after.get(new_col)
        if a is None and b is None:
            continue
        compared += 1
        same += a == b
    return same / compared if compared else 0.0


def detect_renames(old_cols: dict[str, str], new_cols: dict[str, str],
                   old_rows: list[Row], new_rows: list[Row],
                   min_overlap: float = 0.9) -> RenameReport:
    """列の型 old_cols / new_cols と、同じ並びの見本の行から、名前変更を見破る。"""
    if not 0 < min_overlap <= 1:
        raise ValueError('min_overlap must be in (0, 1]')
    if len(old_rows) != len(new_rows):
        raise ValueError('sample rows must be aligned one to one')
    gone = sorted(set(old_cols) - set(new_cols))
    came = sorted(set(new_cols) - set(old_cols))
    candidates = []
    for old in gone:
        for new in came:
            if old_cols[old] == new_cols[new]:
                score = _overlap(old_rows, new_rows, old, new)
                if score >= min_overlap:
                    candidates.append((-score, old, new))
    report = RenameReport()
    used_old: set[str] = set()
    used_new: set[str] = set()
    for neg_score, old, new in sorted(candidates):
        if old not in used_old and new not in used_new:
            report.renames.append((old, new, -neg_score))
            used_old.add(old)
            used_new.add(new)
    report.dropped = [c for c in gone if c not in used_old]
    report.added = [c for c in came if c not in used_new]
    return report
