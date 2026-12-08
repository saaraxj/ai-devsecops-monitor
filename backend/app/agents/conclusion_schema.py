"""Gemini wire schemas are separate from strict internal conclusion validation."""

from copy import deepcopy

from app.agents.schemas import Conclusion

CONSTRAINTS = ("minLength", "maxLength", "minItems", "maxItems", "minimum", "maximum")
OUTPUT_GUIDE = (
    "Return observations, hypotheses, recommendations and uncertainties as arrays. "
    "Claims must cite 1-12 successful tool evidence IDs. Use at most 12 claims per "
    "section and at most 2000 characters per claim. Confidence is low, medium or high. "
    "Omit proposal entirely when no follow-up is warranted; do not emit an empty object. "
    "A proposal must be capture_followup with arguments.samples between 1 and 5 and "
    "arguments.interval_seconds between 0.2 and 1. Supply its reason, expected_impact "
    "and risks, each at most 1000 characters. Add no fields outside the schema. "
    "Backend validation and explicit approval remain mandatory."
    " Cite fact_ids from metrics.intelligence.facts or successful tools' facts. "
    "Use empty arrays when no fact, "
    "measurement or diagnostic quote is available, never invent identifiers. "
    "Measurements must exactly match a numeric field of a cited fact. "
    "Supply contradictory_fact_ids and uncertainties for hypotheses, and priority, "
    "reasoning, expected_benefit and verification_steps for recommendations. "
    "The legacy confidence enum is only a qualitative model opinion, not a score."
)
PROBE_PROMPT = (
    "This is a JSON schema capability diagnostic with no monitoring capture. "
    "Return a JSON object matching the supplied schema. Use empty arrays for claims. "
    "If summary or uncertainties is present, state that no capture was supplied. "
    "Do not propose any action; omit proposal when optional."
)


def _project(node, definitions, keep=(), stack=()):
    if "$ref" in node:
        reference = node["$ref"]
        if not reference.startswith("#/$defs/") or reference in stack:
            raise ValueError("Unsupported conclusion schema reference")
        target = definitions[reference.removeprefix("#/$defs/")]
        return _project(target, definitions, keep, (*stack, reference))
    if "anyOf" in node:
        branches = [item for item in node["anyOf"] if item.get("type") != "null"]
        if len(branches) != 1:
            raise ValueError("Unsupported non-null conclusion union")
        return _project(branches[0], definitions, keep, stack)
    result = {"type": node["type"]}
    if node["type"] == "object":
        properties = {
            name: _project(value, definitions, keep, stack)
            for name, value in node["properties"].items()
        }
        result.update(properties=properties, required=list(properties))
    elif node["type"] == "array":
        result["items"] = _project(node["items"], definitions, keep, stack)
    if "const" in node:
        result["enum"] = [node["const"]]
    elif "enum" in node:
        result["enum"] = list(node["enum"])
    for keyword in keep:
        if keyword in node:
            result[keyword] = deepcopy(node[keyword])
    return result


def _conclusion_schema(keep=()):
    internal = Conclusion.model_json_schema()
    result = _project(internal, internal.get("$defs", {}), keep)
    result["required"].remove("proposal")
    return result


def provider_conclusion_schema():
    """Only simple objects, arrays, primitives and enums cross the provider boundary.

    Optional internal None is represented by omitting proposal, not a nullable
    schema union. All original Pydantic constraints are applied after generation.
    """
    return _conclusion_schema()


def validate_conclusion(value):
    return Conclusion.model_validate(value)


def structured_probes():
    """A compatible ladder followed by one-feature comparisons and the old schema."""
    production = provider_conclusion_schema()
    probes = {
        "minimal": {
            "type": "object",
            "properties": {"summary": {"type": "string"}},
            "required": ["summary"],
        }
    }
    properties = {}
    for name in ("observations", "hypotheses", "recommendations", "uncertainties"):
        properties[name] = deepcopy(production["properties"][name])
        probes[name] = {
            "type": "object",
            "properties": deepcopy(properties),
            "required": list(properties),
        }
    probes["production"] = production
    probes["closed_objects"] = _conclusion_schema(("additionalProperties",))
    for keyword in CONSTRAINTS:
        probes[f"constraint_{keyword}"] = _conclusion_schema((keyword,))
    nullable = deepcopy(production)
    nullable["properties"]["proposal"] = {
        "anyOf": [nullable["properties"]["proposal"], {"type": "null"}]
    }
    probes["nullable_proposal"] = nullable
    references = deepcopy(production)
    references["$defs"] = {"ActionProposal": references["properties"]["proposal"]}
    references["properties"]["proposal"] = {"$ref": "#/$defs/ActionProposal"}
    probes["references"] = references
    constant = deepcopy(production)
    action = constant["properties"]["proposal"]["properties"]["action"]
    action["const"] = action.pop("enum")[0]
    probes["const_action"] = constant
    # Diagnostic comparison only. Never used by the production adapter.
    probes["legacy_full"] = Conclusion.model_json_schema()
    return probes


def schema_metadata(schema):
    """Describe a static application schema without logging any provider payload."""
    import hashlib
    import json

    keywords = set()

    def visit(node):
        keywords.update(node)
        for value in node.get("properties", {}).values():
            visit(value)
        for value in node.get("$defs", {}).values():
            visit(value)
        if "items" in node:
            visit(node["items"])
        for value in node.get("anyOf", []):
            visit(value)

    visit(schema)
    encoded = json.dumps(schema, sort_keys=True).encode("utf-8")
    return {
        "schema_sha256": hashlib.sha256(encoded).hexdigest(),
        "schema_bytes": len(encoded),
        "schema_keywords": sorted(keywords),
    }
