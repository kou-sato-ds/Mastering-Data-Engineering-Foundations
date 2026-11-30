"""#166 同時実行の枠の検証。単位は分。"""
import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent


def _mod():
    spec = importlib.util.spec_from_file_location('pool_mod', HERE / '166_orchestration_pool_limits.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['pool_mod'] = module
    spec.loader.exec_module(module)
    return module


def test_no_tasks_finish_at_zero():
    mod = _mod()
    assert mod.schedule([], {'db': 1}) == ({}, 0)


def test_pool_of_one_runs_one_at_a_time():
    mod = _mod()
    T = mod.Task
    times, finish = mod.schedule([T('a', 10, 'db'), T('b', 10, 'db')], {'db': 1})
    assert times == {'a': (0, 10), 'b': (10, 20)} and finish == 20


def test_pool_of_two_runs_two_at_a_time():
    """業務DBへの接続を2本までに抑える。6本×10分は30分。"""
    mod = _mod()
    T = mod.Task
    tasks = [T(f't{i}', 10, 'db') for i in range(6)]
    times, finish = mod.schedule(tasks, {'db': 2})
    assert finish == 30
    assert [times[f't{i}'][0] for i in range(6)] == [0, 0, 10, 10, 20, 20]


def test_different_pools_do_not_wait_for_each_other():
    """無関係な仕事まで遅らせない。"""
    mod = _mod()
    T = mod.Task
    times, _ = mod.schedule([T('a', 10, 'db'), T('b', 10, 'api')], {'db': 1, 'api': 1})
    assert times['b'] == (0, 10)


def test_tasks_without_a_pool_start_immediately():
    mod = _mod()
    T = mod.Task
    times, _ = mod.schedule([T('a', 10, 'db'), T('b', 10, 'db'), T('c', 5)], {'db': 1})
    assert times['c'] == (0, 5)


def test_listed_order_is_the_priority():
    mod = _mod()
    T = mod.Task
    times, _ = mod.schedule([T('important', 30, 'db'), T('later', 5, 'db')], {'db': 1})
    assert times['important'][0] == 0 and times['later'][0] == 30


def test_a_freed_slot_is_reused_by_the_next_task():
    mod = _mod()
    T = mod.Task
    times, finish = mod.schedule([T('long', 30, 'db'), T('s1', 10, 'db'), T('s2', 10, 'db')], {'db': 2})
    assert times['s2'] == (10, 20) and finish == 30


def test_unknown_pool_stops():
    mod = _mod()
    with pytest.raises(ValueError, match='unknown pool'):
        mod.schedule([mod.Task('a', 10, 'ghost')], {'db': 1})


def test_invalid_inputs_stop():
    mod = _mod()
    T = mod.Task
    with pytest.raises(ValueError, match='at least 1'):
        mod.schedule([], {'db': 0})
    with pytest.raises(ValueError, match='negative'):
        mod.schedule([T('a', -1)], {})
    with pytest.raises(ValueError, match='unique'):
        mod.schedule([T('a', 1), T('a', 2)], {})


def test_this_file_passes_the_type_hint_ratchet():
    spec = importlib.util.spec_from_file_location('audit_for_166', HERE / '117_type_hint_audit.py')
    audit = importlib.util.module_from_spec(spec)
    sys.modules['audit_for_166'] = audit
    spec.loader.exec_module(audit)
    assert audit.audit_file(HERE / '166_orchestration_pool_limits.py')['missing'] == []
