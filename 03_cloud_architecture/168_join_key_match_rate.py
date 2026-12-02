"""
結合キーの一致率と「惜しい不一致」の診断 — 結合で NULL が増えた理由を、書き方の違いまで突き止める。

背景:
    LEFT JOIN でマスタを付けたら半分の行が NULL になった。エラーは出ない。
    原因の多くは、値は同じなのに書き方が違うこと(1 と '1'、'001' と '1'、'A01 ' と 'A01')。

方針:
    - 左のキーが右に完全一致する割合(一致率)を出す。NULL のキーは別に数え、割合には入れない
    - 一致しなかったキーのうち、書き方を揃えれば一致するもの(惜しい不一致)を理由つきで数える
        type / whitespace / case / leading_zeros(1つのキーに複数の理由が付くことがある)
    - 実例は sample_size 件まで。一致率が min_rate 未満なら ok は False
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any


def _canon(key: Any) -> str:
    """書き方の違いを揃えた形。"""
    text = str(key).strip().lower().lstrip('0')
    return text or '0'


def _reasons(left: Any, right: Any) -> list[str]:
    """左と右のキーが、どの書き方の違いでずれているか。"""
    reasons: list[str] = []
    a, b = str(left), str(right)
    if type(left) is not type(right):
        reasons.append('type')
    if a != a.strip() or b != b.strip():
        reasons.append('whitespace')
    a, b = a.strip(), b.strip()
    if a != b and a.lower() == b.lower():
        reasons.append('case')
    a, b = a.lower(), b.lower()
    if a != b and a.lstrip('0') == b.lstrip('0'):
        reasons.append('leading_zeros')
    return reasons


@dataclass
class MatchReport:
    """一致率の報告。near_misses は理由ごとの件数、near_miss_samples は (左, 右) の実例。"""
    matched: int = 0
    unmatched: int = 0
    null_keys: int = 0
    near_misses: Counter[str] = field(default_factory=Counter)
    near_miss_samples: list[tuple[Any, Any]] = field(default_factory=list)
    unmatched_samples: list[Any] = field(default_factory=list)
    min_rate: float = 0.0

    @property
    def match_rate(self) -> float:
        """NULL を除いた左のキーのうち、右に完全一致した割合。"""
        total = self.matched + self.unmatched
        return self.matched / total if total else 1.0

    @property
    def ok(self) -> bool:
        """一致率が下限以上か。"""
        return self.match_rate >= self.min_rate


def match_report(left: list[Any], right: list[Any], min_rate: float = 0.99,
                 sample_size: int = 3) -> MatchReport:
    """左のキーの並びを、右のキーの並びに突き合わせる。"""
    if not 0 <= min_rate <= 1:
        raise ValueError('min_rate must be between 0 and 1')
    exact = {k for k in right if k is not None}
    canon = {_canon(k): k for k in exact}
    report = MatchReport(min_rate=min_rate)
    for key in left:
        if key is None:
            report.null_keys += 1
        elif key in exact:
            report.matched += 1
        else:
            report.unmatched += 1
            partner = canon.get(_canon(key))
            if partner is not None:
                report.near_misses.update(_reasons(key, partner))
                if len(report.near_miss_samples) < sample_size:
                    report.near_miss_samples.append((key, partner))
            elif len(report.unmatched_samples) < sample_size:
                report.unmatched_samples.append(key)
    return report
