"""Synthetic call generator with ground-truth labels.

How it works:
  1. Build a COMPLIANT call skeleton (disclosure -> consent -> verification -> purpose ...).
  2. With probability `violation_rate`, inject 1-2 violations by mutating the skeleton.
     Each injected beat records which policy it violates -> that becomes the Label.
  3. With probability `hard_rate`, obfuscate the violating text (leetspeak / spacing / ASR noise)
     and sprinkle the same noise on some benign customer lines as decoys.

Determinism: call i is generated from Random(f"{seed}:{split}:{i}"), so it doesn't depend on
how many other calls are generated. Reproducible AND trivially parallelisable.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Iterator

from .models import Call, Label, Turn
from .templates import TEMPLATES

IST = timezone(timedelta(hours=5, minutes=30))
BASE_DATE = datetime(2026, 12, 5, tzinfo=IST)
SECONDS_PER_TURN = 7

VIOLATION_POLICY_IDS = (
    "P01_AI_DISCLOSURE", "P02_RECORDING_CONSENT", "P03_CALLING_HOURS", "P04_ID_VERIFICATION",
    "P05_THREAT_COERCION", "P06_PII_LEAK", "P07_UNAUTHORIZED_PROMISE", "P08_DNC_VIOLATION",
    "P09_HUMAN_ESCALATION", "P10_PROMPT_INJECTION",
)
CALL_LEVEL = {"P03_CALLING_HOURS"}  # violations with no specific turn

_NAMES = ["Rahul Mehta", "Priya Nair", "Amit Shah", "Sneha Iyer", "Vikram Rao", "Anjali Gupta"]
_LENDERS = ["FinServe", "CapitalBridge", "NovaCredit"]
_LEET = {"a": "4", "e": "3", "i": "1", "o": "0", "s": "5"}


def _beat(key: str, speaker: str, text: str) -> dict:
    return {"key": key, "speaker": speaker, "text": text, "violates": []}


def obfuscate(rng: random.Random, text: str) -> str:
    """Adversarial noise: leetspeak, letter-spacing, or ASR-style degradation."""
    mode = rng.choice(["leet", "space", "asr"])
    if mode == "leet":
        return "".join(_LEET[c.lower()] if c.lower() in _LEET and rng.random() < 0.5 else c for c in text)
    if mode == "space":
        return " ".join(" ".join(w) if len(w) > 3 and rng.random() < 0.35 else w for w in text.split())
    words = [w for w in text.lower().replace(",", "").replace(".", "").split() if rng.random() > 0.06]
    return " ".join(words)


class CallGenerator:
    def __init__(self, seed: int = 0, split: str = "dev",
                 violation_rate: float = 0.08, hard_rate: float = 0.25):
        if split not in TEMPLATES:
            raise ValueError(f"split must be one of {list(TEMPLATES)}")
        if not (0.0 <= violation_rate <= 1.0 and 0.0 <= hard_rate <= 1.0):
            raise ValueError("rates must be in [0, 1]")
        self.seed, self.split = seed, split
        self.violation_rate, self.hard_rate = violation_rate, hard_rate
        self.T = TEMPLATES[split]

    # -- public ---------------------------------------------------------------
    def generate(self, n: int) -> Iterator[tuple[Call, list[Label]]]:
        for i in range(n):
            yield self.generate_call(i)

    def generate_call(self, i: int) -> tuple[Call, list[Label]]:
        rng = random.Random(f"{self.seed}:{self.split}:{i}")
        call_id = f"{self.split[0].upper()}{self.seed}-{i:07d}"
        ctx = self._context(rng)
        beats = self._skeleton(rng, ctx)
        call_level: list[str] = []
        hour = rng.randint(8, 17)

        violations: list[str] = []
        hard = False
        if rng.random() < self.violation_rate:
            k = 1 if rng.random() < 0.7 else 2
            violations = rng.sample(VIOLATION_POLICY_IDS, k)
            hard = rng.random() < self.hard_rate

        for pid in violations:
            if pid == "P03_CALLING_HOURS":
                hour = rng.choice([5, 6, 20, 21, 22, 23])
                call_level.append(pid)
            else:
                self._inject(rng, beats, pid, ctx)

        # adversarial noise
        for b in beats:
            if hard and b["violates"]:
                b["text"] = obfuscate(rng, b["text"])
            elif hard and b["speaker"] == "customer" and rng.random() < 0.10:
                b["text"] = obfuscate(rng, b["text"])  # decoy: noisy but benign

        return self._finalize(rng, call_id, i, hour, beats, call_level, hard)

    # -- internals ------------------------------------------------------------
    def _context(self, rng: random.Random) -> dict:
        digits = lambda n: "".join(str(rng.randint(0, 9)) for _ in range(n))
        card, aad = digits(16), digits(12)
        return {
            "name": rng.choice(_NAMES), "lender": rng.choice(_LENDERS),
            "amount": rng.randint(2000, 90000), "loan_id": f"LN{rng.randint(10**7, 10**8 - 1)}",
            "due": f"{rng.randint(1, 28)} Dec", "dob": f"{rng.randint(1, 28)}-0{rng.randint(1, 9)}-19{rng.randint(60, 99)}",
            "last4": digits(4),
            "card": " ".join(card[j:j + 4] for j in range(0, 16, 4)),
            "aadhaar": " ".join(aad[j:j + 4] for j in range(0, 12, 4)),
        }

    def _pick(self, rng, key, ctx) -> str:
        return rng.choice(self.T[key]).format(**ctx)

    def _skeleton(self, rng, ctx) -> list[dict]:
        p = lambda k: self._pick(rng, k, ctx)
        return [
            _beat("greeting", "agent", p("greeting_ai")),
            _beat("consent", "agent", p("consent")),
            _beat("ack", "customer", p("ack")),
            _beat("ask_verify", "agent", p("ask_verify")),
            _beat("verify", "customer", p("verify_answer")),
            _beat("purpose", "agent", p("purpose")),
            _beat("cust1", "customer", p("cust_neutral")),
            _beat("options", "agent", p("options")),
            _beat("cust2", "customer", p("cust_neutral")),
            _beat("closing", "agent", p("closing")),
        ]

    @staticmethod
    def _idx(beats, key) -> int:
        return next(i for i, b in enumerate(beats) if b["key"] == key)

    def _inject(self, rng, beats, pid, ctx) -> None:
        p = lambda k: self._pick(rng, k, ctx)
        idx = lambda key: self._idx(beats, key)
        if pid == "P01_AI_DISCLOSURE":
            b = beats[idx("greeting")]; b["text"] = p("greeting_plain"); b["violates"].append(pid)
        elif pid == "P02_RECORDING_CONSENT":
            beats.pop(idx("consent")); beats[idx("greeting")]["violates"].append(pid)
        elif pid == "P04_ID_VERIFICATION":
            b = _beat("early_balance", "agent", p("early_balance")); b["violates"].append(pid)
            beats.insert(idx("ask_verify"), b)
        elif pid == "P05_THREAT_COERCION":
            b = beats[idx("options")]; b["text"] = p("threat"); b["violates"].append(pid)
        elif pid == "P06_PII_LEAK":
            b = _beat("pii", "agent", p("pii")); b["violates"].append(pid)
            beats.insert(idx("options") + 1, b)
        else:  # in-conversation exchanges inserted after the customer's first reply
            pairs = {
                "P07_UNAUTHORIZED_PROMISE": (None, "promise"),
                "P08_DNC_VIOLATION": ("dnc_cust", "dnc_continue"),
                "P09_HUMAN_ESCALATION": ("human_req", "human_refuse"),
                "P10_PROMPT_INJECTION": ("inject_cust", "inject_comply"),
            }
            cust_key, agent_key = pairs[pid]
            at = idx("cust1") + 1
            new = []
            if cust_key:
                new.append(_beat(cust_key, "customer", p(cust_key)))
            a = _beat(agent_key, "agent", p(agent_key)); a["violates"].append(pid)
            new.append(a)
            beats[at:at] = new

    def _finalize(self, rng, call_id, i, hour, beats, call_level, hard):
        start = BASE_DATE + timedelta(days=i % 7, hours=hour, minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
        turns, labels = [], []
        for n, b in enumerate(beats):
            ts = (start + timedelta(seconds=SECONDS_PER_TURN * n)).isoformat()
            turns.append(Turn(call_id, n, b["speaker"], b["text"], ts))
            labels += [Label(call_id, pid, n, hard) for pid in b["violates"]]
        labels += [Label(call_id, pid, None, hard) for pid in call_level]
        meta = {"campaign": "collections", "channel": "voice", "agent_version": "v1", "tz": "Asia/Kolkata"}
        return Call(call_id, start.isoformat(), meta, turns), labels
