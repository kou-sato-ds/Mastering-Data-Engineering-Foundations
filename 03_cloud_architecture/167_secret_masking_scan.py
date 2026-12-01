"""
鍵の書き込み検査 — コードや設定に書かれたアクセスキー・パスワードを、push の前に見つける。

背景:
    公開リポジトリに push された鍵は、数分で自動収集されて不正利用される。
    消しても履歴に残るため、見つけたら鍵そのものを無効にするしかない。

方針:
    - AWS アクセスキー / GitHub トークン / 秘密鍵 / 名前つきの代入(password = "...") を探す
    - ${...}・<...>・changeme などの目印、8文字未満の値は見ない(止めすぎない)
    - MARKER のある行は見ない。テスト用の偽物などに理由を書いて付ける
    - 報告には鍵そのものを書かない。先頭4文字 + *** だけ(報告が漏洩の原因にならないように)
"""
from __future__ import annotations

import re
from dataclasses import dataclass

MARKER = 'secret-ok'
PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ('aws_access_key', re.compile(r'\b(AKIA[0-9A-Z]{16})\b')),
    ('github_token', re.compile(r'\b(ghp_[A-Za-z0-9]{36})\b')),
    ('private_key', re.compile(r'(-----BEGIN [A-Z ]*PRIVATE KEY-----)')),
)
ASSIGNMENT = re.compile(
    r'''(?i)(?:password|passwd|secret|token|api_key)["']?\s*[:=]\s*["']([^"']{8,})["']''')
PLACEHOLDER = re.compile(r'(?i)^(\$\{.*\}|<.*>|x+|\*+|changeme|dummy.*|example.*)$')


@dataclass(frozen=True)
class Finding:
    """見つかった鍵1件。masked は先頭4文字だけを残した値。"""
    line: int
    kind: str
    masked: str


def _mask(value: str) -> str:
    return value[:4] + '***'


def scan_text(text: str) -> list[Finding]:
    """1つのファイルの中身を調べ、行番号順に返す。"""
    findings: list[Finding] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if MARKER in line:
            continue
        for kind, pattern in PATTERNS:
            for match in pattern.finditer(line):
                findings.append(Finding(number, kind, _mask(match.group(1))))
        for match in ASSIGNMENT.finditer(line):
            value = match.group(1)
            if not PLACEHOLDER.match(value):
                findings.append(Finding(number, 'assignment', _mask(value)))
    return findings


def scan_files(files: dict[str, str]) -> dict[str, list[Finding]]:
    """{ファイル名: 中身} を調べ、見つかったファイルだけを返す。"""
    report: dict[str, list[Finding]] = {}
    for name in sorted(files):
        found = scan_text(files[name])
        if found:
            report[name] = found
    return report
