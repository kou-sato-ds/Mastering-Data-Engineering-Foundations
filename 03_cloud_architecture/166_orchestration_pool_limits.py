"""
同時実行の枠(プール) — 業務 DB などを守るため、同時に走る仕事の数を枠で絞る。

背景:
    夜間バッチを全部いっせいに走らせると、業務 DB への接続が上限を超え、
    取り込みだけでなく業務システムまで遅くなる。

方針(Airflow の pool と同じ考え方):
    - 枠ごとに同時に走れる数を決める。枠を使う仕事は空きが出るまで待つ
    - 枠を使わない仕事(pool=None)は待たずにすぐ始める
    - 並べた順に始める(先に並べたものほど優先)
    - 各仕事の (開始, 終了) と、全部終わる時刻を返す。単位は分
    - 知らない枠・1未満の枠・負の所要時間・同じ名前の仕事は止める
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    """仕事1つ。minutes は所要時間(分)、pool は使う枠の名前。"""
    name: str
    minutes: int
    pool: str | None = None


def schedule(tasks: list[Task], pools: dict[str, int]) -> tuple[dict[str, tuple[int, int]], int]:
    """(仕事ごとの (開始, 終了), 全部終わる時刻) を返す。"""
    for pool, size in pools.items():
        if size < 1:
            raise ValueError(f'pool {pool} must allow at least 1 task')
    names = [t.name for t in tasks]
    if len(set(names)) != len(names):
        raise ValueError('task names must be unique')
    free: dict[str, list[int]] = {p: [0] * size for p, size in pools.items()}
    result: dict[str, tuple[int, int]] = {}
    for task in tasks:
        if task.minutes < 0:
            raise ValueError(f'{task.name}: minutes must not be negative')
        if task.pool is None:
            start = 0
        elif task.pool in free:
            start = heapq.heappop(free[task.pool])
            heapq.heappush(free[task.pool], start + task.minutes)
        else:
            raise ValueError(f'{task.name}: unknown pool {task.pool}')
        result[task.name] = (start, start + task.minutes)
    finish = max((end for _, end in result.values()), default=0)
    return result, finish
