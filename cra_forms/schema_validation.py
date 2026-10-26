"""Shared validation for machine-readable public pipeline contracts."""

from __future__ import annotations

from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker


def _cra_contract_format_checker() -> FormatChecker:
    """Return a checker that validates HTTP(S) URIs without optional extras."""
    checker = FormatChecker()

    def valid_uri(value: object) -> bool:
        if not isinstance(value, str):
            return True  # JSON Schema's type check reports non-strings.
        if any(character.isspace() for character in value):
            return False
        try:
            parsed = urlsplit(value)
            parsed.port  # Force validation of malformed ports and IPv6 authorities.
        except ValueError:
            return False
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname)

    # jsonschema's optional RFC 3987 dependency is not installed by this project.
    # These public contracts use `uri` exclusively for official web provenance.
    checker.checkers["uri"] = (valid_uri, ())
    return checker


def validate_contract(schema: dict, instance: object) -> None:
    """Validate both the schema and one output/request against it."""
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(
        schema, format_checker=_cra_contract_format_checker(),
    ).validate(instance)
