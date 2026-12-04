"""#170 多対多のブリッジ表と配分の重みの検証。"""
import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent


def _mod():
    spec = importlib.util.spec_from_file_location('bridge_mod', HERE / '170_star_schema_bridge_weights.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['bridge_mod'] = module
    spec.loader.exec_module(module)
    return module


BRIDGE = [('g1', '佐藤', 0.6), ('g1', '鈴木', 0.4), ('g2', '佐藤', 1.0)]
FACTS = [('g1', 1000.0), ('g2', 500.0)]


def test_naive_many_to_many_join_double_counts():
    """なぜ要るか: 担当が2人いると、素直な結合では売上が2回数えられる。"""
    joined = [amount for group, amount in FACTS for g, _, _ in BRIDGE if g == group]
    assert sum(joined) == 2500
    assert sum(amount for _, amount in FACTS) == 1500


def test_valid_bridge_has_no_problems():
    mod = _mod()
    assert mod.check_bridge(BRIDGE) == []


def test_weights_that_do_not_sum_to_one_are_reported():
    mod = _mod()
    bridge = [('g1', '佐藤', 0.6), ('g1', '鈴木', 0.6)]
    assert mod.check_bridge(bridge) == ['g1: weights sum to 1.2, not 1']


def test_negative_weight_is_reported():
    mod = _mod()
    problems = mod.check_bridge([('g1', '佐藤', 1.5), ('g1', '鈴木', -0.5)])
    assert problems == ['g1/鈴木: negative weight -0.5']


def test_duplicate_pair_is_reported():
    mod = _mod()
    problems = mod.check_bridge([('g1', '佐藤', 0.5), ('g1', '佐藤', 0.5)])
    assert problems == ['g1/佐藤: listed twice']


def test_amount_is_split_by_weight():
    mod = _mod()
    result = mod.allocate(FACTS, BRIDGE)
    assert result['佐藤'] == pytest.approx(1100)
    assert result['鈴木'] == pytest.approx(400)


def test_total_is_preserved():
    """配る前と配った後で、全社の合計は変わらない。"""
    mod = _mod()
    result = mod.allocate(FACTS, BRIDGE)
    assert sum(result.values()) == pytest.approx(sum(a for _, a in FACTS))


def test_unknown_group_stops():
    mod = _mod()
    with pytest.raises(ValueError, match='unknown group g9'):
        mod.allocate([('g9', 100.0)], BRIDGE)


def test_invalid_bridge_is_not_used_for_allocation():
    mod = _mod()
    with pytest.raises(ValueError, match='invalid bridge'):
        mod.allocate(FACTS, [('g1', '佐藤', 0.6), ('g1', '鈴木', 0.6), ('g2', '佐藤', 1.0)])


def test_this_file_passes_the_type_hint_ratchet():
    spec = importlib.util.spec_from_file_location('audit_for_170', HERE / '117_type_hint_audit.py')
    audit = importlib.util.module_from_spec(spec)
    sys.modules['audit_for_170'] = audit
    spec.loader.exec_module(audit)
    assert audit.audit_file(HERE / '170_star_schema_bridge_weights.py')['missing'] == []
