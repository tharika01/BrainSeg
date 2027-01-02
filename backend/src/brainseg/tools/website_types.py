"""Write the website's TypeScript types from the API, so the two can't disagree."""

import logging
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from brainseg.api.main import app

log = logging.getLogger(__name__)

FILE = Path(__file__).parents[4] / "frontend/src/api/types.ts"
HEADING = "// Written by `make api-types` from the API. Don't change it by hand.\n"
SIMPLE = {
    "string": "string",
    "integer": "number",
    "number": "number",
    "boolean": "boolean",
    "null": "null",
}
# FastAPI's own error shapes, which our API never sends.
UNUSED = {"HTTPValidationError", "ValidationError"}


def types_as_text() -> str:
    """Return the whole file."""
    schemas = app.openapi()["components"]["schemas"]
    written = (_declare(name, schema) for name, schema in schemas.items() if name not in UNUSED)
    return "\n".join([HEADING, *written])


def _declare(name: str, schema: Mapping[str, Any]) -> str:
    if "properties" not in schema:
        return f"export type {name} = {_type_of(schema)}\n"
    return "\n".join([f"export interface {name} {{", *_fields(schema), "}", ""])


def _fields(schema: Mapping[str, Any]) -> Iterator[str]:
    for name, field in schema["properties"].items():
        mark = "" if name in schema.get("required", []) else "?"
        yield f"  {name}{mark}: {_type_of(field)}"


def _type_of(schema: Mapping[str, Any]) -> str:
    match schema:
        case {"$ref": str(path)}:
            written = path.rsplit("/", 1)[-1]
        case {"enum": [*values]}:
            written = " | ".join(f"'{value}'" for value in values)
        case {"anyOf": [*options]}:
            written = " | ".join(_type_of(option) for option in options)
        case {"type": "array", "items": items}:
            written = f"Array<{_type_of(items)}>"
        case _:
            written = SIMPLE[schema["type"]]
    return written


def main() -> int:
    """Save the types where the website reads them."""
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(types_as_text())
    log.info("Wrote %s", FILE.name)
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main())
