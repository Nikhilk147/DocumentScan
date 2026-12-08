"""
Scan processing.  Right now this is a STUB: it fills every field with a placeholder value so the
whole flow (upload -> job -> result) can be seen end to end.  The real pipeline
(preprocess -> OCR/model -> validate) will replace `run_stub_extraction` later.
"""
import json

from django.db import transaction
from django.utils import timezone

from schemas_app.builders import sql_insert
from schemas_app.models import SchemaField

from .models import ExtractionResult, FieldValue, ScanJob


def stub_value(field: SchemaField):
    label = field.label or field.key.replace("_", " ")
    if field.data_type == SchemaField.DataType.DATE:
        return "2024-01"
    if field.data_type == SchemaField.DataType.NUMBER:
        return 123
    if field.data_type == SchemaField.DataType.ENUM:
        return field.enum_values[0] if field.enum_values else "option"
    if field.data_type == SchemaField.DataType.LIST:
        return [f"{label} 1", f"{label} 2"]
    return f"Sample {label}"


@transaction.atomic
def run_stub_extraction(job: ScanJob) -> ScanJob:
    job.started_at = timezone.now()
    schema = job.schema
    fields = list(schema.fields.all())
    values = {f.key: stub_value(f) for f in fields}
    result = ExtractionResult.objects.create(
        job=job,
        raw_output=values,
        final_output=values,
        generated_query=sql_insert(schema, values) if schema.output_format == "sql" else "",
        latency_ms=0,
    )
    for f in fields:
        v = values[f.key]
        FieldValue.objects.create(result=result, field=f, value=v if isinstance(v, str) else json.dumps(v))
    job.status = ScanJob.Status.COMPLETED
    job.model_used = "stub"
    job.finished_at = timezone.now()
    job.save()
    return job
