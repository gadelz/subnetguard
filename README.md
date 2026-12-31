# 🛡️ SubnetGuard

**Local testing & monitoring tool that detects incentive gaming in Bittensor-style subnets** — weight-copying, validator collusion, Sybil miner clones, and emission anomalies — validated against seeded ground-truth scenarios, with zero dependencies.

Built for the Bittensor Global Hackathon, Track 2 (Tools / Infrastructure).

## Why

Subnet incentive mechanisms only work if validators score independently and miners are distinct operators. In practice subnets fight:

- **Weight-copying** — validators copy a large validator's weights instead of scoring, free-riding rewards and centralizing the mechanism.
- **Collusion** — a validator cluster over-weights miners it controls, diverting emissions from honest miners.
- **Sybil clones** — one operator runs many miner identities returning identical responses, farming emissions per identity.
- **Score anomalies** — emission share wildly out of line with observed quality, the visible symptom of the above.

Subnet owners currently spot these by eyeballing weight matrices. SubnetGuard turns that into auditable detectors with evidence numbers, plus a simulator so a subnet team can test "would we catch this?" *before* it happens on mainnet.

## Quick start

No dependencies. Python 3.10+.

```bash
# Run all seeded scenarios (honest, weight_copy, collusion, sybil, mixed)
python3 -m subnetguard all

# One scenario, JSON output
python3 -m subnetguard collusion --json

# Different seed / subnet size
python3 -m subnetguard mixed --seed 7 --miners 64 --validators 16

# Web UI + JSON API
python3 -m subnetguard --serve        # http://localhost:8765/

# Tests: detectors catch injected gaming across 20 seeds, honest stays clean
python3 -m unittest discover -s tests -v
```

## How it works

```
simulate.py   Seeded subnet simulator: miners (latent quality, response
              vectors), validators (stake, normalized weight vectors),
              stake-weighted emissions. Scenarios inject known gaming
              with recorded ground truth.
detect.py     Four detectors, each emitting findings with evidence:
              - weight_copy: pairwise cosine of validator weight vectors
                >= 0.999 (honest independent scoring stays well below)
              - collusion: minority validator set jointly weighting the
                same miner(s) >= 3x the median validator
              - sybil: miner response correlation >= 0.999 across queries,
                clustered into operator groups
              - score_anomaly: emission share >= 2x quality-implied
                share with z >= 2.5
report.py     Text/JSON report + ground-truth evaluation
              (caught / missed / false positives per attack type)
web.py        Stdlib-only dashboard + /api/report JSON endpoint
cli.py        Command-line entry point
```

### Validation, not vibes

Every scenario carries ground truth, and the test suite runs each attack
across 20 seeds asserting detection, plus 20 honest seeds asserting **zero**
false positives for copy/collusion/sybil. The collusion test also proves the
attack actually pays (>1.5x fair share) — detection of a worthless attack
would be theatre.

Example (seed 42, collusion): two mediocre miners (quality ≈0.48) take the
top emission slots at 12.7% / 12.1%, ahead of the best honest miner (0.91).
SubnetGuard flags validators [0,1,2] jointly over-weighting miners [15,20]
and both miners as score anomalies (3.4x / 3.3x quality-implied share).

## Judging-criteria mapping (Track 2 — Tools/Infrastructure)

| Criterion | SubnetGuard |
|---|---|
| Usefulness to subnet teams | Pre-mainnet gaming drills + ongoing weight/response monitoring; findings carry evidence numbers a subnet owner can act on |
| Technical depth | Incentive-loop simulator (stake-weighted emissions), four distinct statistical detectors, ground-truth evaluation harness |
| Completeness / it runs | CLI, web UI, JSON API, 9 tests across 20 seeds — all stdlib, runs anywhere in seconds |
| Originality | Attack-injection testing for incentive mechanisms: prove your subnet catches gaming before real emissions are at stake |
| Ecosystem fit | Track 2 tooling; detector inputs (weight matrix, response samples) map directly onto on-chain metagraph data |

## Roadmap to production

1. Ingest real metagraph data (weights, stakes) via `btcli`/subtensor RPC instead of the simulator — detector code unchanged.
2. Temporal detection: copy-lag analysis across blocks, collusion persistence scoring.
3. Alerting webhook + per-subnet health score history.
4. Response fingerprinting with embedding distance for real model outputs.

## Demo script (2 minutes)

1. `python3 -m subnetguard honest` — clean subnet, no findings. (15s)
2. `python3 -m subnetguard collusion` — mediocre miners top emissions;
   cluster + anomalies flagged with evidence. (30s)
3. `python3 -m subnetguard mixed` — all three attacks at once, all caught,
   ground-truth check `missed=0 false_positives=0`. (30s)
4. `python3 -m subnetguard --serve` — dashboard, click through scenarios. (30s)
5. `python3 -m unittest discover -s tests` — 20-seed proof. (15s)

## Pitch summary

SubnetGuard is a gaming detector and attack simulator for Bittensor subnets.
It models the miner/validator incentive loop, injects weight-copying,
collusion, and Sybil attacks with known ground truth, and proves its
detectors catch them with zero false positives on honest subnets — so subnet
teams can drill their incentive mechanism locally before real emissions are
on the line, then point the same detectors at live metagraph data.

## License

MIT
