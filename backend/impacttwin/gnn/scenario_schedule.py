"""Deterministic, resume-friendly path-rank schedules for audited scenarios."""

from hashlib import sha256
from itertools import islice
from math import gcd


def rotating_path_ranks(scenario_id, eligible_count, paths_per_epoch, epoch, seed):
    """Cycle through every eligible ordinal before repeating any ordinal."""
    if eligible_count < 1 or paths_per_epoch < 1 or epoch < 0:
        raise ValueError("Positive scenario size and quota and a nonnegative epoch are required.")
    token = sha256(f"{seed}:{scenario_id}".encode()).digest()
    start = int.from_bytes(token[:16], "big") % eligible_count
    stride = 1 + int.from_bytes(token[16:], "big") % eligible_count
    while gcd(stride, eligible_count) != 1:
        stride = stride % eligible_count + 1
    quota = min(paths_per_epoch, eligible_count)
    return tuple((start + (epoch * quota + offset) * stride) % eligible_count for offset in range(quota))


def scenario_batches(rows, batch_scenarios, paths_per_epoch, epoch, seed, *, start_batch=0):
    """Yield bounded scenario batches; ordering follows the frozen audit manifest."""
    if batch_scenarios < 1 or start_batch < 0:
        raise ValueError("Positive batch size and a nonnegative resume position are required.")
    eligible = (row for row in rows if row.get("eligible", 0) > 0)
    eligible = islice(eligible, start_batch * batch_scenarios, None)
    while batch := tuple(islice(eligible, batch_scenarios)):
        yield tuple((row["id"], rotating_path_ranks(row["id"], row["eligible"], paths_per_epoch, epoch, seed))
                    for row in batch)
