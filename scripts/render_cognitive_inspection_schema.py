"""Render the shared inspection schemas from their Foundry wire models.

Run from the repository root: python -m scripts.render_cognitive_inspection_schema
"""

from pathlib import Path
from textwrap import indent
from typing import Any

import yaml
from pydantic.json_schema import models_json_schema

from logos_observability.cognition import (
    BaselineRun,
    InspectionBrowsePage,
    InspectionPage,
    InspectionReadback,
    InspectionRecord,
    InspectionScopePage,
    InspectionVectorReadback,
)

_BEGIN = "    # BEGIN GENERATED COGNITIVE INSPECTION SCHEMAS"
_END = "    # END GENERATED COGNITIVE INSPECTION SCHEMAS"
_REFERENCE = "#/components/schemas/"


def _primitive_nullable_types(schema: Any) -> None:
    """Use OpenAPI 3.1 type unions for optional primitive fields.

    The pinned SDK generator otherwise propagates primitive nullability from
    an anyOf alternative into unrelated array item types in the same document.
    """
    if isinstance(schema, dict):
        options = schema.get("anyOf")
        if (
            isinstance(options, list)
            and len(options) == 2
            and options[1] == {"type": "null"}
            and isinstance(options[0].get("type"), str)
            and "enum" not in options[0]
            and "const" not in options[0]
        ):
            primitive = schema.pop("anyOf")[0]
            schema.update(primitive)
            schema["type"] = [primitive["type"], "null"]
        for value in schema.values():
            _primitive_nullable_types(value)
    elif isinstance(schema, list):
        for value in schema:
            _primitive_nullable_types(value)


def contract_document() -> dict[str, Any]:
    """Produce the schema component document shared by both service APIs."""
    _, schema = models_json_schema(
        [
            (model, "validation")
            for model in (
                BaselineRun,
                InspectionBrowsePage,
                InspectionPage,
                InspectionReadback,
                InspectionRecord,
                InspectionScopePage,
                InspectionVectorReadback,
            )
        ],
        ref_template=_REFERENCE + "{model}",
    )
    components = schema["$defs"]
    # Detail constructors supply their own literal kind. On the wire the
    # discriminator is always present, and generated one-of decoders need it.
    for component in components.values():
        _primitive_nullable_types(component)
        if "const" in component.get("properties", {}).get("kind", {}):
            required = component.setdefault("required", [])
            if "kind" not in required:
                required.insert(0, "kind")
    return {"components": {"schemas": components}}


def _referenced_names(value: Any) -> set[str]:
    if isinstance(value, dict):
        return set().union(*(_referenced_names(part) for part in value.values()))
    if isinstance(value, list):
        return set().union(*(_referenced_names(part) for part in value))
    if isinstance(value, str) and value.startswith(_REFERENCE):
        return {value.removeprefix(_REFERENCE)}
    return set()


def service_components(service: str) -> dict[str, Any]:
    """Select the shared components needed by each service and its SDK."""
    components = contract_document()["components"]["schemas"]
    names = {"InspectionPage", "InspectionRecord"}
    if service == "sophia":
        names.update(
            {
                "InspectionReadback",
                "InspectionScopePage",
                "BaselineRun",
                "InspectionBrowsePage",
                "InspectionVectorReadback",
            }
        )
    elif service != "hermes":
        raise ValueError(f"unsupported inspection service: {service}")

    pending = set(names)
    while pending:
        name = pending.pop()
        dependencies = _referenced_names(components[name]) - names
        pending.update(dependencies)
        names.update(dependencies)
    return {name: components[name] for name in sorted(names)}


def render_service_contract(path: Path, service: str) -> None:
    """Replace only the generated component block, preserving hand-written YAML."""
    text = path.read_text(encoding="utf-8")
    if _BEGIN in text:
        base, block = text.split(_BEGIN, 1)
        if not block.rstrip().endswith(_END):
            raise ValueError(f"generated schema block must end {path.name}")
        text = base
    definitions = service_components(service)
    existing = yaml.safe_load(text)["components"]["schemas"]
    if definitions.keys() & existing.keys():
        raise ValueError(f"inspection schemas collide with existing {path.name}")
    # Inline copies work reliably with generators that duplicate schemas reached
    # through external references. The shared generated document remains available
    # for inspecting recorded runs independently of service APIs.
    block = indent(yaml.safe_dump(definitions, sort_keys=False), "    ")
    path.write_text(f"{text.rstrip()}\n\n{_BEGIN}\n{block}{_END}\n", encoding="utf-8")


if __name__ == "__main__":
    contracts = Path(__file__).resolve().parent.parent / "contracts"
    target = contracts / "schemas" / "cognitive-inspection.yaml"
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        "# Generated by scripts/render_cognitive_inspection_schema.py.\n"
        + yaml.safe_dump(contract_document(), sort_keys=False),
        encoding="utf-8",
    )
    for service in ("sophia", "hermes"):
        render_service_contract(contracts / f"{service}.openapi.yaml", service)
