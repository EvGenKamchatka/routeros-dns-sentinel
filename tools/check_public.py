#!/usr/bin/env python3
import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Finding:
    path: Path
    line: int
    rule: str


PRIVATE_ADDRESS = re.compile(
    r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
    r"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|"
    r"192\.168\.\d{1,3}\.\d{1,3})\b"
)
IDENTITY = re.compile(
    r"^\s*/system\s+identity\s+set\s+name\s*=?\s*[\"']?([^\s\"']+)",
    re.IGNORECASE,
)
SECRET = re.compile(
    r"\b(?:preshared-key|private-key|password|token|secret)\s*=",  # public-ok: detection pattern
)
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
VPN_ENDPOINT = re.compile(r"\b(?:endpoint|connect-to)\s*=\s*([^\s/]+)", re.IGNORECASE)  # public-ok: detection pattern
DNS_LOG = re.compile(
    r"^\s*(?:\w{3}\s+\d+\s+\d\d:\d\d:\d\d\s+)?"
    r"(?:dns|script|system),(?:debug|info|warning|error|critical)\b.*"
    r"(?:resolved|resolving|query|dns-query|NXDOMAIN|NOERROR)",
    re.IGNORECASE,
)
DOCUMENTATION_ADDRESS = re.compile(
    r"^(?:192\.0\.2\.\d{1,3}|198\.51\.100\.\d{1,3}|203\.0\.113\.\d{1,3})(?::\d+)?$"
)
IGNORED_PARTS = {".git", ".superpowers", "__pycache__", "snapshots", "logs"}
IGNORED_SUFFIXES = {".backup", ".key", ".p12", ".pyc"}
ALLOW = re.compile(r"\bpublic-ok\b")


def ignored(path: Path) -> bool:
    parts = set(path.parts)
    if parts & IGNORED_PARTS or path.name == ".env":
        return True
    if path.suffix in IGNORED_SUFFIXES:
        return True
    if path.match("routeros/config.local.rsc") or path.match("profiles/local*.rsc"):
        return True
    return any(path.match(f"*/{pattern}") for pattern in ("routeros/config.local.rsc", "profiles/local*.rsc"))


def files(paths: Iterable[Path]):
    for path in paths:
        path = Path(path)
        if ignored(path):
            continue
        if path.is_dir():
            for child in sorted(path.rglob("*")):
                if child.is_file() and not ignored(child):
                    yield child
        elif path.is_file():
            yield path


def scan(paths: Iterable[Path]) -> list[Finding]:
    findings = []
    for path in files(paths):
        try:
            if path.stat().st_size > 2_000_000:
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            continue
        for number, text in enumerate(lines, 1):
            if ALLOW.search(text):
                continue
            if PRIVATE_ADDRESS.search(text):
                findings.append(Finding(path, number, "private-address"))
            identity = IDENTITY.search(text)
            if identity and identity.group(1) not in {"router-a", "router-b"}:
                findings.append(Finding(path, number, "router-identity"))
            if SECRET.search(text) or PRIVATE_KEY.search(text):
                findings.append(Finding(path, number, "secret"))
            endpoint = VPN_ENDPOINT.search(text)  # public-ok: scanner invocation
            if endpoint and not DOCUMENTATION_ADDRESS.match(endpoint.group(1).strip('"')):
                findings.append(Finding(path, number, "vpn-endpoint"))
            if DNS_LOG.search(text):
                findings.append(Finding(path, number, "dns-log"))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Check public files for sensitive network data")
    parser.add_argument("root", nargs="?", default=".", type=Path)
    args = parser.parse_args()
    findings = scan([args.root])
    for finding in findings:
        print(f"{finding.path}:{finding.line}: {finding.rule}")
    return int(bool(findings))


if __name__ == "__main__":
    sys.exit(main())
