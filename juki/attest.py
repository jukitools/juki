"""Deterministic attestations: turn a verdict into something re-checkable.

A juki verdict is only as trustworthy as the person who ran it. An *attestation*
removes that trust: it is a canonical document that anyone can recompute from
the same pack and compare byte-for-byte. Two people who scan the same pack with
the same juki version produce the *same* attestation id — so a verdict published
by one party can be independently verified by another.

Three digests, each a plain SHA-256 so there are no non-stdlib dependencies:

- ``pack_digest``   — hashes the content of every scanned skill file (sorted by
  relative path). Identifies *exactly which bytes* were examined. Change one
  character in any skill and this changes.
- ``verdict_digest`` — hashes the canonical findings (declared / observed /
  undeclared / over-declared / secret-egress vectors per skill). Identifies
  *what juki concluded*. Independent of file ordering or host paths.
- ``attestation_id`` — hashes ``juki:<version>|<pack_digest>|<verdict_digest>``.
  The single identifier a registry records on-chain. It binds a specific tool
  version to a specific set of bytes and a specific conclusion.

The canonical form is deterministic JSON (sorted keys, no host-specific
absolute paths, no timestamps), so the digests depend only on the pack and the
verdict — never on who ran it, when, or from where.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from . import __version__
from .pack import Pack
from .verify import PackResult, SkillResult


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _rel(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return path.name


def pack_digest(pack: Pack) -> str:
    """SHA-256 over every scanned file's relative path and content.

    Files are processed in sorted path order so the digest is independent of
    directory-walk ordering. Each file contributes its relative path, its byte
    length, and its raw bytes, length-framed so no concatenation ambiguity can
    let two different file sets hash alike.
    """
    h = hashlib.sha256()
    entries: list[tuple[str, Path]] = []
    for skill in pack.skills:
        for f in skill.files:
            entries.append((_rel(f, pack.root), f))
    for rel, path in sorted(entries, key=lambda e: e[0]):
        try:
            content = path.read_bytes()
        except OSError:
            content = b""
        rel_bytes = rel.encode("utf-8")
        h.update(len(rel_bytes).to_bytes(4, "big"))
        h.update(rel_bytes)
        h.update(len(content).to_bytes(8, "big"))
        h.update(content)
    return h.hexdigest()


def _canonical_skill(s: SkillResult) -> dict:
    """The verdict for one skill, reduced to its decision-bearing fields.

    Evidence line numbers and host paths are deliberately excluded: they depend
    on formatting and location, not on the conclusion. What matters for the
    verdict is the capability sets and which secret-egress vectors fired.
    """
    return {
        "slug": s.slug,
        "declared": sorted(s.declared),
        "observed": sorted(s.observed),
        "undeclared": sorted(s.undeclared),
        "over_declared": sorted(s.over_declared),
        "egress_vectors": sorted(s.egress_vectors),
    }


def canonical_verdict(result: PackResult) -> dict:
    """Deterministic dict of the whole verdict, sorted by skill slug."""
    return {
        "mismatch_count": result.mismatch_count,
        "skills": [
            _canonical_skill(s)
            for s in sorted(result.skills, key=lambda r: r.slug)
        ],
    }


def _canonical_json(obj: object) -> bytes:
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def verdict_digest(result: PackResult) -> str:
    """SHA-256 over the canonical verdict JSON."""
    return _sha256_hex(_canonical_json(canonical_verdict(result)))


def attestation_id(pack_dig: str, verdict_dig: str, version: str = __version__) -> str:
    """The identifier a registry records: binds tool version to bytes + verdict."""
    payload = f"juki:{version}|{pack_dig}|{verdict_dig}".encode("utf-8")
    return _sha256_hex(payload)


@dataclass(frozen=True)
class Attestation:
    """A re-checkable statement that juki <version> scanned these bytes and
    reached this verdict. Anyone can recompute it from the same pack."""

    version: str
    pack: str
    pack_digest: str
    verdict_digest: str
    attestation_id: str
    mismatch_count: int
    verdict: dict

    def call_args(self) -> dict:
        """The exact arguments for JukiAttestationRegistry.attest(...).

        Digests become ``0x``-prefixed bytes32; the rest pass through. These are
        ready to paste into any wallet or script — no ABI encoding or keccak
        selector is computed here, so there is no non-stdlib dependency and
        nothing to get subtly wrong."""
        return {
            "function": "attest(bytes32,bytes32,bytes32,uint32,string)",
            "attestationId": "0x" + self.attestation_id,
            "packDigest": "0x" + self.pack_digest,
            "verdictDigest": "0x" + self.verdict_digest,
            "mismatchCount": self.mismatch_count,
            "toolVersion": self.version,
        }

    def verify_call(self) -> dict:
        """The read-only call that checks whether this exact attestation is
        already recorded on-chain: ``isAttested(attestationId) -> bool``.

        Completes the loop the token gates — ``call_args`` writes a verdict,
        this reads it back so a third party can confirm it is published without
        trusting whoever handed them the document."""
        return {
            "function": "isAttested(bytes32)",
            "attestationId": "0x" + self.attestation_id,
            "returns": "bool (true once this verdict is on-chain)",
        }

    @staticmethod
    def holding_check_call(account: str) -> dict:
        """The read-only call that checks whether ``account`` holds enough
        $JUKI to write an attestation: ``canAttest(address) -> bool``.

        A holder can call this before attempting to attest, so the hold-to-use
        gate is a thing you can check up front rather than discover on a revert.
        ``account`` is passed through unmodified; no address validation is done
        here (that is the chain's job)."""
        return {
            "function": "canAttest(address)",
            "account": account,
            "returns": "bool (true if the holder can write an attestation)",
        }

    def to_dict(self) -> dict:
        return {
            "schema": "juki.attestation/1",
            "tool": {"name": "juki", "version": self.version},
            "pack": self.pack,
            "pack_digest": self.pack_digest,
            "verdict_digest": self.verdict_digest,
            "attestation_id": self.attestation_id,
            "mismatch_count": self.mismatch_count,
            "verdict": self.verdict,
            "onchain_call": self.call_args(),
            "onchain_verify": self.verify_call(),
        }

    def canonical_json(self) -> str:
        """The exact string two parties compare. Sorted keys, no whitespace."""
        return _canonical_json(self.to_dict()).decode("utf-8")


def attest(pack: Pack, result: PackResult) -> Attestation:
    """Build the attestation for a pack and its verdict."""
    pd = pack_digest(pack)
    vd = verdict_digest(result)
    return Attestation(
        version=__version__,
        pack=result.name,
        pack_digest=pd,
        verdict_digest=vd,
        attestation_id=attestation_id(pd, vd),
        mismatch_count=result.mismatch_count,
        verdict=canonical_verdict(result),
    )
