from django.db import models

import uuid




class Schema(models.Model):
    """A reusable extraction definition (the 'request' in the Postman analogy)."""

    class OutputFormat(models.TextChoices):
        JSON = "json", "JSON"
        SQL = "sql", "SQL insert"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="schemas")
    name = models.CharField(max_length=200)
    version = models.PositiveIntegerField(default=1)
    output_format = models.CharField(max_length=10, choices=OutputFormat.choices, default=OutputFormat.JSON)
    target_table = models.CharField(max_length=100, blank=True, help_text="Used when output format is SQL")
    doc_description = models.TextField(blank=True, help_text="Document background, purpose, layout hints for the prompt")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("project", "name", "version")]
        ordering = ["name", "-version"]

    def __str__(self):
        return f"{self.name} v{self.version}"


class SchemaField(models.Model):
    class DataType(models.TextChoices):
        STRING = "string", "String"
        DATE = "date", "Date"
        NUMBER = "number", "Number"
        ENUM = "enum", "Enum"
        LIST = "list", "List"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schema = models.ForeignKey(Schema, on_delete=models.CASCADE, related_name="fields")
    key = models.SlugField(max_length=100, help_text="Output key, e.g. holder_name")
    label = models.CharField(max_length=200, blank=True)
    data_type = models.CharField(max_length=10, choices=DataType.choices, default=DataType.STRING)
    required = models.BooleanField(default=False)
    regex_rule = models.CharField(max_length=300, blank=True)
    enum_values = models.JSONField(default=list, blank=True)
    description = models.TextField(blank=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("schema", "key")]
        ordering = ["position", "key"]

    def __str__(self):
        return f"{self.schema.name}.{self.key}"


class SchemaExample(models.Model):
    """Few-shot demonstration: sample image + expected output (in-context learning)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schema = models.ForeignKey(Schema, on_delete=models.CASCADE, related_name="examples")
    image = models.FileField(upload_to="examples/", blank=True)
    expected_output = models.JSONField(default=dict)

    def __str__(self):
        return f"Example for {self.schema}"

