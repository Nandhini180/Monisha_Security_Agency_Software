import calendar
from datetime import date
from decimal import Decimal
from io import BytesIO

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import urlencode
from django.views.generic import DetailView, TemplateView, View
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill, Side, Border
from openpyxl.utils import get_column_letter

from attendance.models import AttendanceMonth, AttendanceRecord
from employees.models import Employee
from operations.models import Advance, UniformIssue
from organization.display import branch_display_name, site_display_name
from organization.models import Branch

from .forms import PayrollFilterForm, PayrollLineFormSet
from .models import PayrollCycle, PayrollLine


PAYROLL_LINE_CALCULATED_FIELDS = [
    'salary_rule',
    'fixed_basic_enabled',
    'fixed_da_enabled',
    'fixed_hra_enabled',
    'fixed_special_allowance_enabled',
    'fixed_conveyance_enabled',
    'fixed_ot_enabled',
    'fixed_pf_gross_enabled',
    'fixed_esi_gross_enabled',
    'fixed_basic',
    'fixed_da',
    'fixed_hra',
    'fixed_special_allowance',
    'fixed_conveyance',
    'fixed_ot',
    'fixed_pf_gross',
    'fixed_esi_gross',
    'working_days',
    'payable_days',
    'gross_salary',
    'basic',
    'da',
    'hra',
    'conveyance',
    'special_allowance',
    'overtime_amount',
    'earned_basic',
    'earned_da',
    'earned_hra',
    'earned_special_allowance',
    'earned_conveyance',
    'earned_ot',
    'earned_pf_gross',
    'earned_esi_gross',
    'advance_deduction',
    'uniform_deduction',
    'pf_deduction',
    'esi_deduction',
    'professional_tax',
    'late_deduction',
    'leave_deduction',
    'net_salary',
]


class PayrollSheetView(LoginRequiredMixin, TemplateView):
    template_name = 'payroll/payroll_list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = PayrollFilterForm(self.request.GET or None)
        context['filter_form'] = form
        context['formset'] = None
        context['salary_rows'] = []
        context['cycle'] = None
        context['month_days'] = 0

        if form.is_valid():
            cycle = self.get_cycle(form.cleaned_data['site'], form.cleaned_data['month'])
            lines = self.get_lines(
                cycle,
                employee=form.cleaned_data.get('employee'),
                field_officer=form.cleaned_data.get('field_officer'),
                branch=form.cleaned_data.get('branch'),
            )
            month_days = calendar.monthrange(cycle.month.year, cycle.month.month)[1]
            context['cycle'] = cycle
            context['formset'] = PayrollLineFormSet(queryset=lines)
            attendance_map = self.get_attendance_map(cycle)
            context['salary_rows'] = [
                self.build_row(form_item, line, month_days, attendance_map.get(line.employee_id))
                for form_item, line in zip(context['formset'].forms, lines)
            ]
            context['month_days'] = month_days
        return context

    def post(self, request, *args, **kwargs):
        form = PayrollFilterForm(request.GET or None)
        if not form.is_valid():
            messages.error(request, 'Select site and month before saving salary data.')
            return redirect('payroll-list')

        cycle = self.get_cycle(form.cleaned_data['site'], form.cleaned_data['month'])
        lines = self.get_lines(
            cycle,
            employee=form.cleaned_data.get('employee'),
            field_officer=form.cleaned_data.get('field_officer'),
            branch=form.cleaned_data.get('branch'),
        )
        formset = PayrollLineFormSet(request.POST, queryset=lines)
        month_days = calendar.monthrange(cycle.month.year, cycle.month.month)[1]

        if formset.is_valid():
            attendance_map = self.get_attendance_map(cycle)
            advance_map, uniform_map = self.get_deduction_maps(cycle)
            for salary_form in formset.forms:
                line = salary_form.save(commit=False)
                line.payroll_cycle = cycle
                line.apply_salary_rule_defaults(site=cycle.site)
                line.recalculate(
                    attendance_record=attendance_map.get(line.employee_id),
                    advance_balance=advance_map.get(line.employee_id, Decimal('0')),
                    uniform_balance=uniform_map.get(line.employee_id, Decimal('0')),
                )
                line.save()
            messages.success(request, 'Salary sheet saved and recalculated successfully.')
        else:
            messages.error(request, 'Please correct the salary entries and save again.')
            context = self.get_context_data()
            context['formset'] = formset
            attendance_map = self.get_attendance_map(cycle)
            context['salary_rows'] = [
                self.build_row(form_item, line, month_days, attendance_map.get(line.employee_id))
                for form_item, line in zip(formset.forms, lines)
            ]
            context['cycle'] = cycle
            context['month_days'] = month_days
            return self.render_to_response(context)

        query_params = {
            'company': form.cleaned_data['site'].company_id,
            'site': form.cleaned_data['site'].pk,
            'month': f'{cycle.month:%Y-%m}',
        }
        if form.cleaned_data.get('employee'):
            query_params['employee'] = form.cleaned_data['employee'].pk
        if form.cleaned_data.get('field_officer'):
            query_params['field_officer'] = form.cleaned_data['field_officer'].pk
        if form.cleaned_data.get('branch'):
            query_params['branch'] = form.cleaned_data['branch']
        return redirect(f"{reverse('payroll-list')}?{urlencode(query_params)}")

    def get_cycle(self, site, month):
        cycle, _ = PayrollCycle.objects.get_or_create(
            site=site,
            month=month,
            defaults={'company': site.company, 'prepared_by': self.request.user},
        )
        if cycle.company_id != site.company_id:
            cycle.company = site.company
            cycle.save(update_fields=['company'])
        return cycle

    def get_lines(self, cycle, employee=None, field_officer=None, branch=None):
        employees = self.get_payroll_employee_queryset(cycle.site).order_by('first_name', 'last_name')
        if employee:
            employees = employees.filter(pk=employee.pk)
        if field_officer:
            employees = employees.filter(field_officer=field_officer)
        if branch:
            employees = employees.filter(branch_id__in=self.branch_ids_for_label(branch))

        existing = {
            line.employee_id: line
            for line in PayrollLine.objects.filter(payroll_cycle=cycle, employee__in=employees).select_related('employee').order_by(
                'employee__first_name',
                'employee__last_name',
            )
        }
        to_create = []
        for employee_item in employees:
            if employee_item.pk not in existing:
                to_create.append(PayrollLine(payroll_cycle=cycle, employee=employee_item, deduct_pt=employee_item.professional_tax_applicable))
        if to_create:
            PayrollLine.objects.bulk_create(to_create)

        lines_queryset = PayrollLine.objects.filter(payroll_cycle=cycle, employee__in=employees).select_related(
            'employee',
            'employee__site',
            'employee__branch',
            'employee__field_officer',
        ).order_by('employee__first_name', 'employee__last_name')
        lines = list(lines_queryset)

        attendance_map = self.get_attendance_map(cycle)
        advance_map, uniform_map = self.get_deduction_maps(cycle)
        dirty_lines = []
        for line in lines:
            original_values = self.line_calculated_values(line)
            line.apply_salary_rule_defaults(site=cycle.site)
            line.recalculate(
                attendance_record=attendance_map.get(line.employee_id),
                advance_balance=advance_map.get(line.employee_id, Decimal('0')),
                uniform_balance=uniform_map.get(line.employee_id, Decimal('0')),
            )
            if self.line_calculated_values(line) != original_values:
                dirty_lines.append(line)
        if dirty_lines:
            PayrollLine.objects.bulk_update(dirty_lines, PAYROLL_LINE_CALCULATED_FIELDS)
        return lines_queryset

    def line_calculated_values(self, line):
        return tuple(getattr(line, field_name) for field_name in PAYROLL_LINE_CALCULATED_FIELDS)

    def branch_ids_for_label(self, branch_label):
        label = (branch_label or '').strip()
        if not label:
            return []
        return [
            branch.pk
            for branch in Branch.objects.filter(is_active=True).select_related('company')
            if branch_display_name(branch).strip().casefold() == label.casefold()
        ]

    def get_attendance_map(self, cycle):
        attendance_month = AttendanceMonth.objects.filter(site=cycle.site, month=cycle.month).first()
        if not attendance_month:
            return {}
        return {
            record.employee_id: record
            for record in AttendanceRecord.objects.filter(attendance_month=attendance_month).select_related('employee')
        }

    def get_deduction_maps(self, cycle):
        employees = self.get_payroll_employee_queryset(cycle.site)
        advance_map = {}
        for advance in Advance.objects.filter(employee__in=employees).select_related('employee'):
            advance_map.setdefault(advance.employee_id, Decimal('0'))
            advance_map[advance.employee_id] += Decimal(advance.balance or 0)

        uniform_map = {}
        for issue in UniformIssue.objects.filter(employee__in=employees).select_related('employee'):
            uniform_map.setdefault(issue.employee_id, Decimal('0'))
            uniform_map[issue.employee_id] += Decimal(issue.balance or 0)
        uniform_map = {employee_id: max(amount, Decimal('0')) for employee_id, amount in uniform_map.items()}
        return advance_map, uniform_map

    def get_payroll_employee_queryset(self, site):
        site_ids = self.matching_site_ids(site)
        return Employee.objects.filter(
            company=site.company,
            status__in=[Employee.Status.ACTIVE, Employee.Status.REJOINED],
        ).filter(
            Q(site_id__in=site_ids) | Q(movements__site_id__in=site_ids, movements__to_date__isnull=True)
        ).distinct()

    def matching_site_ids(self, selected_site):
        selected_label = site_display_name(selected_site).strip().casefold()
        matches = []
        for site in selected_site.company.sites.select_related('company', 'client'):
            if site_display_name(site).strip().casefold() == selected_label:
                matches.append(site.pk)
        return matches or [selected_site.pk]

    def build_row(self, form_item, line, month_days, attendance_record):
        attendance_days = Decimal(attendance_record.days_present or 0) if attendance_record else Decimal('0')
        week_off = Decimal(attendance_record.weekly_off_days or 0) if attendance_record else Decimal('0')
        overtime = Decimal(attendance_record.overtime_hours or 0) if attendance_record else Decimal('0')
        return {
            'form': form_item,
            'line': line,
            'month_days': month_days,
            'duty': attendance_days,
            'week_off': week_off,
            'ot': overtime,
            'total_duty': attendance_days + week_off + overtime,
            'fixed_total': line.fixed_total,
            'fixed_setup_total': line.fixed_setup_total,
            'earned_total': line.earned_total,
            'earned_setup_total': line.earned_basic
            + line.earned_da
            + line.earned_hra
            + line.earned_special_allowance
            + line.earned_conveyance
            + line.earned_ot
            + line.earned_pf_gross
            + line.earned_esi_gross,
            'deduction_total': line.total_deductions,
            'fixed_components': [
                {'label': 'Basic', 'enabled': form_item['fixed_basic_enabled'], 'amount': form_item['fixed_basic']},
                {'label': 'DA', 'enabled': form_item['fixed_da_enabled'], 'amount': form_item['fixed_da']},
                {'label': 'HRA', 'enabled': form_item['fixed_hra_enabled'], 'amount': form_item['fixed_hra']},
                {'label': 'Special Allowance', 'enabled': form_item['fixed_special_allowance_enabled'], 'amount': form_item['fixed_special_allowance']},
                {'label': 'Conveyance', 'enabled': form_item['fixed_conveyance_enabled'], 'amount': form_item['fixed_conveyance']},
                {'label': 'OT', 'enabled': form_item['fixed_ot_enabled'], 'amount': form_item['fixed_ot']},
                {'label': 'PF Gross', 'enabled': form_item['fixed_pf_gross_enabled'], 'amount': form_item['fixed_pf_gross']},
                {'label': 'ESI Gross', 'enabled': form_item['fixed_esi_gross_enabled'], 'amount': form_item['fixed_esi_gross']},
            ],
            'earned_components': [
                {'label': 'Basic', 'enabled': line.fixed_basic_enabled, 'amount': line.earned_basic},
                {'label': 'DA', 'enabled': line.fixed_da_enabled, 'amount': line.earned_da},
                {'label': 'HRA', 'enabled': line.fixed_hra_enabled, 'amount': line.earned_hra},
                {'label': 'Special Allowance', 'enabled': line.fixed_special_allowance_enabled, 'amount': line.earned_special_allowance},
                {'label': 'Conveyance', 'enabled': line.fixed_conveyance_enabled, 'amount': line.earned_conveyance},
                {'label': 'OT', 'enabled': line.fixed_ot_enabled, 'amount': line.earned_ot},
                {'label': 'PF Earned', 'enabled': line.fixed_pf_gross_enabled, 'amount': line.earned_pf_gross},
                {'label': 'ESI Earned', 'enabled': line.fixed_esi_gross_enabled, 'amount': line.earned_esi_gross},
            ],
            'deduction_components': [
                {'label': 'PF', 'enabled': form_item['deduct_pf'], 'amount': line.pf_deduction},
                {'label': 'ESI', 'enabled': form_item['deduct_esi'], 'amount': line.esi_deduction},
                {'label': 'PT', 'enabled': form_item['deduct_pt'], 'amount': line.professional_tax},
                {'label': 'Uniform', 'enabled': form_item['deduct_uniform'], 'amount': line.uniform_deduction},
                {'label': 'Advance', 'enabled': form_item['deduct_advance'], 'amount': line.advance_deduction},
            ],
        }


class PayrollCycleDetailView(LoginRequiredMixin, DetailView):
    model = PayrollCycle
    template_name = 'payroll/payroll_detail.html'
    context_object_name = 'cycle'


class BankTransferExportView(LoginRequiredMixin, View):
    customer_reference_map = {
        'MSA': 'ONS83NES',
        'TSA': 'THI12NES',
        'TSS': 'THI12NES',
    }

    def get(self, request, pk):
        cycle = get_object_or_404(
            PayrollCycle.objects.select_related('company', 'site').prefetch_related('lines__employee'),
            pk=pk,
        )
        if cycle.company.code.upper() == 'A9':
            return self.a9_workbook_response(cycle)

        wb = Workbook()
        ws = wb.active
        ws.title = 'Sheet1'
        yellow = PatternFill('solid', fgColor='FFFF00')
        brown = PatternFill('solid', fgColor='A64000')
        pink = PatternFill('solid', fgColor='FFC7CE')
        thin = Side(style='thin', color='000000')
        border = Border(left=thin, right=thin, top=thin, bottom=thin)

        metadata = {
            'B1': 'Customer\nReference\nNo',
            'C1': 'S.No',
            'D1': 'Site name',
            'E1': 'Bene Name',
            'F1': 'Bene Account No',
            'G1': 'IFSC code',
            'H1': 'Account\nType',
            'I1': 'Amount',
            'J1': 'Value date',
            'K1': 'Copy this to text pad',
            'B2': 'Free Text',
            'D2': 'Free Text',
            'E2': 'Free Text',
            'F2': 'String',
            'G2': 'Alpha Numeric',
            'H2': 'Numeric',
            'I2': 'Numeric',
            'J2': 'Numeric',
            'A3': 'Field Length',
            'B3': '15',
            'D3': '70',
            'E3': '70',
            'F3': '30',
            'G3': '11',
            'H3': '2',
            'I3': '15',
            'J3': '8',
            'A4': 'Mandatory or\nnot',
            'B4': 'M',
            'D4': 'M',
            'E4': 'M',
            'F4': 'M',
            'G4': 'M',
            'H4': 'M',
            'I4': 'M',
            'J4': 'M',
            'B5': 'Narration',
            'H5': '11',
            'I5': '12.XX (12+..+ 2).\nIt should be with\ndecimals',
            'J5': 'Date format:\nYYYYMMDD',
        }
        for cell, value in metadata.items():
            ws[cell] = value
        ws.merge_cells('K1:K1')
        for row in range(1, 3):
            for col in range(2, 12):
                ws.cell(row=row, column=col).fill = yellow
        for row in range(1, 6):
            ws.cell(row=row, column=1).fill = brown
        for cell in ('E4', 'F4', 'G4'):
            ws[cell].fill = pink

        value_date = self.value_date(cycle.month)
        customer_ref = self.customer_reference(cycle.company.code)
        total = Decimal('0')
        payroll_view = PayrollSheetView()
        lines = cycle.lines.filter(employee__in=payroll_view.get_payroll_employee_queryset(cycle.site)).select_related('employee').order_by(
            'employee__first_name',
            'employee__last_name',
        )
        for index, line in enumerate(lines, start=1):
            row = index + 5
            employee = line.employee
            account_number = line.bank_account_number or employee.bank_account_number
            ifsc = (line.bank_ifsc or employee.bank_ifsc or '').upper()
            amount = Decimal(line.net_salary or 0).quantize(Decimal('1'))
            site_name = cycle.site.name if cycle.site_id else ''
            total += amount
            copy_text = f'{customer_ref},{employee.bank_account_holder_name or employee.full_name},{account_number},{ifsc},11,{amount},{value_date}'
            values = {
                2: customer_ref,
                3: index,
                4: site_name,
                5: employee.bank_account_holder_name or employee.full_name,
                6: account_number,
                7: ifsc,
                8: '11',
                9: amount,
                10: value_date,
                11: copy_text,
            }
            for col, value in values.items():
                ws.cell(row=row, column=col, value=value)
            ws.cell(row=row, column=9).number_format = '#,##0.00'
        ws.cell(row=lines.count() + 6, column=9, value=total).number_format = '#,##0.00'

        for row in ws.iter_rows(min_row=1, max_row=max(ws.max_row, 18), min_col=1, max_col=11):
            for cell in row:
                cell.border = border
                cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
                if cell.row >= 6:
                    horizontal = 'right' if cell.column == 9 else 'left'
                    cell.alignment = Alignment(horizontal=horizontal, vertical='center', wrap_text=True)
        for col, width in {'A': 13, 'B': 15, 'C': 6, 'D': 12, 'E': 24, 'F': 24, 'G': 18, 'H': 8, 'I': 15, 'J': 15, 'K': 90}.items():
            ws.column_dimensions[col].width = width
        ws.row_dimensions[1].height = 48
        ws.row_dimensions[5].height = 54
        return workbook_response(wb, f'bank-transfer-{cycle.pk}.xlsx')

    def a9_workbook_response(self, cycle):
        wb = Workbook()
        ws = wb.active
        ws.title = 'Input Sheet'
        yellow = PatternFill('solid', fgColor='FFFF00')
        green = PatternFill('solid', fgColor='E9F8B8')
        pink = PatternFill('solid', fgColor='FFC7CE')
        thin = Side(style='thin', color='000000')
        border = Border(left=thin, right=thin, top=thin, bottom=thin)

        headers = [
            'Transaction Type',
            'Beneficiary Code',
            'Beneficiary Account\nNumber',
            'Transaction Amount',
            "Beneficiary Name,\nwithout any special\ncharacter ( `(), etc",
            'Narration',
            'Transaction date',
            'IFC Code',
            'Beneficiary Bank\nName',
            'Beneficiary email id',
            'COPY\nFROM\nHERE',
        ]
        specs = [
            'Character',
            'Alphanumeric',
            'Alphanumeric',
            'Numeric',
            'Character',
            'Character',
            'Date',
            'Alphanumeric 11\ncharacters',
            'Alphabetic',
            'Alphanumeric',
            '',
        ]
        lengths = ['1', 'Max 13', 'Max 25', '20 (17.2)', 'Max 40', 'Max 20', 'as per the format', '11', 'Max 40', 'Email ID', '']
        required = ['Mandatory'] * 9 + ['Optional', '']
        examples = [
            'R - RTGS\nN-NEFT\nL- Funds Transfer\nM- IMPS',
            'IT can be Emp\nCODE, vendor\ncode or any choice\nof the user',
            "Please do not put\n( ' ) before the account\nnumber as this\nformatted text",
            '1500.59. Should be\ntwo decimal places',
            '40 character in case\nof transfer and 35\nin case of DD\nissuance',
            'ex, Sal, Reimb,\nPayouts, medical etc',
            '28/01/2006',
            'BBB012345678',
            'Max .40 character in\ncase of RBI\npayments',
            'Email ID for the\npayment advice to\nbe sent',
            '',
        ]
        for col, value in enumerate(headers, start=1):
            ws.cell(row=1, column=col, value=value)
        for row_number, row_values in enumerate((specs, lengths, required, examples), start=2):
            for col, value in enumerate(row_values, start=1):
                ws.cell(row=row_number, column=col, value=value)

        for row in range(1, 6):
            for col in range(1, 12):
                cell = ws.cell(row=row, column=col)
                cell.fill = yellow if col == 11 else green
                if row in (2, 4) and col in (3, 4, 5, 6, 7):
                    cell.fill = pink
                cell.font = Font(color='FF0000', bold=row == 4)
        ws.column_dimensions['K'].width = 34
        for col in range(1, 11):
            ws.column_dimensions[get_column_letter(col)].width = 18

        value_date = self.value_date(cycle.month)
        transaction_date = date(cycle.month.year, cycle.month.month, 3).strftime('%d/%m/%Y')
        beneficiary_code = self.a9_beneficiary_code(cycle)
        total = Decimal('0')
        payroll_view = PayrollSheetView()
        lines = cycle.lines.filter(employee__in=payroll_view.get_payroll_employee_queryset(cycle.site)).select_related('employee').order_by(
            'employee__first_name',
            'employee__last_name',
        )
        for index, line in enumerate(lines, start=6):
            employee = line.employee
            account_number = line.bank_account_number or employee.bank_account_number
            ifsc = (line.bank_ifsc or employee.bank_ifsc or '').upper()
            amount = Decimal(line.net_salary or 0).quantize(Decimal('1'))
            bank_name = employee.bank_name or ''
            bene_name = self.sanitize_a9_name(employee.bank_account_holder_name or employee.full_name)
            copy_text = (
                f'N,{beneficiary_code},{account_number},{amount},{bene_name},,,,,,,,,'
                f'SALARY,,,,,,,,,{transaction_date},,{ifsc},{bank_name},,'
            )
            values = ['N', beneficiary_code, account_number, amount, bene_name, 'SALARY', transaction_date, ifsc, bank_name, '', copy_text]
            total += amount
            for col, value in enumerate(values, start=1):
                ws.cell(row=index, column=col, value=value)
            ws.cell(row=index, column=4).number_format = '0.00'
            ws.cell(row=index, column=11).fill = yellow
        total_row = lines.count() + 6
        ws.cell(row=total_row, column=4, value=total).number_format = '0.00'

        for row in ws.iter_rows(min_row=1, max_row=max(ws.max_row, 24), min_col=1, max_col=11):
            for cell in row:
                cell.border = border
                cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
                if cell.row >= 6:
                    horizontal = 'right' if cell.column == 4 else 'left'
                    cell.alignment = Alignment(horizontal=horizontal, vertical='center', wrap_text=True)
                if cell.row >= 6 and cell.column == 11:
                    cell.fill = yellow
        ws.freeze_panes = 'A6'
        return workbook_response(wb, f'bank-transfer-a9-{cycle.pk}.xlsx')

    def value_date(self, month):
        last_day = calendar.monthrange(month.year, month.month)[1]
        return date(month.year, month.month, last_day).strftime('%Y%m%d')

    def customer_reference(self, company_code):
        code = (company_code or '').upper()
        return self.customer_reference_map.get(code, code or 'ONS83NES')

    def a9_beneficiary_code(self, cycle):
        client_name = cycle.site.client.name if cycle.site_id and cycle.site.client_id else ''
        return (client_name or cycle.site.name or cycle.company.name or 'A9')[:13].upper()

    def sanitize_a9_name(self, value):
        allowed = []
        for char in str(value or ''):
            if char.isalnum() or char.isspace():
                allowed.append(char)
        return ' '.join(''.join(allowed).split())[:40]


class SalarySheetExportView(LoginRequiredMixin, View):
    headers = [
        'S.No',
        'Site',
        'Branch',
        'Field Officer',
        'Name',
        'Designation',
        'Days',
        'Duty',
        'Week_off',
        'OT',
        'Total_duty',
        'Fixed Basic',
        'Fixed DA',
        'Fixed HRA',
        'Fixed Special',
        'Fixed Conveyance',
        'Fixed OT',
        'Fixed PF Gross',
        'Fixed ESI Gross',
        'Fixed Total',
        'Earned Basic',
        'Earned DA',
        'Earned HRA',
        'Earned Special',
        'Earned Conveyance',
        'Earned OT',
        'Earned PF Gross',
        'Earned ESI Gross',
        'Bonus',
        'Earned Total',
        'PF',
        'ESI',
        'PT',
        'Uniform',
        'Advance',
        'Late',
        'Leave',
        'Other Label',
        'Other',
        'Deduction Total',
        'Net Pay',
    ]

    def get(self, request, pk):
        cycle = get_object_or_404(PayrollCycle.objects.select_related('site').prefetch_related('lines__employee'), pk=pk)
        wb = Workbook()
        ws = wb.active
        ws.title = 'Salary Sheet'
        ws.append(self.headers)
        month_days = calendar.monthrange(cycle.month.year, cycle.month.month)[1]
        attendance_map = PayrollSheetView().get_attendance_map(cycle)
        payroll_view = PayrollSheetView()
        lines = cycle.lines.filter(employee__in=payroll_view.get_payroll_employee_queryset(cycle.site)).select_related(
            'employee',
            'employee__site',
            'employee__branch',
            'employee__field_officer',
        )
        for index, line in enumerate(lines.order_by('employee__first_name', 'employee__last_name'), start=1):
            attendance = attendance_map.get(line.employee_id)
            duty = Decimal(attendance.days_present or 0) if attendance else Decimal('0')
            week_off = Decimal(attendance.weekly_off_days or 0) if attendance else Decimal('0')
            ot = Decimal(attendance.overtime_hours or 0) if attendance else Decimal('0')
            ws.append([
                index,
                line.employee.site.name if line.employee.site_id else cycle.site.name,
                line.employee.branch.name if line.employee.branch_id else '-',
                line.employee.field_officer.name if line.employee.field_officer_id else '-',
                line.employee.full_name,
                line.employee.designation,
                month_days,
                duty,
                week_off,
                ot,
                duty + week_off + ot,
                line.fixed_basic,
                line.fixed_da,
                line.fixed_hra,
                line.fixed_special_allowance,
                line.fixed_conveyance,
                line.fixed_ot,
                line.fixed_pf_gross,
                line.fixed_esi_gross,
                line.fixed_total,
                line.earned_basic,
                line.earned_da,
                line.earned_hra,
                line.earned_special_allowance,
                line.earned_conveyance,
                line.earned_ot,
                line.earned_pf_gross,
                line.earned_esi_gross,
                line.bonus,
                line.earned_total,
                line.pf_deduction,
                line.esi_deduction,
                line.professional_tax,
                line.uniform_deduction,
                line.advance_deduction,
                line.late_deduction,
                line.leave_deduction,
                line.other_deduction_label,
                line.other_deduction,
                line.total_deductions,
                line.net_salary,
            ])

        header_fill = PatternFill('solid', fgColor='F8F3E7')
        for cell in ws[1]:
            cell.font = Font(bold=True)
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
        for col in range(1, len(self.headers) + 1):
            ws.column_dimensions[get_column_letter(col)].width = 16
        ws.freeze_panes = 'A2'
        return workbook_response(wb, f'salary-sheet-{cycle.pk}.xlsx')


def workbook_response(workbook, filename):
    output = BytesIO()
    workbook.save(output)
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
