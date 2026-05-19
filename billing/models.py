from django.db import models


class Invoice(models.Model):
    class InvoiceType(models.TextChoices):
        GST = 'gst', 'GST Invoice'
        MANUAL = 'manual', 'Manual Invoice'

    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        ISSUED = 'issued', 'Issued'
        PARTIALLY_PAID = 'partially_paid', 'Partially Paid'
        PAID = 'paid', 'Paid'

    company = models.ForeignKey('organization.Company', on_delete=models.CASCADE, related_name='invoices')
    client = models.ForeignKey('organization.Client', on_delete=models.CASCADE, related_name='invoices')
    site = models.ForeignKey('organization.Site', on_delete=models.CASCADE, related_name='invoices')
    invoice_number = models.CharField(max_length=50, unique=True)
    invoice_date = models.DateField()
    bill_period_start = models.DateField()
    bill_period_end = models.DateField()
    invoice_type = models.CharField(max_length=20, choices=InvoiceType.choices, default=InvoiceType.GST)
    buyer_order_number = models.CharField(max_length=100, blank=True)
    taxable_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=9)
    sgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=9)
    igst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    round_off = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_in_words = models.CharField(max_length=255, blank=True)
    remarks = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['invoice_number']

    def __str__(self):
        return self.invoice_number


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='lines')
    description = models.CharField(max_length=255)
    hsn_code = models.CharField(max_length=20, blank=True)
    number_of_persons = models.PositiveIntegerField(default=0)
    rate_per_month = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    duty_days = models.PositiveIntegerField(default=0)
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        return self.description


class PaymentReceipt(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='receipts')
    received_date = models.DateField()
    amount_received = models.DecimalField(max_digits=12, decimal_places=2)
    bank_name = models.CharField(max_length=255, blank=True)
    remarks = models.CharField(max_length=255, blank=True)
    gst_tds = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    it_tds = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    other_deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ['-received_date']

    def __str__(self):
        return f'{self.invoice.invoice_number} - {self.amount_received}'
