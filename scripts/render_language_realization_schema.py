"""Render Hermes realization components from Foundry language wire models.

Run from the repository root: python -m scripts.render_language_realization_schema
"""

from pathlib import Path
from textwrap import indent
from typing import Any, cast

import yaml
from pydantic.json_schema import models_json_schema

from logos_events.language import LanguageRealization, LanguageRealizationRequest

_BEGIN = "    # BEGIN GENERATED LANGUAGE REALIZATION SCHEMAS"
_END = "    # END GENERATED LANGUAGE REALIZATION SCHEMAS"
_NEXT = "    # BEGIN GENERATED COGNITIVE INSPECTION SCHEMAS"


def language_components() -> dict[str, Any]:
    """Return the selected meaning and rendered text API schema components."""
    _, schema = models_json_schema(
        [
            (LanguageRealizationRequest, "validation"),
            (LanguageRealization, "validation"),
        ],
        ref_template="#/components/schemas/{model}",
    )
    return cast(dict[str, Any], schema["$defs"])


def render_hermes_contract(path: Path) -> None:
    """Replace only the generated language block in the Hermes specification."""
    text = path.read_text(encoding="utf-8")
    if _BEGIN in text:
        before, prior = text.split(_BEGIN, 1)
        _, after = prior.split(_END, 1)
        text = before.rstrip() + "\n\n" + after.lstrip("\n")
    before, after = text.split(_NEXT, 1)
    components = language_components()
    existing = yaml.safe_load(text)["components"]["schemas"]
    if components.keys() & existing.keys():
        raise ValueError("language schemas collide with existing Hermes schemas")
    block = indent(yaml.safe_dump(components, sort_keys=False), "    ")
    path.write_text(
        f"{before.rstrip()}\n\n{_BEGIN}\n{block}{_END}\n\n{_NEXT}{after}",
        encoding="utf-8",
    )


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    render_hermes_contract(root / "contracts/hermes.openapi.yaml")
