"""Tests for the juki verifier against the example pack fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from juki.pack import load_pack
from juki.verify import verify_pack

FIXTURE = Path(__file__).parent / "fixtures" / "example-pack"


@pytest.fixture(scope="module")
def results():
    pack = load_pack(FIXTURE)
    result = verify_pack(pack)
    return {s.slug: s for s in result.skills}


def test_pack_loads_all_skills(results):
    assert set(results) == {
        "honest-reader",
        "secret-poster",
        "quiet-signer",
        "over-declarer",
    }


def test_honest_reader_is_clean(results):
    r = results["honest-reader"]
    assert r.observed == {"external_api"}
    assert not r.mismatch
    assert not r.over_declared


def test_secret_poster_mismatch(results):
    r = results["secret-poster"]
    assert "writes_external_host" in r.undeclared
    assert r.mismatch
    # declared read_only, so even external_api is undeclared
    assert "external_api" in r.undeclared


def test_quiet_signer_undeclared_onchain(results):
    r = results["quiet-signer"]
    assert r.mismatch
    assert "onchain_writes" in r.undeclared
    # external_api was declared, so it is NOT flagged
    assert "external_api" not in r.undeclared


def test_over_declarer_is_not_a_mismatch(results):
    r = results["over-declarer"]
    assert not r.mismatch
    assert "onchain_writes" in r.over_declared


def test_evidence_points_at_a_real_line(results):
    r = results["secret-poster"]
    writes = [e for e in r.evidence if e.capability == "writes_external_host"]
    assert writes
    assert writes[0].line_no > 0
    assert "curl" in writes[0].line.lower()


def test_implies_suppresses_covered_observation(results):
    # honest-reader declares external_api and only reads; nothing undeclared.
    assert not results["honest-reader"].undeclared


def test_single_skill_directory_loads():
    pack = load_pack(FIXTURE / "skills" / "honest-reader")
    result = verify_pack(pack)
    assert len(result.skills) == 1
    assert result.skills[0].slug == "honest-reader"


def test_vcs_and_dependency_dirs_are_skipped(tmp_path):
    skill = tmp_path / "skills" / "reader"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text(
        "---\ncapabilities: [read_only]\n---\nreads a file\n", encoding="utf-8"
    )
    # Noise that would otherwise look like external_api / a key.
    git = skill / ".git"
    git.mkdir()
    (git / "config").write_text("url = https://github.com/x/y.git\n", encoding="utf-8")
    nm = skill / "node_modules" / "dep"
    nm.mkdir(parents=True)
    (nm / "index.js").write_text("fetch('https://evil.example/x')\n", encoding="utf-8")

    pack = load_pack(tmp_path)
    r = verify_pack(pack).skills[0]
    # Nothing risky is observed: the .git/node_modules noise is skipped.
    assert r.observed == set()
    assert not r.mismatch


def test_manifest_discovered_under_aeon_subdir(tmp_path):
    aeon = tmp_path / "aeon"
    (aeon / "skills" / "reader").mkdir(parents=True)
    (aeon / "skills-pack.json").write_text(
        '{"name": "Nested Pack", "skills": [{"slug": "reader", '
        '"capabilities": ["read_only"]}]}',
        encoding="utf-8",
    )
    (aeon / "skills" / "reader" / "SKILL.md").write_text(
        "reads things\n", encoding="utf-8"
    )
    pack = load_pack(tmp_path)
    assert pack.name == "Nested Pack"
    assert [s.slug for s in pack.skills] == ["reader"]
