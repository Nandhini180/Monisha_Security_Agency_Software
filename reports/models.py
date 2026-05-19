from django.db import models


class GeneratedDocument(models.Model):
    class DocumentType(models.TextChoices):
        PAYSLIP = 'payslip', 'Payslip'
        ID_CARD = 'id_card', 'ID Card'
        APPLICATION_FORM = 'application_form', 'Application Form'
        SALARY_STATEMENT = 'salary_statement', 'Salary Statement'
        PF_EXPORT = 'pf_export', 'PF Excel'
        ESI_EXPORT = 'esi_export', 'ESI Excel'
        BANK_TRANSFER = 'bank_transfer', 'Bank Transfer'
        INVOICE = 'invoice', 'Invoice'

    document_type = models.CharField(max_length=30, choices=DocumentType.choices)
    reference = models.CharField(max_length=100)
    file = models.FileField(upload_to='generated_documents/', blank=True)
    generated_at = models.DateTimeField(auto_now_add=True)
    generated_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ['-generated_at']

    def __str__(self):
        return f'{self.get_document_type_display()} - {self.reference}'
