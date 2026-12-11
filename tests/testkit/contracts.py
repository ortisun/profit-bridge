"""Load the contract (``contracts/profit_bridge/`` at the repository root) and validate against it.

Only test code reads the contract like this; the service never depends on the
path, so the installed package runs without the contract files beside it.
"""

from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts" / "profit_bridge"
OPENAPI_PATH = CONTRACTS_DIR / "openapi.yaml"

_OPENAPI_RESOURCE_URI = "urn:profit-bridge-openapi"


def load_openapi() -> dict[str, Any]:
    with OPENAPI_PATH.open(encoding="utf-8") as stream:
        document: dict[str, Any] = yaml.safe_load(stream)
    return document


def openapi_schema_validator(document: dict[str, Any], schema_name: str) -> Draft202012Validator:
    """A validator for one component schema; the in-memory ``$id`` lets its ``$ref``s resolve."""
    addressable = {**document, "$id": _OPENAPI_RESOURCE_URI}
    resource = Resource.from_contents(addressable, default_specification=DRAFT202012)
    registry: Registry[Any] = resource @ Registry()  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
    ref = f"{_OPENAPI_RESOURCE_URI}#/components/schemas/{schema_name}"
    return Draft202012Validator({"$ref": ref}, registry=registry)


def assert_conforms(validator: Draft202012Validator, instance: object) -> None:
    """Raise ``jsonschema.ValidationError`` if ``instance`` does not conform."""
    validator.validate(instance)  # pyright: ignore[reportUnknownMemberType]
