from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from datetime import date
from decimal import Decimal

from employees.models import Employee
from payroll.models import PayrollCycle, PayrollLine
from .forms import ClientForm
from .models import Branch, Client, Company, Designation, FieldOfficer, SalaryRule, Site


class SiteHubTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='tester', password='pass1234')
        self.client.force_login(self.user)
        self.company = Company.objects.create(name='Test Company', code='TCO')
        self.branch = Branch.objects.create(company=self.company, name='Chennai', code='MSA-BR-001')
        self.field_officer = FieldOfficer.objects.create(company=self.company, branch=self.branch, name='Prakash')
        self.client_obj = Client.objects.create(company=self.company, branch=self.branch, name='Harbour Client', code='MSA-CL-001')
        self.designation = Designation.objects.create(company=self.company, name='Security Guard')

    def test_site_salary_setup_creates_salary_rule_and_site_name_from_client(self):
        response = self.client.post(
            reverse('site-list'),
            {
                'action': 'site',
                'site-company': self.company.pk,
                'site-branch': self.branch.pk,
                'site-client': self.client_obj.pk,
                'site-field_officer': self.field_officer.pk,
                'site-designation': self.designation.pk,
                'site-basic': '1000',
                'site-da': '200',
                'site-hra': '300',
                'site-special_allowance': '150',
                'site-conveyance': '75',
                'site-overtime_rate': '50',
                'site-pf_gross': '800',
                'site-esi_gross': '900',
                'site-address': 'Chennai Port',
                'site-invoice_type': Site.InvoiceType.GST,
                'site-status': 'active',
            },
        )

        self.assertRedirects(response, reverse('site-list'))
        site = Site.objects.get(company=self.company, client=self.client_obj)
        rule = SalaryRule.objects.get(site=site, designation='Security Guard')
        self.assertEqual(site.name, 'Harbour Client')
        self.assertEqual(site.default_salary_divisor, Site.SalaryDayDivisor.MONTH_DAYS)
        self.assertEqual(rule.basic, 1000)
        self.assertEqual(rule.pf_gross, 800)
        self.assertEqual(rule.esi_gross, 900)

    def test_site_salary_setup_page_does_not_show_salary_divisor_control(self):
        response = self.client.get(reverse('site-list'))

        self.assertNotContains(response, 'Default salary divisor')
        self.assertNotContains(response, 'Calendar Month Days')

    def test_setup_page_shows_edit_actions(self):
        site = Site.objects.create(
            company=self.company,
            branch=self.branch,
            client=self.client_obj,
            field_officer=self.field_officer,
            name='Harbour Client',
            code='MSA-SITE-001',
            status='active',
        )
        SalaryRule.objects.create(site=site, designation='Security Guard', basic=1000)

        response = self.client.get(reverse('site-list'))

        self.assertContains(response, '?edit_branch=')
        self.assertContains(response, '?edit_field_officer=')
        self.assertContains(response, '?edit_designation=')
        self.assertContains(response, '?edit_salary_rule=')

    def test_branch_dropdown_label_is_plain_branch_name(self):
        self.assertEqual(str(self.branch), 'Chennai')

    def test_salary_setup_update_refreshes_existing_payroll_line(self):
        site = Site.objects.create(
            company=self.company,
            branch=self.branch,
            client=self.client_obj,
            field_officer=self.field_officer,
            name='Harbour Client',
            code='MSA-SITE-001',
            status='active',
        )
        rule = SalaryRule.objects.create(site=site, designation='Security Guard', basic=Decimal('1000.00'))
        employee = Employee.objects.create(
            company=self.company,
            branch=self.branch,
            site=site,
            employee_code='MSA-00001',
            first_name='Kumar',
            designation='Security Guard',
            date_of_joining=date(2026, 5, 1),
        )
        cycle = PayrollCycle.objects.create(company=self.company, site=site, month=date(2026, 5, 1))
        PayrollLine.objects.create(
            payroll_cycle=cycle,
            employee=employee,
            salary_rule=rule,
            fixed_basic=Decimal('1000.00'),
        )

        response = self.client.post(
            f'{reverse("site-list")}?edit_salary_rule={rule.pk}',
            {
                'action': 'site',
                'salary_rule_id': rule.pk,
                'site-company': self.company.pk,
                'site-branch_choice': 'Chennai',
                'site-client': self.client_obj.pk,
                'site-field_officer': self.field_officer.pk,
                'site-designation': self.designation.pk,
                'site-basic': '1500',
                'site-da': '',
                'site-hra': '',
                'site-special_allowance': '',
                'site-conveyance': '',
                'site-overtime_rate': '',
                'site-pf_gross': '1200',
                'site-esi_gross': '',
                'site-address': 'Chennai Port',
                'site-invoice_type': Site.InvoiceType.GST,
                'site-status': 'active',
            },
        )

        self.assertRedirects(response, reverse('site-list'))
        line = PayrollLine.objects.get(pk=cycle.lines.first().pk)
        self.assertEqual(line.fixed_basic, Decimal('1500.00'))
        self.assertEqual(line.fixed_pf_gross, Decimal('1200.00'))


class ClientFormTests(TestCase):
    def test_client_form_hides_auto_generated_code(self):
        form = ClientForm()

        self.assertNotIn('code', form.fields)

    def test_client_form_filters_branch_choices_to_selected_company(self):
        msa = Company.objects.create(name='Monisha Security Agency Test', code='MSX')
        tss = Company.objects.create(name='Thirumalai Security Service Test', code='TSX')
        msa_branch = Branch.objects.create(company=msa, name='Chennai', code='MSX-BR-001')
        Branch.objects.create(company=tss, name='Chennai', code='TSX-BR-001')
        client = Client.objects.create(company=msa, branch=msa_branch, name='Head Office', code='MSX-CL-001')

        form = ClientForm(instance=client)

        self.assertEqual(list(form.fields['branch'].queryset), [msa_branch])
