from django import forms

from .models import Invoice


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = [
            'company',
            'client',
            'site',
            'invoice_number',
            'invoice_date',
            'bill_period_start',
            'bill_period_end',
            'invoice_type',
            'buyer_order_number',
            'taxable_amount',
            'cgst_rate',
            'sgst_rate',
            'igst_rate',
            'round_off',
            'total_amount',
            'amount_in_words',
            'remarks',
            'status',
        ]
