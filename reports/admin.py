from django.contrib import admin

from .models import GeneratedDocument


@admin.register(GeneratedDocument)
class GeneratedDocumentAdmin(admin.ModelAdmin):
    list_display = ('document_type', 'reference', 'generated_at', 'generated_by')
    list_filter = ('document_type',)
