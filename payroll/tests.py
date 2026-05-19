from datetime import date
from decimal import Decimal
from io import BytesIO

from django.test import RequestFactory
from django.test import TestCase
from openpyxl import load_workbook

from attendance.models import AttendanceMonth, AttendanceRecord
from employees.models import Employee, EmploymentMovement
from organization.models import Client, Company, Designation, SalaryRule, Site

from .forms import PayrollFilterForm, PayrollLineForm
from .models import PayrollCycle, PayrollLine
from .views import BankTransferExportView


class PayrollLineTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Test Company', code='TST')
        self.client = Client.objects.create(company=self.company, name='Client', code='TST-CL-001')
        self.site = Site.objects.create(company=self.company, client=self.client, name='Site A', code='TST-SITE-001')
        self.designation = Designation.objects.create(company=self.company, name='Guard')
        self.employee = Employee.objects.create(
            company=self.company,
            site=self.site,
            employee_code='TST-EMP-0001',
            first_name='Arun',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
        )
        self.cycle = PayrollCycle.objects.create(company=self.company, site=self.site, month=date(2026, 5, 1))

    def test_net_salary_rounds_to_whole_number(self):
        line = PayrollLine(
            payroll_cycle=self.cycle,
            employee=self.employee,
            earned_basic=Decimal('1000.40'),
            bonus=Decimal('0.30'),
            other_deduction=Decimal('0.20'),
        )

        self.assertEqual(line.calculate_net_salary(), Decimal('1001'))

    def test_zero_entry_boxes_render_blank(self):
        line = PayrollLine(payroll_cycle=self.cycle, employee=self.employee)
        form = PayrollLineForm(instance=line)

        self.assertEqual(form['fixed_basic'].value(), '')
        self.assertEqual(form['fixed_da'].value(), '')
        self.assertEqual(form['bonus'].value(), '')
        self.assertEqual(form['other_deduction'].value(), '')

    def test_existing_non_zero_fixed_values_render_without_forced_decimal_places(self):
        line = PayrollLine(
            payroll_cycle=self.cycle,
            employee=self.employee,
            fixed_basic=Decimal('1200.00'),
            fixed_da=Decimal('75.50'),
            bonus=Decimal('200.00'),
            other_deduction=Decimal('10.00'),
        )
        form = PayrollLineForm(instance=line)

        self.assertEqual(form['fixed_basic'].value(), '1200')
        self.assertEqual(form['fixed_da'].value(), '75.5')
        self.assertEqual(form['bonus'].value(), '200')
        self.assertEqual(form['other_deduction'].value(), '10')

    def test_salary_rule_defaults_apply_from_site_designation(self):
        SalaryRule.objects.create(
            site=self.site,
            designation=self.designation.name,
            basic=Decimal('1200.00'),
            da=Decimal('100.00'),
            pf_gross=Decimal('900.00'),
            esi_gross=Decimal('850.00'),
        )
        line = PayrollLine(payroll_cycle=self.cycle, employee=self.employee)

        changed = line.apply_salary_rule_defaults()

        self.assertTrue(changed)
        self.assertEqual(line.fixed_basic, Decimal('1200.00'))
        self.assertEqual(line.fixed_da, Decimal('100.00'))
        self.assertEqual(line.fixed_pf_gross, Decimal('900.00'))
        self.assertEqual(line.fixed_esi_gross, Decimal('850.00'))
        self.assertTrue(line.fixed_basic_enabled)
        self.assertFalse(line.fixed_hra_enabled)

    def test_salary_rule_defaults_refresh_existing_fixed_values(self):
        salary_rule = SalaryRule.objects.create(
            site=self.site,
            designation=self.designation.name,
            basic=Decimal('1200.00'),
            pf_gross=Decimal('900.00'),
            esi_gross=Decimal('850.00'),
        )
        line = PayrollLine.objects.create(
            payroll_cycle=self.cycle,
            employee=self.employee,
            salary_rule=salary_rule,
            fixed_basic=Decimal('1200.00'),
            fixed_pf_gross=Decimal('900.00'),
            fixed_esi_gross=Decimal('850.00'),
        )
        salary_rule.basic = Decimal('1500.00')
        salary_rule.pf_gross = Decimal('1000.00')
        salary_rule.esi_gross = Decimal('950.00')
        salary_rule.save()

        changed = line.apply_salary_rule_defaults()

        self.assertTrue(changed)
        self.assertEqual(line.fixed_basic, Decimal('1500.00'))
        self.assertEqual(line.fixed_pf_gross, Decimal('1000.00'))
        self.assertEqual(line.fixed_esi_gross, Decimal('950.00'))

    def test_salary_rule_defaults_can_use_selected_cycle_site_assignment(self):
        other_site = Site.objects.create(company=self.company, client=self.client, name='Site B', code='TST-SITE-002')
        EmploymentMovement.objects.create(employee=self.employee, site=other_site, designation='Guard')
        SalaryRule.objects.create(
            site=other_site,
            designation='Guard',
            basic=Decimal('1500.00'),
            pf_gross=Decimal('700.00'),
        )
        line = PayrollLine(payroll_cycle=self.cycle, employee=self.employee)

        changed = line.apply_salary_rule_defaults(site=other_site)

        self.assertTrue(changed)
        self.assertEqual(line.fixed_basic, Decimal('1500.00'))
        self.assertEqual(line.fixed_pf_gross, Decimal('700.00'))

    def test_salary_rule_defaults_use_movement_designation_for_selected_site(self):
        other_site = Site.objects.create(company=self.company, client=self.client, name='Site B', code='TST-SITE-002')
        EmploymentMovement.objects.create(employee=self.employee, site=other_site, designation='Back Office Executive')
        SalaryRule.objects.create(
            site=other_site,
            designation='Back Office Executive',
            basic=Decimal('18000.00'),
            pf_gross=Decimal('2000.00'),
        )
        line = PayrollLine(payroll_cycle=self.cycle, employee=self.employee)

        changed = line.apply_salary_rule_defaults(site=other_site)

        self.assertTrue(changed)
        self.assertEqual(line.fixed_basic, Decimal('18000.00'))
        self.assertEqual(line.fixed_pf_gross, Decimal('2000.00'))

    def test_salary_rule_defaults_use_matching_site_movement_designation(self):
        matching_site = Site.objects.create(company=self.company, client=self.client, name='Site A', code='TST-SITE-002')
        self.employee.designation = 'Old Designation'
        self.employee.save()
        EmploymentMovement.objects.create(employee=self.employee, site=matching_site, designation='ASO')
        SalaryRule.objects.create(
            site=matching_site,
            designation='ASO',
            basic=Decimal('12000.00'),
            pf_gross=Decimal('2000.00'),
            esi_gross=Decimal('20000.00'),
        )
        line = PayrollLine(payroll_cycle=self.cycle, employee=self.employee)

        changed = line.apply_salary_rule_defaults(site=self.site)

        self.assertTrue(changed)
        self.assertEqual(line.fixed_basic, Decimal('12000.00'))
        self.assertEqual(line.fixed_pf_gross, Decimal('2000.00'))
        self.assertEqual(line.fixed_esi_gross, Decimal('20000.00'))

    def test_salary_proration_uses_calendar_month_days(self):
        scenarios = (
            (date(2026, 2, 1), Decimal('14'), 28, Decimal('15500.00')),
            (date(2026, 4, 1), Decimal('15'), 30, Decimal('15500.00')),
            (date(2026, 1, 1), Decimal('15'), 31, Decimal('15000.00')),
        )

        for month, duty_days, expected_month_days, expected_basic in scenarios:
            with self.subTest(month=month):
                cycle = PayrollCycle.objects.create(company=self.company, site=self.site, month=month)
                attendance_month = AttendanceMonth.objects.create(site=self.site, month=month)
                attendance = AttendanceRecord.objects.create(
                    attendance_month=attendance_month,
                    employee=self.employee,
                    days_present=duty_days,
                )
                line = PayrollLine(
                    payroll_cycle=cycle,
                    employee=self.employee,
                    fixed_basic=Decimal('31000.00'),
                    fixed_basic_enabled=True,
                )

                line.recalculate(attendance_record=attendance)

                self.assertEqual(line.month_days, expected_month_days)
                self.assertEqual(line.earned_basic, expected_basic)

    def test_pf_and_esi_deductions_use_prorated_earned_gross(self):
        attendance_month = AttendanceMonth.objects.create(site=self.site, month=self.cycle.month)
        attendance = AttendanceRecord.objects.create(
            attendance_month=attendance_month,
            employee=self.employee,
            days_present=Decimal('28'),
        )
        line = PayrollLine(
            payroll_cycle=self.cycle,
            employee=self.employee,
            fixed_pf_gross=Decimal('2000.00'),
            fixed_esi_gross=Decimal('2000.00'),
            fixed_pf_gross_enabled=True,
            fixed_esi_gross_enabled=True,
            deduct_pf=True,
            deduct_esi=True,
        )

        line.recalculate(attendance_record=attendance)

        self.assertEqual(line.earned_pf_gross, Decimal('1806.45'))
        self.assertEqual(line.earned_esi_gross, Decimal('1806.45'))
        self.assertEqual(line.pf_deduction, Decimal('216.77'))
        self.assertEqual(line.esi_deduction, Decimal('13.55'))

    def test_pf_and_esi_deductions_use_configured_gross_for_full_duty(self):
        attendance_month = AttendanceMonth.objects.create(site=self.site, month=self.cycle.month)
        attendance = AttendanceRecord.objects.create(
            attendance_month=attendance_month,
            employee=self.employee,
            days_present=Decimal('31'),
        )
        line = PayrollLine(
            payroll_cycle=self.cycle,
            employee=self.employee,
            fixed_pf_gross=Decimal('2000.00'),
            fixed_esi_gross=Decimal('2000.00'),
            fixed_pf_gross_enabled=True,
            fixed_esi_gross_enabled=True,
            deduct_pf=True,
            deduct_esi=True,
        )

        line.recalculate(attendance_record=attendance)

        self.assertEqual(line.earned_pf_gross, Decimal('2000.00'))
        self.assertEqual(line.earned_esi_gross, Decimal('2000.00'))
        self.assertEqual(line.pf_deduction, Decimal('240.00'))
        self.assertEqual(line.esi_deduction, Decimal('15.00'))


class PayrollFilterFormTests(TestCase):
    def test_branch_filter_shows_each_branch_name_once(self):
        a9 = Company.objects.create(name='A9 Security', code='A91')
        msa = Company.objects.create(name='Monisha Security Agency', code='MS1')
        from organization.models import Branch

        Branch.objects.create(company=a9, name='Chennai', code='A9-BR-001')
        Branch.objects.create(company=msa, name='Chennai', code='MSA-BR-001')
        Branch.objects.create(company=msa, name='Pondicherry', code='MSA-BR-002')

        form = PayrollFilterForm()
        branch_labels = [label for value, label in form.fields['branch'].choices if value]

        self.assertEqual(branch_labels.count('Chennai'), 1)
        self.assertEqual(branch_labels.count('Pondicherry'), 1)


class BankTransferExportTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.company, _ = Company.objects.get_or_create(code='MSA', defaults={'name': 'Monisha Security Agency'})
        self.client = Client.objects.create(company=self.company, name='Client', code='MSA-CL-001')
        self.site = Site.objects.create(company=self.company, client=self.client, name='Harbour', code='MSA-SITE-001')
        self.employee = Employee.objects.create(
            company=self.company,
            site=self.site,
            employee_code='MSA-00001',
            first_name='Kumar',
            designation='Security Guard',
            date_of_joining=date(2026, 5, 1),
            bank_name='Indian Bank',
            bank_account_number='123456789',
            bank_ifsc='IDIB0001234',
            bank_account_holder_name='Kumar',
        )
        self.cycle = PayrollCycle.objects.create(company=self.company, site=self.site, month=date(2026, 4, 1))
        PayrollLine.objects.create(payroll_cycle=self.cycle, employee=self.employee, net_salary=Decimal('15866.00'))

    def workbook_for_cycle(self, cycle):
        response = BankTransferExportView().get(self.factory.get('/'), cycle.pk)
        return load_workbook(BytesIO(response.content))

    def test_msa_export_uses_site_name_instead_of_bank_name(self):
        workbook = self.workbook_for_cycle(self.cycle)
        sheet = workbook.active

        self.assertEqual(sheet['C1'].value, 'S.No')
        self.assertEqual(sheet['D1'].value, 'Site name')
        self.assertEqual(sheet['D6'].value, 'Harbour')
        self.assertNotEqual(sheet['D6'].value, 'Indian Bank')
        self.assertEqual(sheet['K6'].value, 'ONS83NES,Kumar,123456789,IDIB0001234,11,15866,20260430')

    def test_tss_export_uses_thirumalai_customer_reference(self):
        company, _ = Company.objects.get_or_create(code='TSA', defaults={'name': 'Thirumalai Security Service'})
        client = Client.objects.create(company=company, name='TSS Client', code='TSA-CL-001')
        site = Site.objects.create(company=company, client=client, name='TSS Site', code='TSA-SITE-001')
        employee = Employee.objects.create(
            company=company,
            site=site,
            employee_code='TSS-00001',
            first_name='Siva',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
            bank_account_number='4354362456563',
            bank_ifsc='UBIN4543',
            bank_account_holder_name='SIVA K',
        )
        cycle = PayrollCycle.objects.create(company=company, site=site, month=date(2026, 3, 1))
        PayrollLine.objects.create(payroll_cycle=cycle, employee=employee, net_salary=Decimal('15772.00'))

        workbook = self.workbook_for_cycle(cycle)
        sheet = workbook.active

        self.assertEqual(sheet['B6'].value, 'THI12NES')
        self.assertEqual(sheet['K6'].value, 'THI12NES,SIVA K,4354362456563,UBIN4543,11,15772,20260331')

    def test_msa_export_data_rows_are_left_aligned_except_amount(self):
        workbook = self.workbook_for_cycle(self.cycle)
        sheet = workbook.active

        self.assertEqual(sheet['B6'].alignment.horizontal, 'left')
        self.assertEqual(sheet['D6'].alignment.horizontal, 'left')
        self.assertEqual(sheet['I6'].alignment.horizontal, 'right')

    def test_a9_export_data_rows_are_left_aligned_except_amount(self):
        company, _ = Company.objects.get_or_create(code='A9', defaults={'name': 'A9 Security and Allied Services'})
        client = Client.objects.create(company=company, name='Meta Matric', code='A9-CL-001')
        site = Site.objects.create(company=company, client=client, name='Site A', code='A9-SITE-001')
        employee = Employee.objects.create(
            company=company,
            site=site,
            employee_code='A9-00001',
            first_name='Suresh',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
            bank_name='KVB',
            bank_account_number='1257166000106295',
            bank_ifsc='KVBL0001257',
        )
        cycle = PayrollCycle.objects.create(company=company, site=site, month=date(2026, 4, 1))
        PayrollLine.objects.create(payroll_cycle=cycle, employee=employee, net_salary=Decimal('21073.00'))

        workbook = self.workbook_for_cycle(cycle)
        sheet = workbook.active

        self.assertEqual(sheet.title, 'Input Sheet')
        self.assertEqual(sheet['A6'].value, 'N')
        self.assertEqual(sheet['D6'].alignment.horizontal, 'right')
        self.assertEqual(sheet['E6'].alignment.horizontal, 'left')
        self.assertEqual(
            sheet['K6'].value,
            'N,META MATRIC,1257166000106295,21073,Suresh,,,,,,,,,SALARY,,,,,,,,,03/04/2026,,KVBL0001257,KVB,,',
        )
