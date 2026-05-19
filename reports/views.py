from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils.dateparse import parse_date
from django.views.generic import TemplateView, View

from attendance.models import AttendanceMonth
from billing.models import Invoice
from employees.models import Employee
from employees.document_storage import get_employee_photo_url, store_employee_photo
from organization.models import Site
from payroll.models import PayrollCycle, PayrollLine
from reports.application_forms import (
    application_template_config,
    company_has_application_template,
    employee_application_reference,
    generate_employee_application_form,
)
from reports.id_cards import generate_employee_id_card_pdf, id_card_defaults, id_card_payload
from reports.services import csv_response, render_html_document


class HomeRedirectView(View):
    def get(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('dashboard')
        return redirect('login')


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'reports/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['employee_count'] = Employee.objects.count()
        context['active_employee_count'] = Employee.objects.filter(status=Employee.Status.ACTIVE).count()
        context['client_invoice_total'] = Invoice.objects.aggregate(total=Sum('total_amount'))['total'] or 0
        context['open_payroll_cycles'] = PayrollCycle.objects.exclude(status=PayrollCycle.Status.EXPORTED).count()
        context['attendance_batches'] = AttendanceMonth.objects.count()
        context['site_coverage'] = Employee.objects.values('site__name').annotate(total=Count('id')).order_by('-total')[:5]
        return context


class EmployeeApplicationFormView(LoginRequiredMixin, View):
    def get(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        if not company_has_application_template(employee.company):
            return render_html_document(
                'reports/application_form.html',
                {
                    'employee': employee,
                    'application_company': application_template_config(employee.company),
                    'application_reference': employee_application_reference(employee),
                },
                f'application-form-{employee.employee_code}.html',
            )

        if request.GET.get('download') != '1':
            response = render(
                request,
                'reports/application_form.html',
                {
                    'employee': employee,
                    'editable_template': True,
                    'application_company': application_template_config(employee.company),
                    'application_reference': employee_application_reference(employee),
                },
            )
            response['Content-Disposition'] = f'inline; filename="application-form-{employee.employee_code}.html"'
            return response

        pdf_bytes = generate_employee_application_form(employee, save=True)
        response = HttpResponse(pdf_bytes, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{employee.employee_code.lower()}-application-form.pdf"'
        return response

    def post(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        if not company_has_application_template(employee.company):
            return redirect('employee-update', pk=employee.pk)

        full_name = request.POST.get('full_name', '').strip()
        if full_name:
            employee.first_name, employee.last_name = _split_full_name(full_name)
        employee.father_or_husband_name = request.POST.get('father_or_husband_name', '').strip()
        employee.qualification = request.POST.get('qualification', '').strip()
        employee.current_address = request.POST.get('address', '').strip()
        employee.nominee_name = request.POST.get('nominee_name', '').strip()
        employee.experience = request.POST.get('experience', '').strip()
        employee.contact_number = request.POST.get('contact_number', '').strip()
        employee.emergency_number = request.POST.get('emergency_number', '').strip()

        date_of_joining = parse_date(request.POST.get('date_of_joining') or '')
        if date_of_joining:
            employee.date_of_joining = date_of_joining

        photo = request.FILES.get('photo')
        if photo:
            employee.photo = photo

        employee.save()
        messages.success(request, 'Application form details updated.')
        return redirect('employee-application-form', pk=employee.pk)


def _split_full_name(full_name):
    parts = full_name.split(None, 1)
    if len(parts) == 1:
        return parts[0], ''
    return parts[0], parts[1]


class EmployeeIdCardView(LoginRequiredMixin, View):
    def get(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        source = request.GET.copy()
        if 'template_key' not in source:
            source['template_key'] = id_card_defaults(employee)['template_key']
        payload = id_card_payload(employee, source)
        if request.GET.get('download') == '1':
            pdf_bytes = generate_employee_id_card_pdf(employee, payload)
            response = HttpResponse(pdf_bytes, content_type='application/pdf')
            response['Content-Disposition'] = f'attachment; filename="{employee.employee_code.lower()}-id-card.pdf"'
            return response
        return render(
            request,
            'reports/id_cards/id_card.html',
            {
                'employee': employee,
                'card': payload,
                'defaults': id_card_defaults(employee),
                'photo_url': get_employee_photo_url(employee),
            },
        )

    def post(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        full_name = request.POST.get('full_name', '').strip()
        if full_name:
            employee.first_name, employee.last_name = _split_full_name(full_name)
        employee.designation = request.POST.get('designation', '').strip()
        employee.contact_number = request.POST.get('contact_number', '').strip()
        employee.emergency_number = request.POST.get('emergency_number', '').strip()
        employee.current_address = request.POST.get('residence_address', '').strip()

        employee_code = request.POST.get('employee_code', '').strip()
        if employee_code and employee_code != employee.employee_code:
            if Employee.objects.exclude(pk=employee.pk).filter(employee_code=employee_code).exists():
                messages.error(request, 'Employee code already exists. ID card changes were not saved.')
                return redirect('employee-id-card', pk=employee.pk)
            employee.employee_code = employee_code

        date_of_birth = parse_date(request.POST.get('date_of_birth') or '')
        if date_of_birth:
            employee.date_of_birth = date_of_birth

        site_name = request.POST.get('site_name', '').strip()
        if site_name:
            site = Site.objects.filter(company=employee.company, name__iexact=site_name).first()
            if site:
                employee.site = site

        photo = request.FILES.get('photo')
        if photo:
            store_employee_photo(employee, photo)

        employee.save()
        messages.success(request, 'ID card employee details updated.')
        return redirect('employee-id-card', pk=employee.pk)


class PayrollLinePayslipView(LoginRequiredMixin, View):
    def get(self, request, pk):
        line = get_object_or_404(PayrollLine.objects.select_related('employee', 'payroll_cycle__site'), pk=pk)
        return render_html_document('reports/payslip.html', {'line': line}, f'payslip-{line.employee.employee_code}.html')


class PayrollStatementExportView(LoginRequiredMixin, View):
    def get(self, request, pk):
        cycle = get_object_or_404(PayrollCycle.objects.prefetch_related('lines__employee'), pk=pk)
        headers = ['Employee Code', 'Employee Name', 'Site', 'Working Days', 'Gross', 'PF', 'ESI', 'Net']
        rows = [
            [
                line.employee.employee_code,
                line.employee.full_name,
                cycle.site.name,
                line.working_days,
                line.gross_salary,
                line.pf_deduction,
                line.esi_deduction,
                line.net_salary,
            ]
            for line in cycle.lines.all()
        ]
        return csv_response(f'salary-statement-{cycle.pk}.csv', headers, rows)


class PfExportView(LoginRequiredMixin, View):
    def get(self, request, pk):
        cycle = get_object_or_404(PayrollCycle.objects.prefetch_related('lines__employee'), pk=pk)
        headers = ['UAN', 'Employee Name', 'Gross Salary', 'PF Deduction']
        rows = [[line.employee.pf_uan, line.employee.full_name, line.gross_salary, line.pf_deduction] for line in cycle.lines.all()]
        return csv_response(f'pf-export-{cycle.pk}.csv', headers, rows)


class EsiExportView(LoginRequiredMixin, View):
    def get(self, request, pk):
        cycle = get_object_or_404(PayrollCycle.objects.prefetch_related('lines__employee'), pk=pk)
        headers = ['ESI IP', 'Employee Name', 'Gross Salary', 'ESI Deduction']
        rows = [[line.employee.esi_ip, line.employee.full_name, line.gross_salary, line.esi_deduction] for line in cycle.lines.all()]
        return csv_response(f'esi-export-{cycle.pk}.csv', headers, rows)
