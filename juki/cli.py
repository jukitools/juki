"""Command-line interface for juki."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .capabilities import CAPABILITIES
from .pack import PackError, load_pack
from .verify import PackResult, SkillResult, verify_pack


def _supports_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


class _C:
    def __init__(self, on: bool) -> None:
        self.red = "\033[31m" if on else ""
        self.green = "\033[32m" if on else ""
        self.yellow = "\033[33m" if on else ""
        self.dim = "\033[2m" if on else ""
        self.bold = "\033[1m" if on else ""
        self.reset = "\033[0m" if on else ""


def _rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _result_to_dict(s: SkillResult, root: Path) -> dict:
    return {
        "slug": s.slug,
        "declared": sorted(s.declared),
        "observed": sorted(s.observed),
        "undeclared": sorted(s.undeclared),
        "over_declared": sorted(s.over_declared),
        "mismatch": s.mismatch,
        "evidence": [
            {
                "capability": e.capability,
                "label": e.label,
                "file": _rel(e.file, root),
                "line": e.line_no,
                "text": e.line,
            }
            for e in s.evidence
        ],
    }


def _print_text(result: PackResult, root: Path, show_evidence: bool) -> None:
    c = _C(_supports_color())
    print(f"{c.bold}{result.name}{c.reset}  ({len(result.skills)} skills)")
    print()

    for s in sorted(result.skills, key=lambda r: (not r.mismatch, r.slug)):
        if s.mismatch:
            badge = f"{c.red}MISMATCH{c.reset}"
        elif s.over_declared:
            badge = f"{c.yellow}over-declared{c.reset}"
        else:
            badge = f"{c.green}ok{c.reset}"
        print(f"  {badge}  {c.bold}{s.slug}{c.reset}")

        declared = ", ".join(sorted(s.declared)) or "(none / read_only)"
        observed = ", ".join(sorted(s.observed)) or "(none)"
        print(f"      {c.dim}declared:{c.reset} {declared}")
        print(f"      {c.dim}observed:{c.reset} {observed}")

        if s.undeclared:
            print(f"      {c.red}undeclared:{c.reset} {', '.join(sorted(s.undeclared))}")
            seen: set[tuple[str, str]] = set()
            for e in s.evidence:
                if e.capability not in s.undeclared:
                    continue
                key = (e.capability, _rel(e.file, root))
                if not show_evidence and key in seen:
                    continue
                seen.add(key)
                loc = f"{_rel(e.file, root)}:{e.line_no}"
                print(f"        {c.dim}{e.capability}{c.reset} {loc}  {e.label}")
                if show_evidence:
                    print(f"          {c.dim}{e.line}{c.reset}")
        if s.over_declared:
            print(f"      {c.yellow}over-declared:{c.reset} {', '.join(sorted(s.over_declared))} "
                  f"{c.dim}(declared but not observed){c.reset}")
        print()

    mism = result.mismatch_count
    summary_color = c.red if mism else c.green
    print(f"{summary_color}{c.bold}{mism} mismatch(es){c.reset} "
          f"across {len(result.skills)} skill(s).")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="juki",
        description="Verify a skill pack's declared capabilities against what "
                    "its code actually does.",
    )
    parser.add_argument("target", help="pack directory, or a single skill directory")
    parser.add_argument("--path", dest="subpath", default=None,
                        help="subdirectory holding skills-pack.json (nested packs)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--evidence", action="store_true",
                        help="show the matched source line for every finding")
    parser.add_argument("--strict", action="store_true",
                        help="exit non-zero when any skill mismatches")
    args = parser.parse_args(argv)

    try:
        pack = load_pack(args.target, args.subpath)
    except PackError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    result = verify_pack(pack)

    if args.json:
        payload = {
            "pack": result.name,
            "taxonomy": list(CAPABILITIES),
            "mismatch_count": result.mismatch_count,
            "skills": [_result_to_dict(s, pack.root) for s in result.skills],
        }
        print(json.dumps(payload, indent=2))
    else:
        _print_text(result, pack.root, args.evidence)

    if args.strict and not result.ok:
        return 1
    return 0
