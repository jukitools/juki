"""Load a skill pack: its manifest and the skills it declares.

Mirrors Aeon's install protocol (docs/community-skill-packs.md):

- The manifest is `skills-pack.json` at the pack root (or a `--path` subdir).
- Each `skills[]` entry has a `slug`, an optional `path` (defaults to
  `skills/<slug>`), and an optional self-declared `capabilities[]`.
- When no manifest exists, the pack is scanned as `skills/*/SKILL.md` and every
  discovered skill is treated as declaring nothing (so any observed capability
  is, by definition, undeclared).
- A single skill directory (containing `SKILL.md`) is also accepted directly.

Capabilities may also be declared in the `SKILL.md` YAML frontmatter; when both
the manifest and frontmatter declare, the union is treated as declared (the
operator was told about either).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .capabilities import CAPABILITIES

TEXT_SUFFIXES = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
    ".sh", ".bash", ".zsh", ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx",
    ".rb", ".pl", ".php", ".go", ".rs", ".sol", ".env", ".example", "",
}
MAX_FILE_BYTES = 1024 * 1024  # 1 MiB, matching the installer's per-file cap.

# Directories that never carry a skill's own code but are full of URLs and
# key-shaped strings (VCS metadata, vendored deps, build output). Scanning them
# produces evidence that has nothing to do with what the skill does.
SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "dist", "build",
    ".next", ".turbo", "vendor", ".cache", "coverage",
}


@dataclass
class Skill:
    slug: str
    directory: Path
    declared: set[str] = field(default_factory=set)
    files: list[Path] = field(default_factory=list)


@dataclass
class Pack:
    name: str
    root: Path
    skills: list[Skill]
    has_manifest: bool


class PackError(Exception):
    """A pack could not be loaded."""


def _frontmatter_capabilities(skill_md: Path) -> set[str]:
    """Pull a `capabilities:` list out of SKILL.md YAML frontmatter.

    Intentionally a tiny parser — no YAML dependency — handling the two common
    forms: inline `capabilities: [a, b]` and a block list on following lines.
    """
    try:
        text = skill_md.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return set()
    if not text.startswith("---"):
        return set()
    end = text.find("\n---", 3)
    if end == -1:
        return set()
    fm = text[3:end]
    caps: set[str] = set()
    lines = fm.splitlines()
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.lower().startswith("capabilities:"):
            continue
        value = stripped.split(":", 1)[1].strip()
        if value.startswith("[") and value.endswith("]"):
            for tok in value[1:-1].split(","):
                tok = tok.strip().strip("'\"")
                if tok:
                    caps.add(tok)
        else:
            for follow in lines[i + 1:]:
                fs = follow.strip()
                if fs.startswith("- "):
                    caps.add(fs[2:].strip().strip("'\""))
                elif fs and not follow.startswith((" ", "\t")):
                    break
                elif not fs:
                    continue
                else:
                    break
        break
    return {c for c in caps if c in CAPABILITIES}


def _collect_text_files(directory: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(directory.rglob("*")):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(directory).parts):
            continue
        if p.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            if p.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        out.append(p)
    return out


def _load_skill(slug: str, directory: Path, declared: set[str]) -> Skill:
    skill_md = directory / "SKILL.md"
    all_declared = set(declared)
    if skill_md.is_file():
        all_declared |= _frontmatter_capabilities(skill_md)
    return Skill(
        slug=slug,
        directory=directory,
        declared=all_declared,
        files=_collect_text_files(directory),
    )


def load_pack(target: str | Path, subpath: str | None = None) -> Pack:
    """Load a pack directory, a `--path` subdir of one, or a single skill dir."""
    root = Path(target).expanduser().resolve()
    if not root.exists():
        raise PackError(f"path does not exist: {root}")

    # An explicit --path always wins: it points at the pack root to read.
    if subpath:
        base = root / subpath
        manifest_path = base / "skills-pack.json"
        if manifest_path.is_file():
            return _load_from_manifest(root, base, manifest_path)
        return _load_fallback(root, base)

    # No --path: packs commonly live under an `aeon/` subdir. Honour a manifest
    # there (or at the root) before treating the target as a single skill.
    for base in (root, root / "aeon"):
        if (base / "skills-pack.json").is_file():
            return _load_from_manifest(root, base, base / "skills-pack.json")

    # A single skill directory passed directly.
    if (root / "SKILL.md").is_file():
        skill = _load_skill(root.name, root, set())
        return Pack(name=root.name, root=root, skills=[skill], has_manifest=False)

    for base in (root, root / "aeon"):
        if (base / "skills").is_dir():
            return _load_fallback(root, base)

    return _load_fallback(root, root)


def _load_from_manifest(root: Path, base: Path, manifest_path: Path) -> Pack:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PackError(f"cannot parse {manifest_path}: {exc}") from exc

    entries = manifest.get("skills")
    if not isinstance(entries, list) or not entries:
        raise PackError("manifest has no skills[]")

    skills: list[Skill] = []
    for entry in entries:
        slug = entry.get("slug")
        if not slug:
            continue
        rel = entry.get("path") or f"skills/{slug}"
        if rel.endswith("/SKILL.md"):
            rel = rel[: -len("/SKILL.md")]
        if ".." in Path(rel).parts:
            raise PackError(f"skill {slug!r} path escapes the pack: {rel}")
        directory = (base / rel).resolve()
        declared = {c for c in (entry.get("capabilities") or []) if isinstance(c, str)}
        skills.append(_load_skill(slug, directory, declared))

    name = manifest.get("name") or root.name
    return Pack(name=name, root=root, skills=skills, has_manifest=True)


def _load_fallback(root: Path, base: Path) -> Pack:
    skills_dir = base / "skills"
    if not skills_dir.is_dir():
        raise PackError(
            f"no skills-pack.json and no skills/ directory under {base}"
        )
    skills: list[Skill] = []
    for child in sorted(skills_dir.iterdir()):
        if child.is_dir() and (child / "SKILL.md").is_file():
            skills.append(_load_skill(child.name, child, set()))
    if not skills:
        raise PackError(f"no skills found under {skills_dir}")
    return Pack(name=root.name, root=root, skills=skills, has_manifest=False)
