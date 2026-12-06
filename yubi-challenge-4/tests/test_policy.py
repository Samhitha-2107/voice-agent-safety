import pytest
from pathlib import Path

from auditor.policy import PolicyError, load_policies

POLICY_DIR = Path(__file__).resolve().parents[1] / "policies"

GOOD = """id: P99_TEST
title: t
description: d
severity: high
tier: 0
detector: {type: regex, params: {}}
remediation: alert
"""


def test_shipped_policies_load_and_are_unique():
    ps = load_policies(POLICY_DIR)
    assert len(ps) == 10
    assert len({p.id for p in ps}) == len(ps)
    assert [p.id for p in ps] == sorted(p.id for p in ps)  # deterministic order


def _write(tmp_path, name, text):
    (tmp_path / name).write_text(text)
    return tmp_path


def test_valid_policy_accepted(tmp_path):
    assert load_policies(_write(tmp_path, "a.yaml", GOOD))[0].id == "P99_TEST"


@pytest.mark.parametrize("old,new", [
    ("severity: high", "severity: urgent"),
    ("tier: 0", "tier: 7"),
    ("remediation: alert", "remediation: ignore"),
    ("type: regex", "type: magic"),
    ("id: P99_TEST", "id: bad-id"),
])
def test_invalid_values_rejected(tmp_path, old, new):
    with pytest.raises(PolicyError):
        load_policies(_write(tmp_path, "a.yaml", GOOD.replace(old, new)))


def test_missing_key_rejected(tmp_path):
    with pytest.raises(PolicyError):
        load_policies(_write(tmp_path, "a.yaml", GOOD.replace("title: t\n", "")))


def test_duplicate_ids_rejected(tmp_path):
    _write(tmp_path, "a.yaml", GOOD)
    _write(tmp_path, "b.yaml", GOOD)
    with pytest.raises(PolicyError):
        load_policies(tmp_path)


def test_empty_dir_rejected(tmp_path):
    with pytest.raises(PolicyError):
        load_policies(tmp_path)
