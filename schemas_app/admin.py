from django.contrib import admin


from .models import Schema, SchemaExample, SchemaField


class SchemaFieldInline(admin.TabularInline):
    model = SchemaField
    extra = 1
    fields = ("position", "key", "label", "data_type", "required", "regex_rule", "enum_values", "description")


class SchemaExampleInline(admin.StackedInline):
    model = SchemaExample
    extra = 0


@admin.register(Schema)
class SchemaAdmin(admin.ModelAdmin):
    list_display = ("name", "version", "project", "output_format", "is_active", "created_at")
    list_filter = ("output_format", "is_active", "project")
    search_fields = ("name", "project__name")
    inlines = [SchemaFieldInline, SchemaExampleInline]
