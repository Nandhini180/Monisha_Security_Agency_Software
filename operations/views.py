import json
from decimal import Decimal

from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, View

from employees.models import Employee
from organization.display import site_display_name, unique_site_ids
from organization.models import FieldOfficer, Site

from .forms import AdvanceForm, ExpenseForm
from .models import Advance, Expense, UniformIssue, UniformPurchase


class AdvanceListView(LoginRequiredMixin, ListView):
    model = Advance
    template_name = 'operations/advance_list.html'
    context_object_name = 'advances'


class AdvanceCreateView(LoginRequiredMixin, CreateView):
    model = Advance
    form_class = AdvanceForm
    template_name = 'shared/form.html'
    success_url = reverse_lazy('advance-list')


class AdvanceUpdateView(LoginRequiredMixin, UpdateView):
    model = Advance
    form_class = AdvanceForm
    template_name = 'shared/form.html'
    success_url = reverse_lazy('advance-list')


class AdvanceDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        advance = get_object_or_404(Advance, pk=pk)
        advance.delete()
        messages.success(request, 'Advance deleted successfully.')
        return redirect('advance-list')


class ExpenseListView(LoginRequiredMixin, ListView):
    model = Expense
    template_name = 'operations/expense_list.html'
    context_object_name = 'expenses'


class ExpenseCreateView(LoginRequiredMixin, CreateView):
    model = Expense
    form_class = ExpenseForm
    template_name = 'shared/form.html'
    success_url = reverse_lazy('expense-list')


class ExpenseDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        expense = get_object_or_404(Expense, pk=pk)
        expense.delete()
        messages.success(request, 'Expense deleted successfully.')
        return redirect('expense-list')


class UniformIssueListView(LoginRequiredMixin, ListView):
    model = UniformIssue
    template_name = 'operations/uniform_list.html'
    context_object_name = 'uniform_issues'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['uniform_employees'] = [
            {
                'id': employee.pk,
                'name': employee.full_name,
                'site': str(employee.site) if employee.site_id else '',
                'field_officer': str(employee.field_officer) if employee.field_officer_id else '',
            }
            for employee in Employee.objects.select_related('site', 'field_officer')
        ]
        site_queryset = Site.objects.select_related('company', 'client').order_by('company__code', 'name', 'pk')
        context['uniform_sites'] = [
            {'id': site.pk, 'name': site_display_name(site)}
            for site in Site.objects.filter(pk__in=unique_site_ids(site_queryset)).select_related('company', 'client')
        ]
        context['uniform_field_officers'] = [
            {'id': field_officer.pk, 'name': field_officer.name}
            for field_officer in FieldOfficer.objects.all()
        ]
        return context


class UniformIssueDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        issue = get_object_or_404(UniformIssue, pk=pk)
        issue.delete()
        messages.success(request, 'Uniform issue deleted successfully.')
        return redirect('uniform-list')


class UniformLedgerSaveView(LoginRequiredMixin, View):
    item_labels = {
        'shirt': 'Shirt',
        'pant': 'Pant',
        'lynard': 'Lynard',
        'cap': 'Cap',
        'asoCap': 'ASO Cap',
        'flap': 'Flap',
        'belt': 'Belt',
        'shoe': 'Shoe',
        'socks': 'Socks',
        'hkCoat': 'HK Coat',
        'chudidhar': 'Chudidhar',
        'safari': 'Safari',
    }

    def post(self, request, *args, **kwargs):
        try:
            payload = json.loads(request.body.decode('utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({'ok': False, 'error': 'Invalid ledger data.'}, status=400)

        UniformPurchase.objects.filter(item_name__startswith='Ledger: ').delete()
        UniformIssue.objects.filter(item_name__startswith='Ledger Purchase: ').delete()
        UniformIssue.objects.filter(item_name__startswith='Ledger Dispatch: ').delete()

        purchases = self.save_purchase_rows(payload.get('purchase') or {})
        issues = self.save_issue_rows(payload.get('purchase') or {}, is_dispatch=False)
        issues += self.save_issue_rows(payload.get('dispatch') or {}, is_dispatch=True)

        return JsonResponse({'ok': True, 'purchases': purchases, 'issues': issues})

    def save_purchase_rows(self, ledger):
        rates = ledger.get('rates') or {}
        rows = ledger.get('rows') or []
        created = 0
        for row in rows:
            site = self.get_site(row)
            date = row.get('date')
            if not site or not date:
                continue
            quantities = row.get('quantities') or {}
            for key, label in self.item_labels.items():
                quantity = self.to_int(quantities.get(key))
                if quantity <= 0:
                    continue
                rate = self.to_decimal(rates.get(key))
                UniformPurchase.objects.create(
                    site=site,
                    purchase_date=date,
                    item_name=f'Ledger: {label}',
                    quantity=quantity,
                    amount=rate * quantity,
                )
                created += 1
        return created

    def save_issue_rows(self, ledger, is_dispatch):
        rates = ledger.get('rates') or {}
        rows = ledger.get('rows') or []
        created = 0
        prefix = 'Ledger Dispatch:' if is_dispatch else 'Ledger Purchase:'
        for row in rows:
            employee = self.get_employee(row)
            site = self.get_site(row) or (employee.site if employee else None)
            date = row.get('date')
            if not employee or not site or not date:
                continue
            quantities = row.get('quantities') or {}
            for key, label in self.item_labels.items():
                quantity = self.to_int(quantities.get(key))
                if quantity <= 0:
                    continue
                amount = self.to_decimal(rates.get(key)) * quantity
                UniformIssue.objects.create(
                    employee=employee,
                    site=site,
                    issue_date=date,
                    item_name=f'{prefix} {label}',
                    issue_amount=Decimal('0') if is_dispatch else amount,
                    recovered_amount=amount if is_dispatch else Decimal('0'),
                )
                created += 1
        return created

    def get_employee(self, row):
        employee_id = row.get('employeeId')
        if employee_id:
            employee = Employee.objects.filter(pk=employee_id).first()
            if employee:
                return employee
        value = row.get('employee')
        if not value:
            return None
        by_code = Employee.objects.filter(employee_code=value).first()
        if by_code:
            return by_code
        value = value.strip().lower()
        for employee in Employee.objects.all():
            if employee.full_name.strip().lower() == value:
                return employee
        return None

    def get_site(self, row):
        site_id = row.get('siteId')
        if site_id:
            site = Site.objects.filter(pk=site_id).first()
            if site:
                return site
        value = row.get('site')
        if not value:
            return None
        site = Site.objects.filter(name__iexact=value).first() or Site.objects.filter(client__name__iexact=value).first()
        if site:
            return site
        value = value.strip().lower()
        for site in Site.objects.select_related('client'):
            if str(site).strip().lower() == value:
                return site
        return None

    def to_int(self, value):
        try:
            return int(Decimal(str(value or '0')))
        except Exception:
            return 0

    def to_decimal(self, value):
        try:
            return Decimal(str(value or '0'))
        except Exception:
            return Decimal('0')
