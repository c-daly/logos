"""Render conversation message schema components from Foundry wire models."""

from pathlib import Path
from textwrap import indent
from typing import Any, cast

import yaml
from pydantic.json_schema import models_json_schema

from logos_events.language import ConversationMessagePage, ConversationUtterance

_BEGIN = "    # BEGIN GENERATED CONVERSATION SCHEMAS"
_END = "    # END GENERATED CONVERSATION SCHEMAS"
_INSPECTION = "    # BEGIN GENERATED COGNITIVE INSPECTION SCHEMAS"


def conversation_components() -> dict[str, Any]:
    _, schema = models_json_schema(
        [
            (ConversationUtterance, "validation"),
            (ConversationMessagePage, "validation"),
        ],
        ref_template="#/components/schemas/{model}",
    )
    return cast(dict[str, Any], schema["$defs"])


def render_conversation_contract(path: Path) -> None:
    """Replace only the generated conversation block in a service specification."""
    text = path.read_text(encoding="utf-8")
    if _BEGIN in text:
        before, prior = text.split(_BEGIN, 1)
        _, after = prior.split(_END, 1)
        text = before.rstrip() + "\n\n" + after.lstrip("\n")
    # Sophia's generated inspection block must stay last for its own renderer.
    before, marker, after = text.partition(_INSPECTION)
    components = conversation_components()
    existing = yaml.safe_load(text)["components"]["schemas"]
    if components.keys() & existing.keys():
        raise ValueError(f"conversation schemas collide with existing {path.name}")
    block = indent(yaml.safe_dump(components, sort_keys=False), "    ")
    rendered = f"{before.rstrip()}\n\n{_BEGIN}\n{block}{_END}\n"
    if marker:
        rendered += f"\n{marker}{after}"
    path.write_text(rendered, encoding="utf-8")


if __name__ == "__main__":
    contracts = Path(__file__).resolve().parent.parent / "contracts"
    for service in ("sophia", "apollo"):
        render_conversation_contract(contracts / f"{service}.openapi.yaml")
