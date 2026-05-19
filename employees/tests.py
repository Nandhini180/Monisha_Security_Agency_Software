from django.test import TestCase
from datetime import date
from unittest.mock import patch

from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from accounts.models import User
from organization.models import Branch, Client, Company, Designation, Site

from .bank_data import BANK_BRANCH_MAP, BANK_NAMES
from .forms import EmployeeForm
from .models import Employee, EmploymentMovement
from .views import EmployeeImportView


class EmployeeFormTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Test Company', code='TST')
        self.branch = Branch.objects.create(company=self.company, name='Chennai', code='TST-BR-001')
        self.client = Client.objects.create(company=self.company, branch=self.branch, name='Head Office', code='TST-CL-001')
        self.site_one = Site.objects.create(company=self.company, branch=self.branch, client=self.client, name='Head Office', code='TST-SITE-001')
        self.site_two = Site.objects.create(company=self.company, branch=self.branch, client=self.client, name='Shipping', code='TST-SITE-002')
        self.designation_one = Designation.objects.create(company=self.company, name='ASO')
        self.designation_two = Designation.objects.create(company=self.company, name='Security Guard')

    def form_data(self, **overrides):
        data = {
            'company': self.company.pk,
            'branch': self.branch.pk,
            'first_name': 'Monisha',
            'last_name': 'Singh',
            'sites': [self.site_one.pk],
            'designations': [self.designation_one.pk],
            'date_of_joining': '2026-05-01',
            'status': Employee.Status.ACTIVE,
            'professional_tax_amount': '0.00',
            'bank_name': BANK_NAMES[0],
            'bank_branch_name': BANK_BRANCH_MAP[BANK_NAMES[0]][0],
        }
        data.update(overrides)
        return data

    def test_status_defaults_to_active(self):
        form = EmployeeForm()

        self.assertEqual(form.fields['status'].initial, Employee.Status.ACTIVE)
        self.assertEqual(form._meta.model._meta.get_field('status').default, Employee.Status.ACTIVE)
        self.assertEqual(list(form.fields['status'].choices), list(Employee.Status.choices))

    def test_bank_name_uses_requested_dropdown_choices(self):
        form = EmployeeForm()

        self.assertEqual(form.fields['bank_name'].choices[1][0], 'State Bank of India')
        self.assertIn(('YES Bank', 'YES Bank'), form.fields['bank_name'].choices)

    def test_application_form_is_removed_from_employee_entry_form(self):
        form = EmployeeForm()

        self.assertNotIn('application_form', form.fields)

    def test_professional_tax_amount_starts_blank_when_zero(self):
        employee = Employee(
            company=self.company,
            first_name='Monisha',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
            status=Employee.Status.ACTIVE,
            professional_tax_amount='0.00',
            employee_code='TST-EMP-0001',
        )
        form = EmployeeForm(instance=employee)

        self.assertEqual(form['professional_tax_amount'].value(), '')

    def test_professional_tax_amount_renders_plain_digits_for_non_zero_values(self):
        employee = Employee(
            company=self.company,
            first_name='Monisha',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
            status=Employee.Status.ACTIVE,
            professional_tax_amount='250.00',
            employee_code='TST-EMP-0002',
        )
        form = EmployeeForm(instance=employee)

        self.assertEqual(form['professional_tax_amount'].value(), '250')

    def test_same_as_permanent_address_copies_address(self):
        form = EmployeeForm(
            data=self.form_data(
                permanent_address='Delhi',
                current_address='',
                same_as_permanent_address='on',
            )
        )

        self.assertTrue(form.is_valid(), form.errors)
        employee = form.save()

        self.assertEqual(employee.current_address, 'Delhi')

    def test_professional_tax_amount_is_required_only_when_pt_is_enabled(self):
        form = EmployeeForm(
            data=self.form_data(
                professional_tax_applicable='on',
                professional_tax_amount='',
            )
        )

        self.assertFalse(form.is_valid())
        self.assertIn('professional_tax_amount', form.errors)

    def test_multiple_sites_and_designations_create_assignments(self):
        form = EmployeeForm(
            data=self.form_data(
                sites=[self.site_one.pk, self.site_two.pk],
                designations=[self.designation_one.pk, self.designation_two.pk],
            )
        )

        self.assertTrue(form.is_valid(), form.errors)
        employee = form.save()
        assignments = list(employee.movements.order_by('site__name'))

        self.assertEqual(len(assignments), 2)
        self.assertEqual(assignments[0].designation, 'ASO')
        self.assertEqual(assignments[1].designation, 'Security Guard')

    def test_bank_branch_accepts_manually_typed_name(self):
        form = EmployeeForm(
            data=self.form_data(bank_name='HDFC Bank', bank_branch_name='Imaginary Branch')
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_employee_code_uses_company_specific_five_digit_prefix(self):
        msa_company, _ = Company.objects.get_or_create(code='MSA', defaults={'name': 'Monisha Security Agency'})
        tss_company, _ = Company.objects.get_or_create(code='TSA', defaults={'name': 'Thirumalai Security Services'})
        a9_company, _ = Company.objects.get_or_create(code='A9', defaults={'name': 'A9 Security and Allied Services'})

        msa_employee = Employee.objects.create(
            company=msa_company,
            first_name='MSA',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
        )
        tss_employee = Employee.objects.create(
            company=tss_company,
            first_name='TSS',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
        )
        a9_employee = Employee.objects.create(
            company=a9_company,
            first_name='A9',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
        )

        self.assertEqual(msa_employee.employee_code, 'MSA-00001')
        self.assertEqual(tss_employee.employee_code, 'TSS-00001')
        self.assertEqual(a9_employee.employee_code, 'A9-00001')
        self.assertTrue(Employee.is_company_employee_code('MSA-00001', msa_company))
        self.assertFalse(Employee.is_company_employee_code('MSA-OLD', msa_company))

    def test_branch_dropdown_shows_plain_city_name_without_company_prefix(self):
        self.branch.name = 'MSA - Chennai'
        self.branch.save()

        form = EmployeeForm()

        self.assertEqual(form.fields['branch'].label_from_instance(self.branch), 'Chennai')

    def test_employee_import_matches_plain_branch_against_prefixed_branch(self):
        self.branch.name = 'MSA - Pondicherry'
        self.branch.save()

        branch = EmployeeImportView().resolve_branch('Pondicherry', self.company)

        self.assertEqual(branch, self.branch)


class EmployeeAssignmentTests(TestCase):
    def setUp(self):
        self.company = Company.objects.create(name='Assignment Company', code='ASC')
        self.branch = Branch.objects.create(company=self.company, name='Chennai', code='TSA-BR-001')
        self.client = Client.objects.create(company=self.company, branch=self.branch, name='Head Office', code='TSA-CL-001')
        self.site_one = Site.objects.create(company=self.company, branch=self.branch, client=self.client, name='Head Office', code='TSA-SITE-001')
        self.site_two = Site.objects.create(company=self.company, branch=self.branch, client=self.client, name='Shipping', code='TSA-SITE-002')
        self.employee = Employee.objects.create(
            company=self.company,
            branch=self.branch,
            site=self.site_one,
            employee_code='TSA-EMP-0001',
            first_name='Monisha',
            designation='ASO',
            date_of_joining=date(2026, 5, 1),
        )

    def test_active_site_assignments_include_multiple_site_designations(self):
        EmploymentMovement.objects.create(employee=self.employee, site=self.site_one, designation='ASO')
        EmploymentMovement.objects.create(employee=self.employee, site=self.site_two, designation='Security Guard')

        assignments = self.employee.active_site_assignments()

        self.assertEqual(len(assignments), 2)
        self.assertEqual(assignments[0].designation, 'ASO')
        self.assertEqual(assignments[1].designation, 'Security Guard')

    def test_assigned_to_site_includes_employees_from_assignment_rows(self):
        EmploymentMovement.objects.create(employee=self.employee, site=self.site_two, designation='Security Guard')

        employees = Employee.assigned_to_site(self.site_two)

        self.assertIn(self.employee, employees)


class EmployeeListTests(TestCase):
    def setUp(self):
        self.msa_company, _ = Company.objects.get_or_create(
            code='MSA',
            defaults={'name': 'Monisha Security Agency'},
        )
        self.a9_company, _ = Company.objects.get_or_create(
            code='A9',
            defaults={'name': 'A9 Security and Allied Services'},
        )
        self.msa_branch = Branch.objects.create(company=self.msa_company, name='Chennai', code='MSA-BR-001')
        self.a9_branch = Branch.objects.create(company=self.a9_company, name='Chennai', code='A9-BR-001')
        self.msa_client = Client.objects.create(
            company=self.msa_company,
            branch=self.msa_branch,
            name='Amana gold',
            code='MSA-CL-001',
        )
        self.a9_client = Client.objects.create(
            company=self.a9_company,
            branch=self.a9_branch,
            name='Amana gold',
            code='A9-CL-001',
        )
        self.msa_site = Site.objects.create(
            company=self.msa_company,
            branch=self.msa_branch,
            client=self.msa_client,
            name='Amana gold',
            code='MSA-SITE-001',
        )
        self.a9_site = Site.objects.create(
            company=self.a9_company,
            branch=self.a9_branch,
            client=self.a9_client,
            name='Amana gold',
            code='A9-SITE-001',
        )
        self.msa_employee = Employee.objects.create(
            company=self.msa_company,
            site=self.msa_site,
            employee_code='MSA-00001',
            first_name='MSA',
            last_name='Worker',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
        )
        self.a9_employee = Employee.objects.create(
            company=self.a9_company,
            site=self.a9_site,
            employee_code='A9-00001',
            first_name='A9',
            last_name='Worker',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
        )
        self.user = User.objects.create_user(username='viewer', password='password')
        self.client.force_login(self.user)

    def test_site_filter_does_not_mix_same_named_sites_across_companies(self):
        EmploymentMovement.objects.create(employee=self.a9_employee, site=self.msa_site, designation='Guard')

        response = self.client.get(reverse('employee-list'), {'site': self.msa_site.pk})

        self.assertEqual(response.status_code, 200)
        employees = list(response.context['employees'])
        self.assertIn(self.msa_employee, employees)
        self.assertNotIn(self.a9_employee, employees)

    def test_site_filter_includes_duplicate_display_site_for_same_company(self):
        duplicate_site = Site.objects.create(
            company=self.a9_company,
            branch=self.a9_branch,
            client=self.a9_client,
            name='Amana gold',
            code='A9-SITE-002',
        )
        duplicate_site_employee = Employee.objects.create(
            company=self.a9_company,
            site=duplicate_site,
            employee_code='A9-00002',
            first_name='Duplicate',
            last_name='Worker',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
        )

        response = self.client.get(reverse('employee-list'), {'site': self.a9_site.pk})

        self.assertEqual(response.status_code, 200)
        employees = list(response.context['employees'])
        self.assertIn(self.a9_employee, employees)
        self.assertIn(duplicate_site_employee, employees)
        self.assertNotIn(self.msa_employee, employees)

    def test_search_matches_company_and_site_terms_together(self):
        response = self.client.get(reverse('employee-list'), {'q': 'A9 in Amana gold'})

        self.assertEqual(response.status_code, 200)
        employees = list(response.context['employees'])
        self.assertIn(self.a9_employee, employees)
        self.assertNotIn(self.msa_employee, employees)


class EmployeeImportTests(TestCase):
    def setUp(self):
        self.company, _ = Company.objects.get_or_create(code='MSA', defaults={'name': 'Monisha Security Agency'})
        self.tss_company, _ = Company.objects.get_or_create(
            code='TSA',
            defaults={'name': 'Thirumalai Security Services'},
        )
        self.a9_company, _ = Company.objects.get_or_create(
            code='A9',
            defaults={'name': 'A9 Security and Allied Services'},
        )
        self.user = User.objects.create_user(username='hr', password='password')
        self.client.force_login(self.user)

    def post_import(self, file_obj, follow=False):
        return self.client.post(reverse('employee-import'), {'employee_file': file_obj}, follow=follow)

    def test_import_url_get_redirects_to_employee_list(self):
        response = self.client.get(reverse('employee-import'))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('employee-list'))

    def test_import_skips_bad_rows_without_internal_server_error(self):
        too_long_name = 'A' * 101
        content = (
            'First Name,Contact Number\n'
            f'{too_long_name},9999999999\n'
            'Lakshmi,8888888888\n'
        )
        upload = SimpleUploadedFile('employees.csv', content.encode('utf-8'), content_type='text/csv')

        response = self.post_import(upload, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.count(), 1)
        self.assertEqual(Employee.objects.first().first_name, 'Lakshmi')
        messages = [str(message) for message in get_messages(response.wsgi_request)]
        self.assertTrue(any('1 row(s) skipped' in message for message in messages))
        self.assertTrue(any('first name' in message for message in messages))

    def test_invalid_excel_upload_returns_message_instead_of_500(self):
        upload = SimpleUploadedFile(
            'employees.xlsx',
            b'This is not a real Excel workbook',
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )

        response = self.post_import(upload, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.count(), 0)
        messages = [str(message) for message in get_messages(response.wsgi_request)]
        self.assertTrue(any('Excel file could not be read' in message for message in messages))

    def test_import_generates_company_employee_codes_ignoring_uploaded_codes(self):
        content = (
            'Employee Code,First Name,Company,Date of Joining\n'
            'M0001,Kavitha,MSA,2026-05-01\n'
            'TS-7,Raja,TSS,2026-05-01\n'
            'Nine9,Meena,A9,2026-05-01\n'
        )
        upload = SimpleUploadedFile('employees.csv', content.encode('utf-8'), content_type='text/csv')

        response = self.post_import(upload, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.get(first_name='Kavitha').employee_code, 'MSA-00001')
        self.assertEqual(Employee.objects.get(first_name='Raja').employee_code, 'TSS-00001')
        self.assertEqual(Employee.objects.get(first_name='Meena').employee_code, 'A9-00001')

    def test_import_infers_company_from_legacy_employee_code_when_company_is_missing(self):
        content = (
            'Employee Code,First Name,Date of Joining\n'
            'T001,Senthi,2026-05-01\n'
            'A0001,Sathiya,2026-05-01\n'
            'M0001,Lakshmi,2026-05-01\n'
        )
        upload = SimpleUploadedFile('employees.csv', content.encode('utf-8'), content_type='text/csv')

        response = self.post_import(upload, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.get(first_name='Senthi').company, self.tss_company)
        self.assertEqual(Employee.objects.get(first_name='Senthi').employee_code, 'TSS-00001')
        self.assertEqual(Employee.objects.get(first_name='Sathiya').company, self.a9_company)
        self.assertEqual(Employee.objects.get(first_name='Sathiya').employee_code, 'A9-00001')
        self.assertEqual(Employee.objects.get(first_name='Lakshmi').company, self.company)
        self.assertEqual(Employee.objects.get(first_name='Lakshmi').employee_code, 'MSA-00001')

    def test_large_import_completes_without_generating_application_forms_inline(self):
        rows = ['First Name,Company,Contact Number,Date of Joining']
        rows.extend(f'Worker {index},MSA,900000{index:04d},2026-05-01' for index in range(1, 121))
        upload = SimpleUploadedFile('employees.csv', '\n'.join(rows).encode('utf-8'), content_type='text/csv')

        with patch('employees.views.generate_employee_application_form') as generate_form:
            response = self.post_import(upload, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.count(), 120)
        self.assertEqual(Employee.objects.get(contact_number='9000000001').employee_code, 'MSA-00001')
        self.assertEqual(Employee.objects.get(contact_number='9000000120').employee_code, 'MSA-00120')
        generate_form.assert_not_called()
        messages = [str(message) for message in get_messages(response.wsgi_request)]
        self.assertTrue(any('Employee import completed: 120 created, 0 updated' in message for message in messages))
        self.assertTrue(any('Application forms were not generated during this large import' in message for message in messages))

    def test_import_replaces_existing_nonstandard_employee_code_with_company_sequence(self):
        employee = Employee.objects.create(
            company=self.company,
            employee_code='M011',
            first_name='David',
            designation='Field Officer',
            date_of_joining=date(2024, 2, 10),
        )
        content = (
            'Employee Code,First Name,Company,Contact Number\n'
            'M011,David,MSA,9840060846\n'
        )
        upload = SimpleUploadedFile('employees.csv', content.encode('utf-8'), content_type='text/csv')

        response = self.post_import(upload, follow=True)

        employee.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(employee.employee_code, 'MSA-00001')
        self.assertEqual(employee.contact_number, '9840060846')

    def test_import_does_not_move_employees_between_companies_with_same_legacy_codes(self):
        tss_content = (
            'Employee Code,First Name,Company,Date of Joining\n'
            '1,Raja,TSS,2026-05-01\n'
            '2,Kumar,TSS,2026-05-01\n'
        )
        a9_content = (
            'Employee Code,First Name,Company,Date of Joining\n'
            '1,Meena,A9,2026-05-01\n'
            '2,Devi,A9,2026-05-01\n'
        )

        self.post_import(SimpleUploadedFile('tss.csv', tss_content.encode('utf-8'), content_type='text/csv'), follow=True)
        response = self.post_import(
            SimpleUploadedFile('a9.csv', a9_content.encode('utf-8'), content_type='text/csv'),
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.filter(company=self.tss_company).count(), 2)
        self.assertEqual(Employee.objects.filter(company=self.a9_company).count(), 2)
        self.assertTrue(Employee.objects.filter(company=self.tss_company, first_name='Raja').exists())
        self.assertTrue(Employee.objects.filter(company=self.a9_company, first_name='Meena').exists())

    def test_import_does_not_update_other_company_employee_with_same_contact_number(self):
        Employee.objects.create(
            company=self.tss_company,
            employee_code='TSS-00001',
            first_name='Existing',
            contact_number='9000000001',
            designation='Guard',
            date_of_joining=date(2026, 5, 1),
        )
        content = 'First Name,Company,Contact Number,Date of Joining\nNew A9,A9,9000000001,2026-05-01\n'
        upload = SimpleUploadedFile('a9.csv', content.encode('utf-8'), content_type='text/csv')

        response = self.post_import(upload, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.filter(company=self.tss_company).count(), 1)
        self.assertEqual(Employee.objects.filter(company=self.a9_company).count(), 1)
        self.assertEqual(Employee.objects.get(company=self.tss_company).first_name, 'Existing')
        self.assertEqual(Employee.objects.get(company=self.a9_company).first_name, 'New')

    def test_import_matches_site_dropdown_label_with_company_prefix(self):
        branch = Branch.objects.create(company=self.company, name='Pondicherry', code='MSA-BR-001')
        client = Client.objects.create(company=self.company, branch=branch, name='Head Office', code='MSA-CL-001')
        site = Site.objects.create(company=self.company, branch=branch, client=client, name='Head Office', code='MSA-SITE-001')
        content = (
            'First Name,Company,Site Name,Designation,Date of Joining\n'
            'Raja,MSA,MSA / HEAD OFFICE,Security Guard,2026-05-01\n'
        )
        upload = SimpleUploadedFile('employees.csv', content.encode('utf-8'), content_type='text/csv')

        response = self.post_import(upload, follow=True)

        self.assertEqual(response.status_code, 200)
        employee = Employee.objects.get(first_name='Raja')
        self.assertEqual(employee.site, site)
        self.assertEqual(employee.branch, branch)
        self.assertEqual(Site.objects.filter(company=self.company, name__iexact='MSA / HEAD OFFICE').count(), 0)

    def test_import_keeps_employee_data_when_application_form_generation_fails(self):
        content = 'First Name,Company,Contact Number\nLakshmi,MSA,8888888888\n'
        upload = SimpleUploadedFile('employees.csv', content.encode('utf-8'), content_type='text/csv')

        with patch('employees.views.generate_employee_application_form', side_effect=RuntimeError('PDF failed')):
            response = self.post_import(upload, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Employee.objects.count(), 1)
        self.assertEqual(Employee.objects.first().first_name, 'Lakshmi')
        messages = [str(message) for message in get_messages(response.wsgi_request)]
        self.assertTrue(any('Employee import completed: 1 created, 0 updated' in message for message in messages))
        self.assertTrue(any('application form(s) could not be generated' in message for message in messages))
