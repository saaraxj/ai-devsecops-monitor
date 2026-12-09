"""Numeric validation regression: deterministic unit display, no provider involved."""

import pytest

from app.agents.intelligence import validate_claims
from app.agents.schemas import Conclusion


def validate(
    text, stored, supplied, unit="bytes", field="max", fact_id="metric:rss_bytes", cited=True
):
    fact = {"id": fact_id, "metric": fact_id.split(":")[-1], "unit": unit, field: stored}
    claim = {
        "text": text,
        "evidence_ids": ["tool:metrics"],
        "fact_ids": [fact_id] if cited else [],
        "measurements": [{"fact_id": fact_id, "field": field, "value": supplied}],
    }
    evidence = [{"evidence_id": "tool:metrics", "status": "completed", "facts": [fact]}]
    return validate_claims(Conclusion.model_validate({"observations": [claim]}), evidence)[0]


@pytest.mark.parametrize("fact_id", ["metric:rss_bytes", "metric:ram_used_bytes"])
@pytest.mark.parametrize(
    "text,stored,supplied,unit,field",
    [
        ("Memory reached 1,024 bytes.", 1024, 1024, "bytes", "max"),
        ("Memory reached 128 MiB.", 128 * 1024**2, 128 * 1024**2, "bytes", "max"),
        ("Memory reached 128 MiB.", 128 * 1024**2, 128, "bytes", "max"),
        ("Memory reached 134.22 MB.", 128 * 1024**2, 134.22, "bytes", "max"),
        ("Memory reached 134.22 MB.", 128 * 1024**2, 128 * 1024**2, "bytes", "max"),
        ("Rate peaked at 2.50 MiB/s.", 2.5 * 1024**2, 2.5, "bytes/s", "max"),
        ("Memory changed by −1.50 MiB.", -1.5 * 1024**2, -1.5 * 1024**2, "bytes", "net_change"),
        ("CPU reached 95.3%.", 95.25, 95.3, "%", "max"),
        ("Duration was 1,500 ms.", 1.5, 1500, "", "duration_seconds"),
        ("Memory was 1.34217728e8 bytes.", 128 * 1024**2, 128 * 1024**2, "bytes", "max"),
    ],
)
def test_displayed_number_matches_authoritative_field(text, stored, supplied, unit, field, fact_id):
    assert (
        validate(text, stored, supplied, unit, field, fact_id)["status"]
        == "structured_checks_passed"
    )


@pytest.mark.parametrize(
    "text,stored,supplied,unit,field",
    [
        ("Memory reached 0 GiB.", 128 * 1024**2, 0, "bytes", "max"),
        ("Memory reached 128 MB.", 128 * 1024**2, 128 * 1024**2, "bytes", "max"),
        ("Memory reached 128 MiB.", 128 * 1000**2, 128, "bytes", "max"),
        ("Memory reached 128.", 128 * 1024**2, 128, "bytes", "max"),
        ("Memory reached 128 MiB/s.", 128 * 1024**2, 128, "bytes", "max"),
        ("Count reached 1 KiB.", 1024, 1024, "bytes", "count"),
        ("Memory reached 999 MiB.", 128 * 1024**2, 999, "bytes", "max"),
        ("CPU reached 96%.", 95.25, 96, "%", "max"),
        ("Memory reached 128 MiB.", 128 * 1024**2, 0, "bytes", "max"),
        ("Memory changed by 1.50 MiB.", -1.5 * 1024**2, 1.5, "bytes", "net_change"),
        ("Duration was 1,500 ms.", 1.5, 1500, "bytes", "max"),
    ],
)
def test_incompatible_or_invented_numbers_remain_withheld(text, stored, supplied, unit, field):
    assert validate(text, stored, supplied, unit, field)["status"] == "withheld"


def test_normalization_cannot_bypass_fact_binding_or_manufacture_diagnostic_quotes():
    assert validate("Memory was 128 MiB.", 128 * 1024**2, 128, cited=False)["status"] == "withheld"
    claim = Conclusion.model_validate(
        {
            "observations": [
                {
                    "text": "CPU was 999%; authorized log said healthy",
                    "evidence_ids": ["tool:metrics", "tool:log"],
                    "fact_ids": ["cpu"],
                    "measurements": [{"fact_id": "cpu", "field": "max", "value": 95}],
                    "diagnostic_quotes": [{"evidence_id": "tool:log", "quote": "CPU was 999%"}],
                }
            ]
        }
    )
    result = validate_claims(
        claim,
        [
            {
                "evidence_id": "tool:metrics",
                "status": "completed",
                "facts": [{"id": "cpu", "unit": "%", "max": 95}],
            },
            {
                "evidence_id": "tool:log",
                "status": "completed",
                "tool": "read_authorized_log",
                "text": "healthy",
            },
        ],
    )[0]
    assert result["status"] == "withheld" and any("quotation" in i for i in result["issues"])
