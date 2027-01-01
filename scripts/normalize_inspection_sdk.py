"""Preserve the wire contracts in generated SDK models.

OpenAPI Generator 7.17.0 leaves Python datetimes in to_dict() and spreads
TypeScript wire/model properties together despite additionalProperties: false.
It also uses re.match for unanchored JSON Schema patterns. Apply deterministic
corrections to the inspection, conversation, realization and snapshot models.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "contracts/schemas/cognitive-inspection.yaml"
HERMES_SPEC = ROOT / "contracts/hermes.openapi.yaml"
SOPHIA_SPEC = ROOT / "contracts/sophia.openapi.yaml"
LANGUAGE_BEGIN = "    # BEGIN GENERATED LANGUAGE REALIZATION SCHEMAS"
LANGUAGE_END = "    # END GENERATED LANGUAGE REALIZATION SCHEMAS"
CONVERSATION_BEGIN = "    # BEGIN GENERATED CONVERSATION SCHEMAS"
CONVERSATION_END = "    # END GENERATED CONVERSATION SCHEMAS"


def normalize() -> None:
    names = re.findall(
        r"^    ([A-Z][A-Za-z0-9]*):\n      additionalProperties: false$",
        SCHEMA.read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    if "InspectionRecord" not in names:
        raise RuntimeError("closed inspection schema definitions are missing")
    language = HERMES_SPEC.read_text(encoding="utf-8").split(LANGUAGE_BEGIN, 1)[1]
    language = language.split(LANGUAGE_END, 1)[0]
    language_names = re.findall(
        r"^    ([A-Z][A-Za-z0-9]*):\n      additionalProperties: false$",
        language,
        flags=re.MULTILINE,
    )
    if "LanguageRealizationRequest" not in language_names:
        raise RuntimeError("closed language realization schema definitions are missing")
    names.extend(language_names)
    conversation = SOPHIA_SPEC.read_text(encoding="utf-8").split(CONVERSATION_BEGIN, 1)[
        1
    ]
    conversation = conversation.split(CONVERSATION_END, 1)[0]
    conversation_names = re.findall(
        r"^    ([A-Z][A-Za-z0-9]*):\n      additionalProperties: false$",
        conversation,
        flags=re.MULTILINE,
    )
    if "ConversationMessagePage" not in conversation_names:
        raise RuntimeError("closed conversation schema definitions are missing")
    names.extend(conversation_names)
    names.extend(["ForecastReport", "ForecastReview"])

    for service in ("sophia", "hermes"):
        python_dir = ROOT / f"sdk/python/{service}/logos_{service}_sdk/models"
        typescript_dir = ROOT / f"sdk-web/{service}/src/models"
        for name in names:
            snake_name = re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()
            python_file = python_dir / f"{snake_name}.py"
            if python_file.exists():
                text = python_file.read_text(encoding="utf-8")
                text = text.replace(
                    "        _dict = self.model_dump(\n            by_alias=True,",
                    '        _dict = self.model_dump(\n            mode="json",\n            by_alias=True,',
                )
                if 'mode="json"' not in text:
                    raise RuntimeError(f"unexpected model_dump template: {python_file}")
                text = text.replace(
                    r're.match(r"\S", value)', r're.search(r"\S", value)'
                )
                text = text.replace(
                    "        # puts key-value pairs in additional_properties in the top level\n"
                    "        if self.additional_properties is not None:\n"
                    "            for _key, _value in self.additional_properties.items():\n"
                    "                _dict[_key] = _value\n",
                    "",
                )
                python_file.write_text(text, encoding="utf-8")

            typescript_file = typescript_dir / f"{name}.ts"
            if typescript_file.exists():
                text = typescript_file.read_text(encoding="utf-8")
                text = re.sub(
                    r"^\s*\.\.\.(?:json|value),\n", "\n", text, flags=re.MULTILINE
                )
                text = re.sub(
                    r"^    \[key: string\]: any \| any;\n", "", text, flags=re.MULTILINE
                )
                typescript_file.write_text(text, encoding="utf-8")

    # Apollo uses the Python values from StateResponse.to_dict(). Serialize
    # timestamps only when that model is requested as JSON.
    snapshot = ROOT / "sdk/python/sophia/logos_sophia_sdk/models/state_response.py"
    text = snapshot.read_text(encoding="utf-8")
    original = "return json.dumps(self.to_dict())"
    corrected = "return self.model_dump_json(by_alias=True, exclude_none=True)"
    if original not in text and corrected not in text:
        raise RuntimeError(f"unexpected JSON serialization template: {snapshot}")
    snapshot.write_text(text.replace(original, corrected), encoding="utf-8")


if __name__ == "__main__":
    normalize()
