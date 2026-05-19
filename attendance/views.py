import calendar
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Prefetch, Q
from django.core.paginator import Paginator
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import urlencode
from django.views.generic import TemplateView

from employees.models import Employee
from organization.display import site_display_name

from .forms import AttendanceFilterForm, AttendanceRecordFormSet
from .models import AttendanceMonth, AttendanceRecord, LeaveType


ATTENDANCE_PAGE_SIZE = 100
EXISTING_EMPLOYEE_PAGE_SIZE = 100
EMPLOYEE_PICKER_LIMIT = 200


class AttendanceSheetView(LoginRequiredMixin, TemplateView):
    template_name = 'attendance/attendance_list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = AttendanceFilterForm(self.request.GET or None)
        context['filter_form'] = form
        context['formset'] = None
        context['attendance_rows'] = []
        context['sheet_month'] = None
        context['month_days'] = 0
        context['leave_types'] = LeaveType.objects.order_by('name')
        context['new_employee_rows'] = kwargs.get('new_employee_rows', [])
        context['existing_employees'] = []
        context['existing_employees_count'] = 0
        context['employee_picker_options'] = []
        context['show_existing_employees'] = self.request.GET.get('show_existing') == '1'
        context['existing_employee_search'] = self.request.GET.get('existing_q', '').strip()
        context['attendance_records_count'] = 0
        context['attendance_page'] = None
        context['attendance_prev_url'] = ''
        context['attendance_next_url'] = ''
        context['existing_page'] = None
        context['existing_prev_url'] = ''
        context['existing_next_url'] = ''
        existing_query = self.request.GET.copy()
        existing_query['show_existing'] = '1'
        context['existing_employees_url'] = f"{reverse('attendance-list')}?{existing_query.urlencode()}"

        if form.is_valid():
            attendance_month = self.get_attendance_month(form.cleaned_data['site'], form.cleaned_data['month'])
            records = self.get_records(attendance_month, form.cleaned_data.get('employee'))
            context['attendance_records_count'] = records.count()
            attendance_page = self.paginate(records, 'page', ATTENDANCE_PAGE_SIZE)
            context['attendance_page'] = attendance_page
            context['attendance_prev_url'] = self.page_url('page', attendance_page.previous_page_number()) if attendance_page.has_previous() else ''
            context['attendance_next_url'] = self.page_url('page', attendance_page.next_page_number()) if attendance_page.has_next() else ''
            context['formset'] = AttendanceRecordFormSet(queryset=attendance_page.object_list)
            context['attendance_rows'] = self.build_rows(context['formset'], attendance_page.object_list, attendance_page.start_index())
            context['sheet_month'] = attendance_month
            context['month_days'] = calendar.monthrange(attendance_month.month.year, attendance_month.month.month)[1]
            if context['show_existing_employees']:
                existing_entries = self.get_existing_employee_entries(
                    attendance_month.site,
                    attendance_month,
                    context['existing_employee_search'],
                )
                context['existing_employees_count'] = len(existing_entries)
                existing_page = self.paginate(existing_entries, 'existing_page', EXISTING_EMPLOYEE_PAGE_SIZE)
                context['existing_page'] = existing_page
                context['existing_prev_url'] = self.page_url('existing_page', existing_page.previous_page_number()) if existing_page.has_previous() else ''
                context['existing_next_url'] = self.page_url('existing_page', existing_page.next_page_number()) if existing_page.has_next() else ''
                context['existing_employees'] = existing_page.object_list
            context['employee_picker_options'] = self.get_employee_picker_options(attendance_month.site)
        return context

    def post(self, request, *args, **kwargs):
        form = AttendanceFilterForm(request.GET or None)
        if not form.is_valid():
            messages.error(request, 'Select site and month before saving attendance.')
            return redirect('attendance-list')

        attendance_month = self.get_attendance_month(form.cleaned_data['site'], form.cleaned_data['month'])
        records = self.get_records(attendance_month, form.cleaned_data.get('employee'))
        attendance_page = self.paginate(records, 'page', ATTENDANCE_PAGE_SIZE)
        formset = AttendanceRecordFormSet(request.POST, queryset=attendance_page.object_list)
        new_employee_rows = self.parse_new_employee_rows(request.POST, attendance_month.site)

        if formset.is_valid() and not any(row['errors'] for row in new_employee_rows):
            with transaction.atomic():
                instances = formset.save(commit=False)
                for instance in instances:
                    instance.attendance_month = attendance_month
                    instance.save()
                self.create_new_employees_from_rows(attendance_month, new_employee_rows)
            messages.success(request, 'Attendance saved successfully.')
        else:
            messages.error(request, 'Please correct the attendance entries and save again.')
            context = self.get_context_data()
            context['formset'] = formset
            context['attendance_page'] = attendance_page
            context['attendance_rows'] = self.build_rows(formset, attendance_page.object_list, attendance_page.start_index())
            context['sheet_month'] = attendance_month
            context['month_days'] = calendar.monthrange(attendance_month.month.year, attendance_month.month.month)[1]
            context['new_employee_rows'] = new_employee_rows
            return self.render_to_response(context)

        query_params = {
            'company': form.cleaned_data['site'].company_id,
            'site': form.cleaned_data['site'].pk,
            'month': f'{attendance_month.month:%Y-%m}',
        }
        if form.cleaned_data.get('employee'):
            query_params['employee'] = form.cleaned_data['employee'].pk
        if request.GET.get('page'):
            query_params['page'] = request.GET['page']
        return redirect(f"{reverse('attendance-list')}?{urlencode(query_params)}")

    def paginate(self, items, page_param, page_size):
        paginator = Paginator(items, page_size)
        return paginator.get_page(self.request.GET.get(page_param))

    def page_url(self, page_param, page_number):
        query = self.request.GET.copy()
        query[page_param] = page_number
        return f"{reverse('attendance-list')}?{query.urlencode()}"

    def get_attendance_month(self, site, month):
        attendance_month, _ = AttendanceMonth.objects.get_or_create(
            site=site,
            month=month,
            defaults={'prepared_by': self.request.user},
        )
        if attendance_month.prepared_by_id is None:
            attendance_month.prepared_by = self.request.user
            attendance_month.save(update_fields=['prepared_by'])
        return attendance_month

    def get_records(self, attendance_month, employee=None):
        employee_queryset = self.get_attendance_employee_queryset(attendance_month.site).order_by(
            'first_name',
            'last_name',
        )
        if employee:
            employee_queryset = employee_queryset.filter(pk=employee.pk)

        existing = {
            record.employee_id: record
            for record in AttendanceRecord.objects.filter(attendance_month=attendance_month, employee__in=employee_queryset)
            .select_related('employee', 'leave_type')
            .order_by('employee__first_name', 'employee__last_name')
        }

        to_create = []
        for employee_item in employee_queryset:
            if employee_item.pk not in existing:
                to_create.append(AttendanceRecord(attendance_month=attendance_month, employee=employee_item))
        if to_create:
            AttendanceRecord.objects.bulk_create(to_create)

        return AttendanceRecord.objects.filter(attendance_month=attendance_month, employee__in=employee_queryset).select_related(
            'employee',
            'leave_type',
        ).prefetch_related(
            Prefetch('employee__leave_balances'),
        ).order_by('employee__first_name', 'employee__last_name')

    def get_attendance_employee_queryset(self, site):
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

    def get_company_employees(self):
        return Employee.objects.filter(
            status__in=[Employee.Status.ACTIVE, Employee.Status.REJOINED],
        ).select_related('company').order_by('company__code', 'first_name', 'last_name')

    def get_employee_picker_options(self, site):
        return Employee.objects.filter(
            company=site.company,
            status__in=[Employee.Status.ACTIVE, Employee.Status.REJOINED],
        ).select_related('company').order_by('first_name', 'last_name')[:EMPLOYEE_PICKER_LIMIT]

    def build_rows(self, formset, records, start_index=1):
        return [
            self.build_row(form_item, record, serial_number)
            for serial_number, (form_item, record) in enumerate(zip(formset.forms, records), start=start_index)
        ]

    def build_row(self, form_item, record, serial_number=None):
        pending_leave = '-'
        leave_balance = next(iter(record.employee.leave_balances.all()), None)
        if leave_balance:
            pending_leave = leave_balance.pending
        return {
            'form': form_item,
            'record': record,
            'serial_number': serial_number,
            'total_duty': total_duty(record),
            'pending_leave': pending_leave,
        }

    def parse_new_employee_rows(self, post_data, site):
        employee_ids = post_data.getlist('existing_employee_id[]')
        names = post_data.getlist('new_employee_name[]')
        designations = post_data.getlist('new_employee_designation[]')
        duties = post_data.getlist('new_days_present[]')
        week_offs = post_data.getlist('new_weekly_off_days[]')
        ots = post_data.getlist('new_overtime_hours[]')
        leave_types = post_data.getlist('new_leave_type[]')
        leave_days = post_data.getlist('new_leave_days[]')
        late_counts = post_data.getlist('new_late_count[]')
        remarks = post_data.getlist('new_remarks[]')
        row_count = max(
            len(names),
            len(employee_ids),
            len(designations),
            len(duties),
            len(week_offs),
            len(ots),
            len(leave_types),
            len(leave_days),
            len(late_counts),
            len(remarks),
            0,
        )
        rows = []
        for index in range(row_count):
            row = {
                'existing_employee_id': employee_ids[index].strip() if index < len(employee_ids) else '',
                'name': names[index].strip() if index < len(names) else '',
                'designation': designations[index].strip() if index < len(designations) else '',
                'days_present': duties[index].strip() if index < len(duties) else '',
                'weekly_off_days': week_offs[index].strip() if index < len(week_offs) else '',
                'overtime_hours': ots[index].strip() if index < len(ots) else '',
                'leave_type': leave_types[index].strip() if index < len(leave_types) else '',
                'leave_days': leave_days[index].strip() if index < len(leave_days) else '',
                'late_count': late_counts[index].strip() if index < len(late_counts) else '',
                'remarks': remarks[index].strip() if index < len(remarks) else '',
                'errors': {},
            }
            if not any(
                [
                    row['name'],
                    row['existing_employee_id'],
                    row['designation'],
                    row['days_present'],
                    row['weekly_off_days'],
                    row['overtime_hours'],
                    row['leave_type'],
                    row['leave_days'],
                    row['late_count'],
                    row['remarks'],
                ]
            ):
                continue
            if row['existing_employee_id']:
                employee = Employee.objects.filter(pk=row['existing_employee_id'], company=site.company).first()
                if employee:
                    row['employee_obj'] = employee
                    row['name'] = employee.full_name
                    row['designation'] = row['designation'] or employee.designation
                else:
                    row['errors']['name'] = 'Select an employee from the selected company.'
            else:
                row['employee_obj'] = None
                if not row['name']:
                    row['errors']['name'] = 'Enter employee name.'
            if not row['designation']:
                row['errors']['designation'] = 'Enter designation.'
            row['parsed_days_present'] = self.parse_decimal(row, 'days_present', 'Enter a valid duty value.')
            row['parsed_weekly_off_days'] = self.parse_decimal(row, 'weekly_off_days', 'Enter a valid week off value.')
            row['parsed_overtime_hours'] = self.parse_decimal(row, 'overtime_hours', 'Enter a valid OT value.')
            row['parsed_leave_days'] = self.parse_decimal(row, 'leave_days', 'Enter a valid leave value.')
            row['parsed_late_count'] = self.parse_int(row, 'late_count', 'Enter a valid late coming value.')
            row['total_duty'] = (
                row['parsed_days_present'] + row['parsed_weekly_off_days'] + row['parsed_overtime_hours']
            )
            if row['leave_type']:
                leave_type = LeaveType.objects.filter(pk=row['leave_type']).first()
                if leave_type:
                    row['leave_type_obj'] = leave_type
                else:
                    row['errors']['leave_type'] = 'Select a valid leave type.'
            else:
                row['leave_type_obj'] = None
            rows.append(row)
        return rows

    def parse_decimal(self, row, key, error_message):
        raw_value = row.get(key, '')
        if raw_value in ('', None):
            return Decimal('0')
        try:
            return Decimal(raw_value)
        except Exception:
            row['errors'][key] = error_message
            return Decimal('0')

    def parse_int(self, row, key, error_message):
        raw_value = row.get(key, '')
        if raw_value in ('', None):
            return 0
        try:
            return int(raw_value)
        except Exception:
            row['errors'][key] = error_message
            return 0

    def create_new_employees_from_rows(self, attendance_month, rows):
        site = attendance_month.site
        for row in rows:
            employee = row.get('employee_obj')
            if not employee:
                first_name, last_name = split_employee_name(row['name'])
                employee = Employee.objects.filter(
                    company=site.company,
                    first_name__iexact=first_name,
                    last_name__iexact=last_name,
                ).first()
            if not employee:
                employee = Employee(
                    company=site.company,
                    branch=site.branch,
                    site=site,
                    field_officer=site.field_officer,
                    first_name=first_name,
                    last_name=last_name,
                    designation=row['designation'],
                    date_of_joining=attendance_month.month,
                    status=Employee.Status.ACTIVE,
                )
            else:
                employee.branch = employee.branch or site.branch
                employee.site = employee.site or site
                employee.field_officer = employee.field_officer or site.field_officer
                if not employee.designation:
                    employee.designation = row['designation']
                if not employee.date_of_joining:
                    employee.date_of_joining = attendance_month.month
            employee.save()
            movement = employee.movements.filter(site=site, to_date__isnull=True).first()
            if not movement:
                movement = employee.movements.model(
                    employee=employee,
                    site=site,
                    from_date=employee.date_of_joining or attendance_month.month,
                )
            movement.designation = row['designation']
            movement.save()
            if employee.site_id == site.pk:
                employee.branch = site.branch
                employee.field_officer = site.field_officer
                employee.designation = row['designation']
                employee.save(update_fields=['branch', 'field_officer', 'designation'])

            attendance_record, _ = AttendanceRecord.objects.get_or_create(
                attendance_month=attendance_month,
                employee=employee,
            )
            attendance_record.days_present = row['parsed_days_present']
            attendance_record.weekly_off_days = row['parsed_weekly_off_days']
            attendance_record.overtime_hours = row['parsed_overtime_hours']
            attendance_record.leave_type = row.get('leave_type_obj')
            attendance_record.leave_days = row['parsed_leave_days']
            attendance_record.late_count = row['parsed_late_count']
            attendance_record.remarks = row['remarks']
            attendance_record.save()

    def get_existing_employee_entries(self, site, attendance_month, search=''):
        attendance_records = {
            record.employee_id: record
            for record in AttendanceRecord.objects.filter(attendance_month=attendance_month).only('id', 'employee_id')
        }
        assigned_employee_ids = set(self.get_attendance_employee_queryset(site).values_list('pk', flat=True))
        company_employees = self.get_company_employees().filter(company=site.company)
        if search:
            company_employees = company_employees.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(employee_code__icontains=search)
                | Q(designation__icontains=search)
                | Q(site__name__icontains=search)
                | Q(movements__site__name__icontains=search)
            ).distinct()
        company_employees = company_employees.select_related('site').prefetch_related('movements__site').order_by(
            'company__code',
            'first_name',
            'last_name',
        )
        entries = []
        seen = set()
        for employee in company_employees:
            assignments = employee.active_site_assignments()
            if not assignments:
                assignments = [None]
            for assignment in assignments:
                assignment_site = assignment.site if assignment else employee.site
                assignment_designation = assignment.designation if assignment else employee.designation
                key = (employee.pk, getattr(assignment_site, 'pk', None), assignment_designation)
                if key in seen:
                    continue
                seen.add(key)
                entries.append(
                    {
                        'employee': employee,
                        'site': assignment_site,
                        'designation': assignment_designation or employee.designation,
                        'attendance_record': attendance_records.get(employee.pk),
                        'is_assigned_to_selected_site': employee.pk in assigned_employee_ids,
                    }
                )
        return entries


def split_employee_name(full_name):
    parts = [part for part in full_name.split() if part]
    if not parts:
        return 'Employee', ''
    if len(parts) == 1:
        return parts[0], ''
    return parts[0], ' '.join(parts[1:])


def total_duty(record):
    return Decimal(record.days_present or 0) + Decimal(record.weekly_off_days or 0) + Decimal(record.overtime_hours or 0)
