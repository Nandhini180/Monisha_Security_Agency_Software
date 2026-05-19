from datetime import date

from django.test import TestCase

from employees.models import Employee
from organization.models import Branch, Client, Company, Site

from .forms import AdvanceForm, ExpenseForm


class OperationsFormTests(TestCase):
    def setUp(self):
        self.msa, _ = Company.objects.get_or_create(code='MSA', defaults={'name': 'Monisha Security Agency'})
        self.a9, _ = Company.objects.get_or_create(code='A9', defaults={'name': 'A9 Security and Allied Services'})
        self.msa_chennai = Branch.objects.create(company=self.msa, name='Chennai', code='MSA-BR-T01')
        self.msa_pondicherry = Branch.objects.create(company=self.msa, name='Pondicherry', code='MSA-BR-T02')
        self.a9_chennai = Branch.objects.create(company=self.a9, name='Chennai', code='A9-BR-T01')
        self.a9_pondicherry = Branch.objects.create(company=self.a9, name='Pondicherry', code='A9-BR-T02')
        Branch.objects.create(company=self.a9, name='Coimbatore', code='A9-BR-003')

        self.msa_client = Client.objects.create(company=self.msa, branch=self.msa_chennai, name='Amana gold', code='MSA-CL-001')
        self.a9_client = Client.objects.create(company=self.a9, branch=self.a9_chennai, name='Amana gold', code='A9-CL-001')
        self.msa_site = Site.objects.create(
            company=self.msa,
            branch=self.msa_chennai,
            client=self.msa_client,
            name='Amana gold',
            code='MSA-SITE-001',
        )
        self.a9_site = Site.objects.create(
            company=self.a9,
            branch=self.a9_chennai,
            client=self.a9_client,
            name='Amana gold',
            code='A9-SITE-001',
        )
        self.employee = Employee.objects.create(
            company=self.a9,
            branch=self.a9_chennai,
            site=self.a9_site,
            employee_code='A9-00001',
            first_name='Kumar',
            designation='Security Guard',
            date_of_joining=date(2026, 5, 1),
        )

    def test_expense_branch_choices_show_each_default_branch_once(self):
        form = ExpenseForm()

        labels = [label for value, label in form.fields['branch'].choices if value]

        self.assertEqual(labels, ['Chennai', 'Pondicherry'])

    def test_expense_branch_is_matched_to_selected_company(self):
        form = ExpenseForm(
            data={
                'company': self.a9.pk,
                'branch': self.msa_chennai.pk,
                'expense_type': 'petty_cash',
                'petty_cash_type': 'petrol',
                'expense_date': '2026-05-18',
                'amount': '100.00',
                'description': 'Fuel',
                'remarks': '',
            },
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['branch'], self.a9_chennai)

    def test_advance_site_choices_include_company_code(self):
        form = AdvanceForm()

        labels = [label for value, label in form.fields['site'].choices if value]

        self.assertIn('MSA/Amana gold', labels)
        self.assertIn('A9/Amana gold', labels)
