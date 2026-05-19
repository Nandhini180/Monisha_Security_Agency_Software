from decimal import Decimal
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from employees.models import Employee, EmploymentMovement
from organization.models import Branch, Client, Company, Site

from .forms import AttendanceRecordForm
from .models import AttendanceMonth, AttendanceRecord


class AttendanceRecordFormTests(TestCase):
    def test_zero_numeric_fields_render_blank_for_new_editing_rows(self):
        record = AttendanceRecord(
            days_present=Decimal('0.00'),
            weekly_off_days=Decimal('0.00'),
            overtime_hours=Decimal('0.00'),
            late_count=0,
            leave_days=Decimal('0.00'),
        )
        form = AttendanceRecordForm(instance=record)

        self.assertEqual(form['days_present'].value(), '')
        self.assertEqual(form['weekly_off_days'].value(), '')
        self.assertEqual(form['overtime_hours'].value(), '')
        self.assertEqual(form['late_count'].value(), '')
        self.assertEqual(form['leave_days'].value(), '')

    def test_existing_non_zero_values_render_without_forced_decimal_places(self):
        record = AttendanceRecord(
            days_present=Decimal('30.00'),
            weekly_off_days=Decimal('1.50'),
            overtime_hours=Decimal('2.00'),
            late_count=2,
            leave_days=Decimal('0.00'),
        )
        form = AttendanceRecordForm(instance=record)

        self.assertEqual(form['days_present'].value(), '30')
        self.assertEqual(form['weekly_off_days'].value(), '1.5')
        self.assertEqual(form['overtime_hours'].value(), '2')
        self.assertEqual(form['late_count'].value(), '2')
        self.assertEqual(form['leave_days'].value(), '')

    def test_blank_numeric_fields_are_saved_as_zero(self):
        form = AttendanceRecordForm(
            data={
                'days_present': '28',
                'weekly_off_days': '',
                'overtime_hours': '',
                'late_count': '',
                'leave_type': '',
                'leave_days': '',
                'remarks': '',
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['weekly_off_days'], Decimal('0'))
        self.assertEqual(form.cleaned_data['overtime_hours'], Decimal('0'))
        self.assertEqual(form.cleaned_data['leave_days'], Decimal('0'))
        self.assertEqual(form.cleaned_data['late_count'], 0)


class AttendanceSheetViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='tester', password='pass1234')
        self.client.force_login(self.user)
        self.company = Company.objects.create(name='Test Company', code='TCO')
        self.branch = Branch.objects.create(company=self.company, name='Chennai', code='TCO-BR-001')
        self.client_obj = Client.objects.create(company=self.company, branch=self.branch, name='Head Office', code='TCO-CL-001')
        self.site = Site.objects.create(
            company=self.company,
            branch=self.branch,
            client=self.client_obj,
            name='Head Office',
            code='TCO-SITE-001',
            status='active',
        )
        self.employee = Employee.objects.create(
            company=self.company,
            branch=self.branch,
            site=self.site,
            employee_code='TCO-EMP-0001',
            first_name='Existing',
            designation='Guard',
            date_of_joining='2026-03-01',
        )
        self.attendance_month = AttendanceMonth.objects.create(site=self.site, month='2026-03-01', prepared_by=self.user)
        self.record = AttendanceRecord.objects.create(attendance_month=self.attendance_month, employee=self.employee)

    def test_can_create_new_employee_from_attendance_sheet(self):
        response = self.client.post(
            f"{reverse('attendance-list')}?site={self.site.pk}&month=2026-03",
            {
                'form-TOTAL_FORMS': '1',
                'form-INITIAL_FORMS': '1',
                'form-MIN_NUM_FORMS': '0',
                'form-MAX_NUM_FORMS': '1000',
                'form-0-id': str(self.record.pk),
                'form-0-days_present': '',
                'form-0-weekly_off_days': '',
                'form-0-overtime_hours': '',
                'form-0-late_count': '',
                'form-0-leave_type': '',
                'form-0-leave_days': '',
                'form-0-remarks': '',
                'existing_employee_id[]': '',
                'new_employee_name[]': 'Lakshmi S',
                'new_employee_designation[]': 'General Manager',
                'new_days_present[]': '30',
                'new_weekly_off_days[]': '',
                'new_overtime_hours[]': '',
                'new_leave_type[]': '',
                'new_leave_days[]': '',
                'new_late_count[]': '',
                'new_remarks[]': '',
            },
        )

        self.assertEqual(response.status_code, 302)
        new_employee = Employee.objects.get(first_name='Lakshmi', last_name='S')
        self.assertEqual(new_employee.site, self.site)
        self.assertEqual(new_employee.branch, self.branch)
        self.assertEqual(new_employee.designation, 'General Manager')
        new_record = AttendanceRecord.objects.get(attendance_month=self.attendance_month, employee=new_employee)
        self.assertEqual(new_record.days_present, Decimal('30'))

    def test_existing_employee_assignment_can_be_used_for_another_site(self):
        shipping_client = Client.objects.create(company=self.company, branch=self.branch, name='Shipping', code='TCO-CL-002')
        shipping_site = Site.objects.create(
            company=self.company,
            branch=self.branch,
            client=shipping_client,
            name='Shipping',
            code='TCO-SITE-002',
            status='active',
        )
        shipping_month = AttendanceMonth.objects.create(site=shipping_site, month='2026-03-01', prepared_by=self.user)

        response = self.client.post(
            f"{reverse('attendance-list')}?site={shipping_site.pk}&month=2026-03",
            {
                'form-TOTAL_FORMS': '0',
                'form-INITIAL_FORMS': '0',
                'form-MIN_NUM_FORMS': '0',
                'form-MAX_NUM_FORMS': '1000',
                'existing_employee_id[]': str(self.employee.pk),
                'new_employee_name[]': '',
                'new_employee_designation[]': 'Security Guard',
                'new_days_present[]': '12',
                'new_weekly_off_days[]': '',
                'new_overtime_hours[]': '',
                'new_leave_type[]': '',
                'new_leave_days[]': '',
                'new_late_count[]': '',
                'new_remarks[]': '',
            },
        )

        self.assertEqual(response.status_code, 302)
        movement = EmploymentMovement.objects.get(employee=self.employee, site=shipping_site, to_date__isnull=True)
        self.assertEqual(movement.designation, 'Security Guard')
        record = AttendanceRecord.objects.get(attendance_month=shipping_month, employee=self.employee)
        self.assertEqual(record.days_present, Decimal('12'))

    def test_existing_employee_can_be_added_without_retyping_designation(self):
        shipping_client = Client.objects.create(company=self.company, branch=self.branch, name='Shipping', code='TCO-CL-002')
        shipping_site = Site.objects.create(
            company=self.company,
            branch=self.branch,
            client=shipping_client,
            name='Shipping',
            code='TCO-SITE-002',
            status='active',
        )
        shipping_month = AttendanceMonth.objects.create(site=shipping_site, month='2026-03-01', prepared_by=self.user)

        response = self.client.post(
            f"{reverse('attendance-list')}?site={shipping_site.pk}&month=2026-03",
            {
                'form-TOTAL_FORMS': '0',
                'form-INITIAL_FORMS': '0',
                'form-MIN_NUM_FORMS': '0',
                'form-MAX_NUM_FORMS': '1000',
                'existing_employee_id[]': str(self.employee.pk),
                'new_employee_name[]': '',
                'new_employee_designation[]': '',
                'new_days_present[]': '14',
                'new_weekly_off_days[]': '',
                'new_overtime_hours[]': '',
                'new_leave_type[]': '',
                'new_leave_days[]': '',
                'new_late_count[]': '',
                'new_remarks[]': '',
            },
        )

        self.assertEqual(response.status_code, 302)
        movement = EmploymentMovement.objects.get(employee=self.employee, site=shipping_site, to_date__isnull=True)
        self.assertEqual(movement.designation, 'Guard')
        record = AttendanceRecord.objects.get(attendance_month=shipping_month, employee=self.employee)
        self.assertEqual(record.days_present, Decimal('14'))

    def test_existing_attendance_values_can_be_updated_from_sheet(self):
        response = self.client.post(
            f"{reverse('attendance-list')}?site={self.site.pk}&month=2026-03",
            {
                'form-TOTAL_FORMS': '1',
                'form-INITIAL_FORMS': '1',
                'form-MIN_NUM_FORMS': '0',
                'form-MAX_NUM_FORMS': '1000',
                'form-0-id': str(self.record.pk),
                'form-0-days_present': '25',
                'form-0-weekly_off_days': '4',
                'form-0-overtime_hours': '2.5',
                'form-0-late_count': '1',
                'form-0-leave_type': '',
                'form-0-leave_days': '1',
                'form-0-remarks': 'Updated from sheet',
            },
        )

        self.assertEqual(response.status_code, 302)
        self.record.refresh_from_db()
        self.assertEqual(self.record.days_present, Decimal('25'))
        self.assertEqual(self.record.weekly_off_days, Decimal('4'))
        self.assertEqual(self.record.overtime_hours, Decimal('2.5'))
        self.assertEqual(self.record.late_count, 1)
        self.assertEqual(self.record.leave_days, Decimal('1'))
        self.assertEqual(self.record.remarks, 'Updated from sheet')

    def test_attendance_page_shows_only_selected_company_site_employees_without_opening_existing_list(self):
        EmploymentMovement.objects.create(employee=self.employee, site=self.site, designation='Guard')
        unassigned_company_employee = Employee.objects.create(
            company=self.company,
            employee_code='TCO-EMP-0002',
            first_name='Company',
            last_name='Only',
            designation='Supervisor',
            date_of_joining='2026-03-01',
        )
        other_company = Company.objects.create(name='Other Company', code='OTH')
        other_client = Client.objects.create(company=other_company, name='Other Client', code='OTH-CL-001')
        other_site = Site.objects.create(company=other_company, client=other_client, name='Other Site', code='OTH-SITE-001')
        other_employee = Employee.objects.create(
            company=other_company,
            employee_code='OTH-00001',
            first_name='Shared',
            site=other_site,
            designation='Supervisor',
            date_of_joining='2026-03-01',
        )
        cross_company_employee = Employee.objects.create(
            company=other_company,
            employee_code='OTH-00002',
            first_name='Cross',
            last_name='Assigned',
            designation='Supervisor',
            date_of_joining='2026-03-01',
        )
        EmploymentMovement.objects.create(employee=cross_company_employee, site=self.site, designation='Guard')

        response = self.client.get(f"{reverse('attendance-list')}?site={self.site.pk}&month=2026-03")

        self.assertContains(response, 'Add Employee')
        self.assertContains(response, '>Existing<', html=False)
        self.assertContains(response, self.employee.full_name)
        self.assertNotContains(response, 'Existing Employees')
        self.assertNotContains(response, f'<td>{other_employee.full_name}</td>', html=False)
        attendance_employee_ids = {
            row['record'].employee_id for row in response.context['attendance_rows']
        }
        self.assertEqual(attendance_employee_ids, {self.employee.pk})
        self.assertNotIn(unassigned_company_employee.pk, attendance_employee_ids)
        self.assertNotIn(cross_company_employee.pk, attendance_employee_ids)

    def test_existing_button_opens_selected_company_employee_table(self):
        EmploymentMovement.objects.create(employee=self.employee, site=self.site, designation='Guard')
        msa_company = Company.objects.get(code='MSA')
        msa_employee = Employee.objects.create(
            company=msa_company,
            employee_code='MSA-00001',
            first_name='Msa',
            designation='Guard',
            date_of_joining=date(2026, 3, 1),
        )
        tss_company = Company.objects.create(name='TSS Company', code='TSS')
        tss_employee = Employee.objects.create(
            company=tss_company,
            employee_code='TSS-00001',
            first_name='Tss',
            designation='Guard',
            date_of_joining='2026-03-01',
        )
        other_company = Company.objects.create(name='Other Company', code='OTH')
        other_client = Client.objects.create(company=other_company, name='Other Client', code='OTH-CL-001')
        other_site = Site.objects.create(company=other_company, client=other_client, name='Other Site', code='OTH-SITE-001')
        other_employee = Employee.objects.create(
            company=other_company,
            employee_code='OTH-00001',
            first_name='Shared',
            site=other_site,
            designation='Supervisor',
            date_of_joining='2026-03-01',
        )
        addable_employee = Employee.objects.create(
            company=self.company,
            employee_code='TCO-EMP-0002',
            first_name='Addable',
            designation='Supervisor',
            date_of_joining='2026-03-01',
        )

        response = self.client.get(f"{reverse('attendance-list')}?site={self.site.pk}&month=2026-03&show_existing=1")

        self.assertContains(response, 'Existing Employees')
        self.assertContains(response, f'data-employee-code="{addable_employee.employee_code}"')
        self.assertContains(response, f'data-company-code="{self.company.code}"')
        self.assertNotContains(response, msa_employee.full_name)
        self.assertNotContains(response, tss_employee.full_name)
        self.assertNotContains(response, other_employee.full_name)
        self.assertNotContains(response, 'MSA-00001')
        self.assertNotContains(response, reverse('employee-update', args=[self.employee.pk]))
        existing_employee_codes = {
            item['employee'].employee_code for item in response.context['existing_employees']
        }
        self.assertEqual(existing_employee_codes, {'TCO-EMP-0001', 'TCO-EMP-0002'})

    def test_add_employee_picker_includes_only_selected_company_employees(self):
        a9_company = Company.objects.get(code='A9')
        a9_employee = Employee.objects.create(
            company=a9_company,
            employee_code='A9-00001',
            first_name='Shared',
            designation='Supervisor',
            date_of_joining=date(2026, 3, 1),
        )

        response = self.client.get(f"{reverse('attendance-list')}?site={self.site.pk}&month=2026-03")

        self.assertNotContains(response, 'Shared | A9-00001 | A9')
