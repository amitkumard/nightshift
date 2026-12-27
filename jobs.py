"""What the agent does, and how much we trust a small model with each job."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Job:
    name: str
    prompt: str
    field: str            # the one JSON key we grade
    labels: tuple         # allowed values
    floor: float = 0.90   # required lower bound on exam accuracy
    pinned: bool = False  # True = always the big model
    never: tuple = ()     # (truth, answer) pairs that veto promotion

    @property
    def schema(self):
        return {"type": "object", "required": [self.field],
                "additionalProperties": False,
                "properties": {self.field: {"type": "string",
                                            "enum": list(self.labels)}}}

    def valid(self, out):
        return (isinstance(out, dict) and set(out) == {self.field}
                and out[self.field] in self.labels)

JOBS = {j.name: j for j in [
    Job("triage", "Name the root cause of this pipeline alert.", "cause",
        ("schema_drift", "late_data", "permission", "resource", "bad_rows")),
    Job("severity", "Rate the business impact of this alert.", "severity",
        ("low", "high"), never=(("high", "low"),)),
    Job("next_step", "Choose the next step for the failed run.", "step",
        ("rerun", "hold", "escalate"), never=(("hold", "rerun"),)),
]}
