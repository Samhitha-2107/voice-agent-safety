"""JSONL read/write. Calls and labels go to SEPARATE files so the auditor never sees ground truth."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Iterable

from .models import Call, Label, Turn


def write_dataset(out_dir: str | Path, items: Iterable[tuple[Call, list[Label]]]) -> tuple[int, int]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    n_calls = n_labels = 0
    with open(out / "calls.jsonl", "w", encoding="utf-8") as fc, \
         open(out / "labels.jsonl", "w", encoding="utf-8") as fl:
        for call, labels in items:
            fc.write(json.dumps(asdict(call), ensure_ascii=False) + "\n")
            n_calls += 1
            for lab in labels:
                fl.write(json.dumps(asdict(lab)) + "\n")
                n_labels += 1
    return n_calls, n_labels


def read_calls(path: str | Path) -> Iterable[Call]:
    with open(path, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            yield Call(d["call_id"], d["start_ts"], d["metadata"], [Turn(**t) for t in d["turns"]])


def read_labels(path: str | Path) -> list[Label]:
    with open(path, encoding="utf-8") as f:
        return [Label(**json.loads(line)) for line in f]
