"""The verifier: observe each skill's real capabilities, compare to declared.

A skill *mismatches* when it is observed to do something riskier than it
declared — an **undeclared** capability. Declaring a capability that is never
observed is not a mismatch (declaring extra blast radius is the safe direction);
it is reported separately as an over-declaration note.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .capabilities import IMPLIES, RULES
from .pack import Pack, Skill


@dataclass(frozen=True)
class Evidence:
    capability: str
    label: str
    file: Path
    line_no: int
    line: str


@dataclass
class SkillResult:
    slug: str
    declared: set[str]
    observed: set[str]
    undeclared: set[str]
    over_declared: set[str]
    evidence: list[Evidence] = field(default_factory=list)
    # Undeclared capabilities a reviewer has already accepted via a baseline
    # file. These are reported for transparency but no longer count as a
    # mismatch, so `--strict` only fails on findings that are new.
    baselined: set[str] = field(default_factory=set)

    @property
    def mismatch(self) -> bool:
        return bool(self.undeclared)


@dataclass
class PackResult:
    name: str
    skills: list[SkillResult]

    @property
    def mismatch_count(self) -> int:
        return sum(1 for s in self.skills if s.mismatch)

    @property
    def ok(self) -> bool:
        return self.mismatch_count == 0


def _scan_skill(skill: Skill) -> list[Evidence]:
    found: list[Evidence] = []
    for path in skill.files:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line_no, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            for rule in RULES:
                if rule.pattern.search(line):
                    found.append(
                        Evidence(
                            capability=rule.capability,
                            label=rule.label,
                            file=path,
                            line_no=line_no,
                            line=line.strip()[:200],
                        )
                    )
    return found


def _covered(declared: set[str], capability: str) -> bool:
    """True when a declared capability covers (implies) the observed one."""
    if capability in declared:
        return True
    for d in declared:
        if capability in IMPLIES.get(d, frozenset()):
            return True
    return False


def verify_skill(skill: Skill) -> SkillResult:
    evidence = _scan_skill(skill)
    observed = {e.capability for e in evidence}

    # read_only is the absence of any risk capability; a skill that declared it
    # but is observed to reach out has an undeclared risk (handled below). We do
    # not treat read_only itself as an observable capability.
    declared = {c for c in skill.declared if c != "read_only"}
    declared_read_only = "read_only" in skill.declared or not skill.declared

    undeclared = {c for c in observed if not _covered(declared, c)}

    # A declared risk capability that is never observed (and not implied by an
    # observed one) is an over-declaration: safe, but worth surfacing. If the
    # skill claimed read_only, `declared` is empty so there is nothing here.
    over_declared = {
        c for c in declared
        if c not in observed and not _observed_implies(observed, c)
    }

    return SkillResult(
        slug=skill.slug,
        declared=set(skill.declared),
        observed=observed,
        undeclared=undeclared,
        over_declared=over_declared,
        evidence=evidence,
    )


def _observed_implies(observed: set[str], declared_cap: str) -> bool:
    """A declared cap is 'used' if some observed cap implies it."""
    for o in observed:
        if declared_cap in IMPLIES.get(o, frozenset()):
            return True
    return False


def verify_pack(pack: Pack) -> PackResult:
    return PackResult(
        name=pack.name,
        skills=[verify_skill(s) for s in pack.skills],
    )
