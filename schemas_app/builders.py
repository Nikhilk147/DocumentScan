"""
Turns a stored Schema (field definitions) into:
  - a dynamic Pydantic model (used later to validate extraction output)
  - JSON template, JSON Schema, and SQL insert template (shown to users now)
No AI / OCR here.
"""
import re
from typing import Any, Literal, Optional

from pydantic import Field, create_model

from .models import Schema, SchemaField

DATE_PATTERN = r"^\d{4}-\d{2}(-\d{2})?$"  # year-month or full date


def _field_definition(f: SchemaField):
    kind = f.data_type
    kwargs: dict[str, Any] = {"description": f.description or f.label or f.key}
    if kind == SchemaField.DataType.NUMBER:
        py_type: Any = float
    elif kind == SchemaField.DataType.LIST:
        py_type = list[str]
    elif kind == SchemaField.DataType.ENUM and f.enum_values:
        py_type = Literal[tuple(f.enum_values)]  # type: ignore[valid-type]
    else:
        py_type = str
        if kind == SchemaField.DataType.DATE:
            kwargs["pattern"] = DATE_PATTERN
        elif f.regex_rule:
            kwargs["pattern"] = f.regex_rule
    if f.required:
        return (py_type, Field(..., **kwargs))
    return (Optional[py_type], Field(None, **kwargs))


def build_model(schema: Schema):
    defs = {f.key: _field_definition(f) for f in schema.fields.all()}
    return create_model(f"Schema_{schema.pk.hex[:8]}", **defs)


def json_template(schema: Schema) -> dict:
    sample = {
        SchemaField.DataType.STRING: "<text>",
        SchemaField.DataType.DATE: "2024-01",
        SchemaField.DataType.NUMBER: 0,
        SchemaField.DataType.LIST: ["<item>"],
    }
    out = {}
    for f in schema.fields.all():
        if f.data_type == SchemaField.DataType.ENUM:
            out[f.key] = f.enum_values[0] if f.enum_values else "<option>"
        else:
            out[f.key] = sample.get(f.data_type, "<text>")
    return out


def sql_template(schema: Schema) -> str:
    cols = [f.key for f in schema.fields.all()]
    if not cols:
        return ""
    table = re.sub(r"[^A-Za-z0-9_]", "", schema.target_table) or "your_table"
    return f"INSERT INTO {table} ({', '.join(cols)})\nVALUES ({', '.join(':' + c for c in cols)});"


def preview(schema: Schema) -> dict:
    return {
        "json_template": json_template(schema),
        "output_schema": build_model(schema).model_json_schema(),
        "sql_template": sql_template(schema),
    }


def _sql_literal(value) -> str:
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        value = "; ".join(str(v) for v in value)
    return "'" + str(value).replace("'", "''") + "'"


def sql_insert(schema: Schema, values: dict) -> str:
    """A ready-to-run INSERT with the extracted values filled in."""
    cols = [f.key for f in schema.fields.all() if f.key in values]
    if not cols:
        return ""
    table = re.sub(r"[^A-Za-z0-9_]", "", schema.target_table) or "your_table"
    return f"INSERT INTO {table} ({', '.join(cols)})\nVALUES ({', '.join(_sql_literal(values[c]) for c in cols)});"
