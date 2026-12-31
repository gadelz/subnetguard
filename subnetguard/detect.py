"""Gaming detectors. Each returns findings with evidence numbers,
never just a label — a subnet owner must be able to audit the claim.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

from .simulate import Scenario


@dataclass
class Finding:
    kind: str            # weight_copy | collusion | sybil | score_anomaly
    actors: list[int]    # validator or miner uids
    score: float         # detector-specific evidence value
    detail: str


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def pearson(a: list[float], b: list[float]) -> float:
    if len(a) < 3:
        return 0.0
    ma, mb = statistics.mean(a), statistics.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else 0.0


def detect_weight_copying(sc: Scenario, threshold: float = 0.999) -> list[Finding]:
    """Honest validators agree on quality but with independent noise,
    so cosine similarity sits well below 0.999. Verbatim copies don't."""
    findings = []
    vs = sc.validators
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            sim = cosine(vs[i].weights, vs[j].weights)
            if sim >= threshold:
                findings.append(Finding(
                    "weight_copy", [vs[i].uid, vs[j].uid], round(sim, 6),
                    f"validators {vs[i].uid} & {vs[j].uid} weight cosine={sim:.6f} "
                    f"(honest independent scoring rarely exceeds 0.99)"))
    return findings


def detect_collusion(sc: Scenario, boost_ratio: float = 3.0,
                     min_cluster: int = 2) -> list[Finding]:
    """A miner is 'boosted' by a validator if that validator weights it
    >= boost_ratio x the median validator. Collusion = the SAME set of
    validators boosting the SAME miner(s) while the rest don't."""
    findings = []
    n = len(sc.miners)
    boosted_by: dict[int, list[int]] = {}
    for m in range(n):
        weights = [v.weights[m] for v in sc.validators]
        med = statistics.median(weights)
        if med <= 0:
            continue
        boosters = [v.uid for v in sc.validators if v.weights[m] >= boost_ratio * med]
        # Only suspicious if a minority boosts: if everyone does, the miner is just good.
        if min_cluster <= len(boosters) <= len(sc.validators) // 2:
            boosted_by[m] = boosters
    # Group miners boosted by identical validator sets -> one cluster finding.
    clusters: dict[tuple, list[int]] = {}
    for miner, boosters in boosted_by.items():
        clusters.setdefault(tuple(sorted(boosters)), []).append(miner)
    for boosters, miners in clusters.items():
        findings.append(Finding(
            "collusion", list(boosters), float(len(miners)),
            f"validators {list(boosters)} jointly over-weight miners {miners} "
            f"(>= {boost_ratio}x median validator weight, minority of validators)"))
    return findings


def detect_sybil(sc: Scenario, threshold: float = 0.999) -> list[Finding]:
    """Distinct miners running distinct models produce response vectors
    with modest correlation. One operator cloning identities produces
    near-perfect correlation across many queries."""
    findings = []
    ms = sc.miners
    parent = list(range(len(ms)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(len(ms)):
        for j in range(i + 1, len(ms)):
            if pearson(ms[i].responses, ms[j].responses) >= threshold:
                parent[find(i)] = find(j)
    groups: dict[int, list[int]] = {}
    for i in range(len(ms)):
        groups.setdefault(find(i), []).append(ms[i].uid)
    for members in groups.values():
        if len(members) >= 2:
            findings.append(Finding(
                "sybil", sorted(members), float(len(members)),
                f"miners {sorted(members)} response correlation >= {threshold} "
                f"across {len(ms[0].responses)} queries — likely one operator"))
    return findings


def detect_score_anomalies(sc: Scenario, z_threshold: float = 2.5) -> list[Finding]:
    """Emission share wildly out of line with observed response quality."""
    findings = []
    qualities = [statistics.mean(m.responses) for m in sc.miners]
    # Expected emission roughly proportional to quality rank share.
    expected = [max(q, 0.01) for q in qualities]
    s = sum(expected)
    expected = [e / s for e in expected]
    ratios = [sc.emissions[i] / expected[i] for i in range(len(sc.miners))]
    mu, sd = statistics.mean(ratios), statistics.pstdev(ratios) or 1e-9
    for i, r in enumerate(ratios):
        z = (r - mu) / sd
        if z >= z_threshold and r >= 2.0:
            findings.append(Finding(
                "score_anomaly", [sc.miners[i].uid], round(z, 2),
                f"miner {sc.miners[i].uid} emission {sc.emissions[i]:.2%} is "
                f"{r:.1f}x quality-implied share (z={z:.2f})"))
    return findings


def run_all(sc: Scenario) -> list[Finding]:
    return (detect_weight_copying(sc) + detect_collusion(sc)
            + detect_sybil(sc) + detect_score_anomalies(sc))
