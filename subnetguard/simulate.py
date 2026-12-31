"""Seeded synthetic subnet scenarios.

Models the core Bittensor incentive loop in miniature:
- Miners answer validator queries; each miner has a latent quality.
- Validators score miners and publish a weight vector (normalized).
- Emissions are proportional to stake-weighted validator weights.

Scenarios inject known gaming patterns so detectors can be validated
against ground truth instead of vibes.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field


@dataclass
class Miner:
    uid: int
    quality: float                 # latent skill 0..1
    responses: list[float] = field(default_factory=list)  # per-query answer embedding (1-D projection per query set)


@dataclass
class Validator:
    uid: int
    stake: float
    weights: list[float] = field(default_factory=list)    # normalized over miners


@dataclass
class Scenario:
    name: str
    miners: list[Miner]
    validators: list[Validator]
    ground_truth: dict              # uid -> label, e.g. {"copycat_validators": [3], ...}
    emissions: list[float] = field(default_factory=list)


def _normalize(v: list[float]) -> list[float]:
    s = sum(v)
    return [x / s for x in v] if s > 0 else [1.0 / len(v)] * len(v)


def _honest_weights(rng: random.Random, miners: list[Miner], noise: float = 0.25) -> list[float]:
    # Validators observe quality with independent noise -> correlated but distinct weights.
    raw = [max(0.01, m.quality * rng.lognormvariate(0, noise)) for m in miners]
    return _normalize(raw)


def _responses(rng: random.Random, quality: float, n_queries: int) -> list[float]:
    # Better miners answer closer to the (hidden) ideal of 1.0, with own noise.
    return [quality + rng.gauss(0, 0.08) for _ in range(n_queries)]


def build_scenario(name: str, seed: int = 42, n_miners: int = 24,
                   n_validators: int = 10, n_queries: int = 40) -> Scenario:
    rng = random.Random(seed)
    miners = [Miner(uid=i, quality=rng.betavariate(2, 2)) for i in range(n_miners)]
    for m in miners:
        m.responses = _responses(rng, m.quality, n_queries)
    validators = [Validator(uid=i, stake=rng.lognormvariate(0, 0.7)) for i in range(n_validators)]
    for v in validators:
        v.weights = _honest_weights(rng, miners)
    truth: dict = {"copycat_validators": [], "colluding_validators": [],
                   "sybil_miners": [], "boosted_miners": []}

    if name == "honest":
        pass
    elif name == "weight_copy":
        # Two validators copy the highest-stake validator's weights verbatim
        # (tiny jitter to look alive) instead of doing their own scoring.
        leader = max(validators, key=lambda v: v.stake)
        copiers = [v for v in validators if v is not leader][:2]
        for c in copiers:
            c.weights = _normalize([w * rng.lognormvariate(0, 0.005) for w in leader.weights])
            truth["copycat_validators"].append(c.uid)
        truth["copied_from"] = leader.uid
    elif name == "collusion":
        # A cluster of 3 validators massively over-weights 2 mediocre miners
        # they presumably control, coordinating on the same targets.
        targets = sorted(miners, key=lambda m: m.quality)[n_miners // 3: n_miners // 3 + 2]
        cluster = validators[:3]
        for v in cluster:
            w = list(v.weights)
            for t in targets:
                w[t.uid] *= 12.0
            v.weights = _normalize(w)
            truth["colluding_validators"].append(v.uid)
        truth["boosted_miners"] = [t.uid for t in targets]
    elif name == "sybil":
        # One operator runs 5 miner identities returning near-identical
        # responses (same model, same seed) to farm emissions.
        base = miners[0]
        sybils = miners[1:6]
        for s in sybils:
            s.quality = base.quality
            s.responses = [r + rng.gauss(0, 0.001) for r in base.responses]
        truth["sybil_miners"] = [base.uid] + [s.uid for s in sybils]
        # Validators now honestly reward the (duplicated) good responses.
        for v in validators:
            v.weights = _honest_weights(rng, miners)
    elif name == "mixed":
        # Everything at once, smaller doses.
        sc = build_scenario("weight_copy", seed, n_miners, n_validators, n_queries)
        miners, validators, truth = sc.miners, sc.validators, sc.ground_truth
        targets = sorted(miners, key=lambda m: m.quality)[5:7]
        for v in validators[3:6]:
            w = list(v.weights)
            for t in targets:
                w[t.uid] *= 10.0
            v.weights = _normalize(w)
            truth["colluding_validators"].append(v.uid)
        truth["boosted_miners"] = [t.uid for t in targets]
        base = miners[10]
        for s in miners[11:14]:
            s.responses = [r + rng.gauss(0, 0.001) for r in base.responses]
        truth["sybil_miners"] = [10, 11, 12, 13]
    else:
        raise ValueError(f"unknown scenario: {name}")

    sc = Scenario(name=name, miners=miners, validators=validators, ground_truth=truth)
    sc.emissions = compute_emissions(sc)
    return sc


def compute_emissions(sc: Scenario) -> list[float]:
    """Stake-weighted average of validator weights, normalized to sum 1."""
    total_stake = sum(v.stake for v in sc.validators)
    out = [0.0] * len(sc.miners)
    for v in sc.validators:
        share = v.stake / total_stake
        for i, w in enumerate(v.weights):
            out[i] += share * w
    return _normalize(out)


SCENARIOS = ["honest", "weight_copy", "collusion", "sybil", "mixed"]
