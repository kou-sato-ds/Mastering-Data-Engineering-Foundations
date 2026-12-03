"""#169 列の名前変更の見破りの検証。"""
import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent


def _mod():
    spec = importlib.util.spec_from_file_location('rename_mod', HERE / '169_schema_evolution_rename_detect.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['rename_mod'] = module
    spec.loader.exec_module(module)
    return module


OLD_COLS = {'id': 'int64', 'email': 'string'}
OLD_ROWS = [{'id': 1, 'email': 'a@x.jp'}, {'id': 2, 'email': 'b@x.jp'}, {'id': 3, 'email': None}]


def _renamed(rows, old='email', new='mail_address'):
    return [{(new if k == old else k): v for k, v in r.items()} for r in rows]


def test_unchanged_schema_reports_nothing():
    mod = _mod()
    r = mod.detect_renames(OLD_COLS, OLD_COLS, OLD_ROWS, OLD_ROWS)
    assert (r.renames, r.dropped, r.added) == ([], [], [])


def test_pure_addition_is_reported_as_added():
    mod = _mod()
    new_cols = dict(OLD_COLS, phone='string')
    new_rows = [dict(r, phone='090') for r in OLD_ROWS]
    assert mod.detect_renames(OLD_COLS, new_cols, OLD_ROWS, new_rows).added == ['phone']


def test_pure_drop_is_reported_as_dropped():
    mod = _mod()
    r = mod.detect_renames(OLD_COLS, {'id': 'int64'}, OLD_ROWS, [{'id': x['id']} for x in OLD_ROWS])
    assert r.dropped == ['email']


def test_renamed_column_is_detected():
    """消えて増えたように見えても、値が同じなら名前変更。過去の値を捨てない。"""
    mod = _mod()
    new_cols = {'id': 'int64', 'mail_address': 'string'}
    r = mod.detect_renames(OLD_COLS, new_cols, OLD_ROWS, _renamed(OLD_ROWS))
    assert r.renames == [('email', 'mail_address', 1.0)]
    assert r.dropped == [] and r.added == []


def test_same_type_but_different_values_is_not_a_rename():
    mod = _mod()
    new_cols = {'id': 'int64', 'nickname': 'string'}
    new_rows = [{'id': x['id'], 'nickname': f'user{x["id"]}'} for x in OLD_ROWS]
    r = mod.detect_renames(OLD_COLS, new_cols, OLD_ROWS, new_rows)
    assert r.renames == [] and r.dropped == ['email'] and r.added == ['nickname']


def test_different_type_is_never_a_rename():
    mod = _mod()
    old_cols, new_cols = {'code': 'string'}, {'code_num': 'int64'}
    old_rows, new_rows = [{'code': 1}], [{'code_num': 1}]
    assert mod.detect_renames(old_cols, new_cols, old_rows, new_rows).renames == []


def test_best_match_wins_when_two_candidates_exist():
    mod = _mod()
    new_cols = {'id': 'int64', 'mail_address': 'string', 'backup_mail': 'string'}
    new_rows = [dict(_renamed([r])[0], backup_mail=r['email']) for r in OLD_ROWS]
    new_rows[1]['backup_mail'] = 'other@x.jp'
    r = mod.detect_renames(OLD_COLS, new_cols, OLD_ROWS, new_rows, min_overlap=0.5)
    assert r.renames == [('email', 'mail_address', 1.0)]
    assert r.added == ['backup_mail']


def test_partial_match_below_the_threshold_is_not_a_rename():
    mod = _mod()
    new_cols = {'id': 'int64', 'mail_address': 'string'}
    new_rows = _renamed(OLD_ROWS)
    new_rows[1]['mail_address'] = 'changed@x.jp'
    assert mod.detect_renames(OLD_COLS, new_cols, OLD_ROWS, new_rows).renames == []
    assert mod.detect_renames(OLD_COLS, new_cols, OLD_ROWS, new_rows, min_overlap=0.5).renames == [
        ('email', 'mail_address', 0.5)]


def test_invalid_inputs_stop():
    mod = _mod()
    with pytest.raises(ValueError, match='aligned'):
        mod.detect_renames(OLD_COLS, OLD_COLS, OLD_ROWS, OLD_ROWS[:1])
    with pytest.raises(ValueError, match='min_overlap'):
        mod.detect_renames(OLD_COLS, OLD_COLS, [], [], min_overlap=0)


def test_this_file_passes_the_type_hint_ratchet():
    spec = importlib.util.spec_from_file_location('audit_for_169', HERE / '117_type_hint_audit.py')
    audit = importlib.util.module_from_spec(spec)
    sys.modules['audit_for_169'] = audit
    spec.loader.exec_module(audit)
    assert audit.audit_file(HERE / '169_schema_evolution_rename_detect.py')['missing'] == []
