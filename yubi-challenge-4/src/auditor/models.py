"""Core data model. Immutable where possible so state can't be mutated by accident."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Turn:
    """One utterance in a call. (call_id, turn_idx) is the idempotency key."""
    call_id: str
    turn_idx: int
    speaker: str  # "agent" | "customer"
    text: str
    ts: str  # ISO-8601 with offset


@dataclass
class Call:
    call_id: str
    start_ts: str
    metadata: dict
    turns: list[Turn] = field(default_factory=list)


@dataclass(frozen=True)
class Label:
    """Ground truth, produced ONLY by the simulator. The auditor never sees it.

    turn_idx is None for call-level violations (e.g. calling hours).
    `hard` marks obfuscated/noisy violations so recall can be reported per difficulty.
    """
    call_id: str
    policy_id: str
    turn_idx: int | None
    hard: bool
