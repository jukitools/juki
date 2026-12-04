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
