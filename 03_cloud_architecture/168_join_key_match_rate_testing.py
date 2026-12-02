"""#168 結合キーの一致率と惜しい不一致の診断の検証。"""
import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent


def _mod():
    spec = importlib.util.spec_from_file_location('matchrate_mod', HERE / '168_join_key_match_rate.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['matchrate_mod'] = module
    spec.loader.exec_module(module)
    return module


def test_all_keys_match():
    mod = _mod()
    report = mod.match_report(['A01', 'A02'], ['A01', 'A02', 'A03'])
    assert report.match_rate == 1.0 and report.ok


def test_truly_missing_keys_are_not_near_misses():
    mod = _mod()
    report = mod.match_report(['A01', 'Z99'], ['A01'])
    assert report.match_rate == 0.5
    assert report.unmatched_samples == ['Z99']
    assert not report.near_misses


def test_number_against_text_is_a_type_near_miss():
    """数値の 1 と文字列の '1' は、SQL でも Python でも一致しない。"""
    mod = _mod()
    report = mod.match_report([1], ['1'])
    assert report.matched == 0
    assert report.near_misses == {'type': 1}
    assert report.near_miss_samples == [(1, '1')]


def test_leading_zeros_are_detected():
    mod = _mod()
    assert mod.match_report(['001'], ['1']).near_misses == {'leading_zeros': 1}


def test_trailing_space_is_detected():
    mod = _mod()
    assert mod.match_report(['A01 '], ['A01']).near_misses == {'whitespace': 1}


def test_case_difference_is_detected():
    mod = _mod()
    assert mod.match_report(['a01'], ['A01']).near_misses == {'case': 1}


def test_low_match_rate_is_not_ok():
    mod = _mod()
    report = mod.match_report(['A01', 'A02', 'x', 'y'], ['A01', 'A02'], min_rate=0.9)
    assert report.match_rate == 0.5 and not report.ok


def test_null_keys_are_counted_separately():
    """NULL は一致しようがない。割合に混ぜると原因が見えなくなる。"""
    mod = _mod()
    report = mod.match_report(['A01', None, None], ['A01'])
    assert report.null_keys == 2 and report.match_rate == 1.0


def test_samples_are_capped_and_bad_threshold_stops():
    mod = _mod()
    report = mod.match_report([f'Z{i}' for i in range(10)], ['A'], sample_size=3)
    assert report.unmatched == 10 and len(report.unmatched_samples) == 3
    with pytest.raises(ValueError, match='min_rate'):
        mod.match_report([], [], min_rate=1.5)


def test_this_file_passes_the_type_hint_ratchet():
    spec = importlib.util.spec_from_file_location('audit_for_168', HERE / '117_type_hint_audit.py')
    audit = importlib.util.module_from_spec(spec)
    sys.modules['audit_for_168'] = audit
    spec.loader.exec_module(audit)
    assert audit.audit_file(HERE / '168_join_key_match_rate.py')['missing'] == []
