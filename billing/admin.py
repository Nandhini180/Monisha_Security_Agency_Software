from django.contrib import admin

from .models import Invoice, InvoiceLine, PaymentReceipt


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 1


class PaymentReceiptInline(admin.TabularInline):
    model = PaymentReceipt
    extra = 0


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'client', 'site', 'invoice_date', 'total_amount', 'status')
    list_filter = ('status', 'company', 'site')
    search_fields = ('invoice_number', 'client__name', 'site__name')
    inlines = [InvoiceLineInline, PaymentReceiptInline]


@admin.register(PaymentReceipt)
class PaymentReceiptAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'received_date', 'amount_received', 'bank_name')
