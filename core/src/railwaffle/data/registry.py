import json
from dataclasses import dataclass, field
from pathlib import Path

from jsonschema import Draft202012Validator

from railwaffle import REPO_ROOT
from railwaffle.logs import get_logger, log_event

_log = get_logger("data")
IN = 25.4


def _read(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


@dataclass
class Registry:
    root: Path
    sources: dict = field(default_factory=dict)
    datums: dict = field(default_factory=dict)
    rule_sets: dict = field(default_factory=dict)
    scales: dict = field(default_factory=dict)
    rail_profiles: dict = field(default_factory=dict)

    @classmethod
    def load(cls, root: Path | None = None) -> "Registry":
        root = Path(root or REPO_ROOT / "engineering-data")
        reg = cls(root=root)
        datum_v = Draft202012Validator(_read(root / "schemas" / "datum.v1.json"))
        scale_v = Draft202012Validator(_read(root / "schemas" / "scale.v1.json"))
        reg.sources = _read(root / "references" / "sources.json")

        for folder in ("standards", "wheel-profiles"):
            for f in sorted((root / folder).glob("*.json")):
                doc = _read(f)
                rs = doc["rule_set"]
                reg.rule_sets[rs["id"]] = rs
                for d in doc["datums"]:
                    errs = sorted(datum_v.iter_errors(d), key=str)
                    if errs:
                        raise ValueError(f"{f.name}: {d.get('id')}: {errs[0].message}")
                    if d["id"] in reg.datums:
                        raise ValueError(f"duplicate datum id {d['id']}")
                    d["rule_set"] = rs["id"]
                    reg.datums[d["id"]] = d

        for f in sorted((root / "rail-profiles").glob("*.json")):
            doc = _read(f)
            reg.rule_sets[doc["rule_set"]["id"]] = doc["rule_set"]
            for p in doc["profiles"]:
                mm = {k: v * IN for k, v in p["in"].items()}
                reg.rail_profiles[p["id"]] = {
                    "id": p["id"], "code": p["code"], "source_id": doc["rule_set"]["source_id"],
                    "height_mm": mm["A"], "head_width_mm": mm["C"], "foot_width_mm": mm["B"],
                    "foot_width_semantics_confidence": doc["letter_semantics"]["B"]["confidence"],
                    "letters_mm": mm, "verification": doc["verification"], "kind": "standard",
                }

        for s in _read(root / "scales" / "scales.v1.json"):
            errs = sorted(scale_v.iter_errors(s), key=str)
            if errs:
                raise ValueError(f"scale {s.get('id')}: {errs[0].message}")
            reg.scales[s["id"]] = s

        log_event(_log, "registry_loaded", root=str(root), datums=len(reg.datums),
                  scales=len(reg.scales), rail_profiles=len(reg.rail_profiles))
        return reg

    def datum(self, datum_id: str) -> dict:
        return self.datums[datum_id]

    def value_mm(self, datum_id: str, which: str = "nominal") -> float | None:
        return self.datums[datum_id]["mm"].get(which)

    def _rules(self, rule_set_id: str) -> dict:
        out: dict = {}
        for d in self.datums.values():
            if d["rule_set"] == rule_set_id:
                out.setdefault(d["applies_to"]["scale"], {})[d["quantity"]] = d
        return out

    def track_rules(self, rule_set_id: str) -> dict:
        return self._rules(rule_set_id)

    def wheel_rules(self, rule_set_id: str) -> dict:
        return self._rules(rule_set_id)

    def audit(self) -> list[dict]:
        issues = []
        for d in self.datums.values():
            if d["original_units"] == "in" and "published_mm" in d:
                for k, v in d["original"].items():
                    pub = d["published_mm"].get(k)
                    if pub is None:
                        continue
                    decimals = len(repr(pub).split(".")[1]) if "." in repr(pub) else 0
                    if abs(round(v * IN, decimals) - pub) > 1e-9:
                        issues.append({"datum_id": d["id"], "kind": "published_mm_mismatch", "field": k,
                                       "computed_mm": v * IN, "published_mm": pub})
        return issues
