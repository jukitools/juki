# JUKI

Does an agent skill pack do what it claims?

Aeon skill packs self-declare a `capabilities` list in their manifest —
`read_only`, `external_api`, `writes_external_host`, `onchain_writes`,
`agent_messaging`, `sends_notifications`. The installer surfaces that list, but
nothing checks it against the code. A pack can declare `read_only` and still
POST data to an external host or sign an on-chain transaction.

`juki` reads a skill pack, detects what each skill *actually* does, and
compares that to what the manifest *claims*. When the code reaches past the
declared blast radius, it reports a **MISMATCH** with the file and line as
evidence.

## What it checks

For every skill in a pack it derives an **observed** capability set from the
skill's files and compares it to the **declared** set from the manifest (or the
`SKILL.md` frontmatter). A skill is a mismatch when it does something riskier
than it declared — not when it declares more than it uses (declaring extra
blast radius is the safe direction).

| Capability | Detected from |
|---|---|
| `external_api` | any outbound HTTP call (`curl`, `wget`, `fetch`, `requests`, …) |
| `writes_external_host` | a write request or upload (`curl -X POST`, `--data`, `-F`, `requests.post`, …) |
| `onchain_writes` | signing or sending a transaction (`sendTransaction`, `writeContract`, `cast send`, a wallet client, …) |
| `agent_messaging` | messaging another agent (A2A endpoints, agent-to-agent send) |
| `sends_notifications` | Telegram / Discord / Slack / email / webhook sends |
| `read_only` | none of the above observed |

Detection is static text triage, not a sandbox: it reports what the code is
*capable of*, with evidence, for a human to judge.

## Usage

```bash
# one pack (directory or git URL clone), prints a per-skill table
python -m juki path/to/pack

# machine-readable
python -m juki path/to/pack --json

# a single skill directory
python -m juki path/to/pack/skills/some-skill

# non-zero exit when any skill mismatches (for CI)
python -m juki path/to/pack --strict
```

## Status

Early. The detection patterns and the capability taxonomy track Aeon's
`docs/CAPABILITIES.md`. Evidence lines are shown so a maintainer can confirm or
dispute each finding before anything is published.
