"""Command-line entry point.  python -m auditor.cli {generate|policies|demo}"""
from __future__ import annotations

import argparse
import time
from collections import Counter
from pathlib import Path

from .dataset import write_dataset
from .policy import load_policies
from .simulator import CallGenerator

DEFAULT_POLICY_DIR = Path(__file__).resolve().parents[2] / "policies"


def _cmd_policies(args) -> None:
    for p in load_policies(args.policy_dir):
        print(f"{p.id:<28} {p.severity:<9} tier{p.tier} {p.detector_type:<13} -> {p.remediation}")


def _cmd_generate(args) -> None:
    gen = CallGenerator(args.seed, args.split, args.violation_rate, args.hard_rate)
    t0 = time.perf_counter()
    items = list(gen.generate(args.n))
    n_calls, n_labels = write_dataset(args.out, items)
    by_policy = Counter(l.policy_id for _, labels in items for l in labels)
    dirty = sum(1 for _, labels in items if labels)
    print(f"[generate] split={args.split} seed={args.seed}: {n_calls} calls, {n_labels} violations "
          f"in {dirty} calls ({dirty / max(n_calls, 1):.1%}) -> {args.out}  [{time.perf_counter() - t0:.2f}s]")
    for pid, c in sorted(by_policy.items()):
        print(f"    {pid:<28} {c}")


def _cmd_demo(args) -> None:
    print("=== Voice-Agent Audit: scaffold demo ===")
    print("\n[1/2] Loaded policies:")
    _cmd_policies(args)
    print("\n[2/2] Generating sample dataset:")
    _cmd_generate(args)
    print("\nNOTE: detection engine arrives in the next milestone; this demo currently "
          "validates policies + data generation only.")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="auditor")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("policies", _cmd_policies), ("generate", _cmd_generate), ("demo", _cmd_demo)):
        sp = sub.add_parser(name)
        sp.add_argument("--policy-dir", default=str(DEFAULT_POLICY_DIR))
        sp.add_argument("--n", type=int, default=5000)
        sp.add_argument("--seed", type=int, default=7)
        sp.add_argument("--split", default="dev", choices=["dev", "holdout"])
        sp.add_argument("--violation-rate", type=float, default=0.08)
        sp.add_argument("--hard-rate", type=float, default=0.25)
        sp.add_argument("--out", default="data/sample")
        sp.set_defaults(fn=fn)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
