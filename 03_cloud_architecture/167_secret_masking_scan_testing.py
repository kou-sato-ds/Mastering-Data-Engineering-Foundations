"""#167 鍵の書き込み検査の検証。偽の鍵は実行時に文字列をつないで作る(本物そっくりの形をファイルに残さない)。"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).parent

FAKE_AWS = 'AKIA' + 'IOSFODNN7EXAMPLE'
FAKE_GITHUB = 'ghp' + '_' + 'a1B2' * 9
FAKE_KEY_HEADER = '-----BEGIN ' + 'RSA PRIVATE KEY-----'


def _mod():
    spec = importlib.util.spec_from_file_location('secretscan_mod', HERE / '167_secret_masking_scan.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules['secretscan_mod'] = module
    spec.loader.exec_module(module)
    return module


def _kinds(findings):
    return [(f.line, f.kind) for f in findings]


def test_clean_code_has_no_findings():
    mod = _mod()
    assert mod.scan_text("bucket = 'news-raw'\nretries = 3\n") == []


def test_aws_access_key_is_found_and_masked():
    mod = _mod()
    findings = mod.scan_text(f"x = 1\naws_key_id = '{FAKE_AWS}'\n")
    assert _kinds(findings) == [(2, 'aws_access_key')]
    assert findings[0].masked == 'AKIA***'


def test_github_token_is_found():
    mod = _mod()
    assert _kinds(mod.scan_text(f'GH = "{FAKE_GITHUB}"')) == [(1, 'github_token')]


def test_private_key_header_is_found():
    mod = _mod()
    assert _kinds(mod.scan_text(f'{FAKE_KEY_HEADER}\nMIIE...\n')) == [(1, 'private_key')]


def test_named_assignments_are_found_in_code_and_json():
    mod = _mod()
    text = 'DB_PASSWORD = "Tokyo-2026-pass"\n{"api_key": "live-12345678"}\n'
    assert _kinds(mod.scan_text(text)) == [(1, 'assignment'), (2, 'assignment')]


def test_placeholders_are_not_reported():
    """目印は本物の鍵ではない。止めすぎない。"""
    mod = _mod()
    text = 'password = "${DB_PASSWORD}"\ntoken = "<your-token>"\nsecret = "changeme"\n'
    assert mod.scan_text(text) == []


def test_short_values_are_not_reported():
    mod = _mod()
    assert mod.scan_text('password = "abc123"') == []


def test_marked_line_is_skipped():
    mod = _mod()
    assert mod.scan_text(f"FIXTURE = '{FAKE_AWS}'  # secret-ok: テスト用の偽物") == []


def test_report_never_contains_the_full_secret():
    """検査の報告が漏洩の原因になってはいけない。"""
    mod = _mod()
    report = mod.scan_files({'a.py': f"k = '{FAKE_AWS}'", 'clean.py': 'x = 1'})
    assert list(report) == ['a.py']
    assert FAKE_AWS not in repr(report)


def test_this_file_passes_the_type_hint_ratchet():
    spec = importlib.util.spec_from_file_location('audit_for_167', HERE / '117_type_hint_audit.py')
    audit = importlib.util.module_from_spec(spec)
    sys.modules['audit_for_167'] = audit
    spec.loader.exec_module(audit)
    assert audit.audit_file(HERE / '167_secret_masking_scan.py')['missing'] == []
