import re
from decimal import Decimal, InvalidOperation

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.generic import DetailView, ListView, TemplateView, UpdateView, View

from reports.services import render_html_document

from .models import Invoice, PaymentReceipt
from .forms import InvoiceForm
from organization.display import client_display_name, site_display_name, unique_site_ids
from organization.models import Client, Company, Site


class InvoiceListView(LoginRequiredMixin, ListView):
    model = Invoice
    template_name = 'billing/invoice_list.html'
    context_object_name = 'invoices'

    def get_queryset(self):
        return Invoice.objects.select_related('client').order_by('invoice_number')


class InvoiceDetailView(LoginRequiredMixin, DetailView):
    model = Invoice
    template_name = 'billing/invoice_detail.html'
    context_object_name = 'invoice'


class InvoiceUpdateView(LoginRequiredMixin, UpdateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = 'shared/form.html'
    success_url = reverse_lazy('invoice-list')


class InvoiceDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        invoice_number = invoice.invoice_number
        invoice.delete()
        messages.success(request, f'Invoice {invoice_number} deleted successfully.')
        return redirect('invoice-list')


class InvoiceCreateView(LoginRequiredMixin, TemplateView):
    template_name = 'billing/invoice_manual/generator.html'

    def _financial_year(self, date):
        start_year = date.year if date.month >= 4 else date.year - 1
        return f'{start_year}-{str(start_year + 1)[-2:]}'

    def _next_invoice_number(self, invoice_type, date):
        used_numbers = set()
        for invoice_number in Invoice.objects.filter(invoice_number__startswith='M').values_list('invoice_number', flat=True):
            match = re.fullmatch(r'M(\d{4})', invoice_number or '')
            if match:
                used_numbers.add(int(match.group(1)))
        next_number = 1
        while next_number in used_numbers:
            next_number += 1
        return f'M{next_number:04d}'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        companies = Company.objects.filter(is_active=True).order_by('name')
        clients = Client.objects.exclude(status='inactive').order_by('name')
        sites = Site.objects.exclude(status='inactive').select_related('company', 'client').order_by('company__code', 'name', 'pk')
        site_ids = unique_site_ids(sites)
        previous_invoices = (
            Invoice.objects.select_related('company', 'client', 'site')
            .prefetch_related('lines')
            .order_by('-invoice_date')[:20]
        )

        context['invoice_seed'] = {
            'today': today.isoformat(),
            'numbers': {
                'gst': self._next_invoice_number(Invoice.InvoiceType.GST, today),
                'manual': self._next_invoice_number(Invoice.InvoiceType.MANUAL, today),
            },
            'existingInvoiceNumbers': list(Invoice.objects.values_list('invoice_number', flat=True)),
            'companies': [
                {
                    'id': company.id,
                    'code': company.code,
                    'name': company.name,
                    'gstNumber': company.gst_number,
                    'panNumber': company.pan_number,
                    'address': company.billing_address or company.registered_address,
                }
                for company in companies
            ],
            'clients': [
                {
                    'id': client.id,
                    'companyId': client.company_id,
                    'name': client_display_name(client),
                    'gstNumber': client.gst_number,
                    'address': client.billing_address or client.address,
                }
                for client in clients
            ],
            'sites': [
                {
                    'id': site.id,
                    'companyId': site.company_id,
                    'clientId': site.client_id,
                    'name': site_display_name(site),
                    'address': site.address,
                    'invoiceType': site.invoice_type,
                }
                for site in Site.objects.filter(pk__in=site_ids).select_related('company', 'client')
            ],
            'previousInvoices': [
                {
                    'invoiceNumber': invoice.invoice_number,
                    'invoiceType': invoice.invoice_type,
                    'companyId': invoice.company_id,
                    'clientId': invoice.client_id,
                    'siteId': invoice.site_id,
                    'buyerOrderNumber': invoice.buyer_order_number,
                    'taxableAmount': str(invoice.taxable_amount),
                    'cgstRate': str(invoice.cgst_rate),
                    'sgstRate': str(invoice.sgst_rate),
                    'igstRate': str(invoice.igst_rate),
                    'roundOff': str(invoice.round_off),
                    'remarks': invoice.remarks,
                    'lines': [
                        {
                            'description': line.description,
                            'hsnCode': line.hsn_code,
                            'numberOfPersons': line.number_of_persons,
                            'ratePerMonth': str(line.rate_per_month),
                            'dutyDays': line.duty_days,
                            'amount': str(line.amount),
                        }
                        for line in invoice.lines.all()
                    ],
                }
                for invoice in previous_invoices
            ],
        }
        return context


class InvoicePrintView(LoginRequiredMixin, View):
    def get(self, request, pk):
        invoice = get_object_or_404(Invoice.objects.prefetch_related('lines', 'receipts'), pk=pk)
        return render_html_document('reports/invoice_print.html', {'invoice': invoice}, f'invoice-{invoice.invoice_number}.html')


class InvoiceReceiptUpdateView(LoginRequiredMixin, View):
    def post(self, request, pk):
        invoice = get_object_or_404(Invoice, pk=pk)
        amount = request.POST.get('amount', '').strip()
        received_date = request.POST.get('date', '').strip()
        bank_name = request.POST.get('bankName', '').strip()

        if not amount and not received_date and not bank_name:
            invoice.receipts.all().delete()
            return JsonResponse({'ok': True, 'deleted': True})

        try:
            amount_value = Decimal(amount or '0')
        except InvalidOperation:
            return JsonResponse({'ok': False, 'error': 'Enter a valid receipt amount.'}, status=400)

        date_value = parse_date(received_date) if received_date else timezone.localdate()
        if received_date and date_value is None:
            return JsonResponse({'ok': False, 'error': 'Select a valid receipt date.'}, status=400)

        receipt = invoice.receipts.order_by('pk').first()
        if receipt is None:
            receipt = PaymentReceipt(invoice=invoice)
        receipt.amount_received = amount_value
        receipt.received_date = date_value
        receipt.bank_name = bank_name
        receipt.save()
        return JsonResponse({
            'ok': True,
            'receipt': {
                'amount': str(receipt.amount_received),
                'date': receipt.received_date.isoformat(),
                'bankName': receipt.bank_name,
            },
        })


class OutstandingListView(LoginRequiredMixin, ListView):
    template_name = 'billing/outstanding_list.html'
    context_object_name = 'invoices'

    def get_queryset(self):
        money_field = DecimalField(max_digits=12, decimal_places=2)
        return (
            Invoice.objects.select_related('client')
            .filter(receipts__isnull=True)
            .annotate(received_total=Coalesce(Sum('receipts__amount_received'), Value(Decimal('0.00')), output_field=money_field))
            .annotate(outstanding_amount=F('total_amount') - F('received_total'))
            .order_by('invoice_number')
        )
