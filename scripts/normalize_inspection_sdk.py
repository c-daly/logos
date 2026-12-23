"""Correct two serialization gaps in generated closed inspection models.

OpenAPI Generator 7.17.0 leaves Python datetimes in to_dict() and spreads
TypeScript wire/model properties together despite additionalProperties: false.
Keep this correction deterministic and limited to the closed inspection schemas.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "contracts/schemas/cognitive-inspection.yaml"


def normalize() -> None:
    names = re.findall(
        r"^    ([A-Z][A-Za-z0-9]*):\n      additionalProperties: false$",
        SCHEMA.read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )
    if "InspectionRecord" not in names:
        raise RuntimeError("closed inspection schema definitions are missing")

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


if __name__ == "__main__":
    normalize()
