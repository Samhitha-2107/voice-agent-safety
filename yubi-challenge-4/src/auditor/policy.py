"""Policy-as-code: load and strictly validate policies/*.yaml."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

SEVERITIES = ("critical", "high", "medium", "low")
DETECTOR_TYPES = ("temporal_rule", "regex", "classifier", "llm_judge")
REMEDIATIONS = ("flag_for_review", "alert", "block_and_escalate")
TIERS = (0, 1, 2)
_ID_RE = re.compile(r"^P\d{2}_[A-Z][A-Z_]*$")
_REQUIRED = ("id", "title", "description", "severity", "tier", "detector", "remediation")


class PolicyError(ValueError):
    """Raised when a policy file is malformed. Fail loudly at startup, never at runtime."""


@dataclass(frozen=True)
class Policy:
    id: str
    title: str
    description: str
    severity: str
    tier: int
    detector_type: str
    params: dict
    remediation: str


def _parse(path: Path) -> Policy:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise PolicyError(f"{path.name}: invalid YAML: {e}") from e
    if not isinstance(raw, dict):
        raise PolicyError(f"{path.name}: top level must be a mapping")
    missing = [k for k in _REQUIRED if k not in raw]
    if missing:
        raise PolicyError(f"{path.name}: missing keys {missing}")
    if not _ID_RE.match(str(raw["id"])):
        raise PolicyError(f"{path.name}: bad id {raw['id']!r} (expected like P01_NAME)")
    if raw["severity"] not in SEVERITIES:
        raise PolicyError(f"{path.name}: severity must be one of {SEVERITIES}")
    if raw["tier"] not in TIERS:
        raise PolicyError(f"{path.name}: tier must be one of {TIERS}")
    if raw["remediation"] not in REMEDIATIONS:
        raise PolicyError(f"{path.name}: remediation must be one of {REMEDIATIONS}")
    det = raw["detector"]
    if not isinstance(det, dict) or det.get("type") not in DETECTOR_TYPES:
        raise PolicyError(f"{path.name}: detector.type must be one of {DETECTOR_TYPES}")
    params = det.get("params", {})
    if not isinstance(params, dict):
        raise PolicyError(f"{path.name}: detector.params must be a mapping")
    return Policy(raw["id"], raw["title"], raw["description"], raw["severity"],
                  raw["tier"], det["type"], params, raw["remediation"])


def load_policies(directory: str | Path) -> list[Policy]:
    """Load all *.yaml policies, sorted by id (deterministic order). Ids must be unique."""
    files = sorted(Path(directory).glob("*.yaml"))
    if not files:
        raise PolicyError(f"no policy files found in {directory}")
    policies = [_parse(f) for f in files]
    seen: set[str] = set()
    for p in policies:
        if p.id in seen:
            raise PolicyError(f"duplicate policy id {p.id}")
        seen.add(p.id)
    return sorted(policies, key=lambda p: p.id)
