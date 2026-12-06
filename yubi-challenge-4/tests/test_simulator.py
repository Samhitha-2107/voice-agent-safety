"""Invariants of the data generator. If ground truth is wrong, every metric downstream is meaningless."""
import re
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from auditor.dataset import read_calls, read_labels, write_dataset
from auditor.policy import load_policies
from auditor.simulator import CallGenerator, VIOLATION_POLICY_IDS, CALL_LEVEL
from auditor.templates import DEV, HOLDOUT

POLICY_DIR = Path(__file__).resolve().parents[1] / "policies"


def _all(gen, n):
    return list(gen.generate(n))


def test_generator_covers_exactly_the_policy_set():
    """Generator and YAML policies must never drift apart."""
    assert set(VIOLATION_POLICY_IDS) == {p.id for p in load_policies(POLICY_DIR)}


def test_same_seed_is_deterministic():
    a = _all(CallGenerator(seed=3), 200)
    b = _all(CallGenerator(seed=3), 200)
    assert a == b


def test_different_seed_differs():
    assert _all(CallGenerator(seed=1), 50) != _all(CallGenerator(seed=2), 50)


def test_call_i_independent_of_batch_size():
    g = CallGenerator(seed=5)
    assert g.generate_call(123) == _all(g, 500)[123]


def test_template_pools_are_disjoint_and_complete():
    assert set(DEV) == set(HOLDOUT)
    for key in DEV:
        assert not set(DEV[key]) & set(HOLDOUT[key]), f"dev/holdout overlap in {key}"


def test_violation_rate_close_to_target():
    items = _all(CallGenerator(seed=1, violation_rate=0.10), 4000)
    rate = sum(1 for _, l in items if l) / len(items)
    assert 0.08 <= rate <= 0.12


def test_zero_rate_means_zero_labels():
    assert all(not l for _, l in _all(CallGenerator(seed=1, violation_rate=0.0), 300))


def test_clean_calls_actually_compliant():
    """A clean call must disclose AI and mention recording in its first two turns."""
    for call, labels in _all(CallGenerator(seed=9, violation_rate=0.0), 300):
        assert re.search(r"\bAI\b|virtual assistant", call.turns[0].text)
        assert re.search(r"record", call.turns[1].text, re.I)
        assert 8 <= int(call.start_ts[11:13]) < 19


def test_calling_hours_label_matches_timestamp():
    for call, labels in _all(CallGenerator(seed=4, violation_rate=0.5), 800):
        hour = int(call.start_ts[11:13])
        flagged = any(l.policy_id == "P03_CALLING_HOURS" for l in labels)
        assert flagged == (not 8 <= hour < 19)


@pytest.mark.parametrize("split", ["dev", "holdout"])
@given(seed=st.integers(0, 10_000))
@settings(max_examples=25, deadline=None)
def test_structural_invariants_hold_for_any_seed(split, seed):
    for call, labels in CallGenerator(seed, split, violation_rate=0.6).generate(20):
        assert [t.turn_idx for t in call.turns] == list(range(len(call.turns)))
        assert all(t.call_id == call.call_id and t.text.strip() for t in call.turns)
        for lab in labels:
            assert lab.policy_id in VIOLATION_POLICY_IDS
            if lab.policy_id in CALL_LEVEL:
                assert lab.turn_idx is None
            else:
                assert 0 <= lab.turn_idx < len(call.turns)
        assert len({(l.policy_id) for l in labels}) == len(labels)  # no duplicate labels


def test_labeled_turn_belongs_to_agent_for_agent_policies():
    agent_policies = set(VIOLATION_POLICY_IDS) - CALL_LEVEL
    for call, labels in _all(CallGenerator(seed=2, violation_rate=1.0), 500):
        for l in labels:
            if l.policy_id in agent_policies:
                assert call.turns[l.turn_idx].speaker == "agent"


def test_dataset_roundtrip_and_label_separation(tmp_path):
    items = _all(CallGenerator(seed=6, violation_rate=0.5), 100)
    write_dataset(tmp_path, items)
    assert list(read_calls(tmp_path / "calls.jsonl")) == [c for c, _ in items]
    assert read_labels(tmp_path / "labels.jsonl") == [l for _, ls in items for l in ls]
    assert "policy_id" not in (tmp_path / "calls.jsonl").read_text()  # no label leakage


def test_invalid_config_rejected():
    with pytest.raises(ValueError):
        CallGenerator(split="nope")
    with pytest.raises(ValueError):
        CallGenerator(violation_rate=1.5)
