import shutil
from datetime import date
from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.conf import settings
from django.core.files.storage import default_storage
from django.test import TestCase, override_settings
from django.urls import reverse
from pypdf import PdfReader

from employees.models import Employee
from reports.application_forms import generate_employee_application_form
from organization.models import Branch, Client, Company, Site


class EmployeeApplicationFormTests(TestCase):
    @classmethod
    def setUpClass(cls):
        temp_parent = Path(settings.BASE_DIR) / 'test-results'
        temp_parent.mkdir(exist_ok=True)
        media_root = temp_parent / 'application-form-test-media'
        shutil.rmtree(media_root, ignore_errors=True)
        media_root.mkdir(parents=True, exist_ok=True)
        cls.temp_media_root = str(media_root)
        cls.settings_override = override_settings(MEDIA_ROOT=cls.temp_media_root)
        cls.settings_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.settings_override.disable()
        shutil.rmtree(cls.temp_media_root, ignore_errors=True)

    def setUp(self):
        self.user = get_user_model().objects.create_user(username='tester', password='pass1234')
        self.msa_company, _ = Company.objects.update_or_create(
            code='MSA',
            defaults={'name': 'Monisha Security Agency'},
        )
        self.tsa_company, _ = Company.objects.update_or_create(
            code='TSA',
            defaults={'name': 'Thirumalai Security Service'},
        )
        self.a9_company, _ = Company.objects.update_or_create(
            code='A9',
            defaults={'name': 'A9 Security and Allied Services'},
        )
        self.branch = Branch.objects.create(company=self.msa_company, name='Chennai', code='MSA-BR-001')
        self.client_record = Client.objects.create(
            company=self.msa_company,
            branch=self.branch,
            name='Head Office',
            code='MSA-CL-001',
        )
        self.site = Site.objects.create(
            company=self.msa_company,
            branch=self.branch,
            client=self.client_record,
            name='Head Office',
            code='MSA-SITE-001',
        )

    def create_employee(self, company=None, **overrides):
        company = company or self.msa_company
        data = {
            'company': company,
            'branch': self.branch if company == self.msa_company else None,
            'site': self.site if company == self.msa_company else None,
            'employee_code': overrides.pop('employee_code', f'{company.code}-EMP-0001'),
            'first_name': 'Lakshmi',
            'last_name': 'B',
            'father_or_husband_name': 'Senthil',
            'designation': 'Security Guard',
            'date_of_joining': date(2026, 5, 2),
            'date_of_birth': date(2000, 5, 2),
            'current_address': 'No. 12, Chennai',
            'nominee_name': 'Priya',
            'qualification': 'B.Com',
            'experience': '2 years',
            'contact_number': '9876543210',
            'emergency_number': '9123456780',
            'status': Employee.Status.ACTIVE,
        }
        data.update(overrides)
        return Employee.objects.create(**data)

    def test_monisha_employee_application_form_is_generated_on_save(self):
        employee = self.create_employee()
        employee.refresh_from_db()

        self.assertTrue(employee.application_form.name.endswith('.pdf'))
        self.assertTrue(default_storage.exists(employee.application_form.name))

    def test_application_form_download_returns_pdf_for_monisha_employee(self):
        employee = self.create_employee(employee_code='MSA-EMP-0002')
        Employee.objects.filter(pk=employee.pk).update(application_form='')

        self.client.force_login(self.user)
        response = self.client.get(reverse('employee-application-form', args=[employee.pk]) + '?download=1')
        employee.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertIn('attachment;', response['Content-Disposition'])
        self.assertTrue(employee.application_form.name.endswith('.pdf'))

    def test_application_form_download_returns_pdf_for_thirumalai_employee(self):
        employee = self.create_employee(company=self.tsa_company, employee_code='TSA-EMP-0001')
        Employee.objects.filter(pk=employee.pk).update(application_form='')

        self.client.force_login(self.user)
        response = self.client.get(reverse('employee-application-form', args=[employee.pk]) + '?download=1')
        employee.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(employee.application_form.name.endswith('.pdf'))

    def test_thirumalai_application_form_uses_updated_header_for_tss_codes(self):
        tss_company, _ = Company.objects.update_or_create(
            code='TSS',
            defaults={'name': 'Thirumalai Security Service'},
        )
        employee = self.create_employee(company=tss_company, employee_code='TSS-00001')

        self.client.force_login(self.user)
        response = self.client.get(reverse('employee-application-form', args=[employee.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'No. 97/102, Kamaraj Colony, Ellayamudali Street,')
        self.assertContains(response, 'Korukkupet, Chennai - 600 021')
        self.assertContains(response, '044-2574 2099')
        self.assertContains(response, '9884269996')

        pdf_bytes = generate_employee_application_form(employee, save=False)
        pdf_text = PdfReader(BytesIO(pdf_bytes)).pages[0].extract_text()
        self.assertIn('No. 97/102, Kamaraj Colony, Ellayamudali Street,', pdf_text)
        self.assertIn('Korukkupet, Chennai - 600 021', pdf_text)
        self.assertIn('044-2574 2099', pdf_text)
        self.assertIn('9884269996', pdf_text)

    def test_application_form_download_returns_pdf_for_a9_employee(self):
        employee = self.create_employee(company=self.a9_company, employee_code='A9-EMP-0001')
        Employee.objects.filter(pk=employee.pk).update(application_form='')

        self.client.force_login(self.user)
        response = self.client.get(reverse('employee-application-form', args=[employee.pk]) + '?download=1')
        employee.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(employee.application_form.name.endswith('.pdf'))

    def test_application_form_view_opens_editable_html_for_monisha_employee(self):
        employee = self.create_employee(employee_code='MSA-EMP-0004')

        self.client.force_login(self.user)
        response = self.client.get(reverse('employee-application-form', args=[employee.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/html; charset=utf-8')
        self.assertContains(response, 'ADMISSION FORM')
        self.assertContains(response, 'name="full_name"')
        self.assertContains(response, reverse('employee-application-form', args=[employee.pk]) + '?download=1')

    def test_application_form_edit_updates_employee_and_regenerates_pdf(self):
        employee = self.create_employee(employee_code='MSA-EMP-0005')
        previous_form = employee.application_form.name

        self.client.force_login(self.user)
        response = self.client.post(
            reverse('employee-application-form', args=[employee.pk]),
            {
                'full_name': 'Karthick Kumar',
                'father_or_husband_name': 'Vasudevan',
                'date_of_joining': '2026-03-18',
                'qualification': 'B.E CSE',
                'address': 'No. 15, Chennai',
                'nominee_name': 'Ravi',
                'experience': '1 year',
                'contact_number': '9000000000',
                'emergency_number': '9111111111',
            },
        )
        employee.refresh_from_db()

        self.assertRedirects(response, reverse('employee-application-form', args=[employee.pk]))
        self.assertEqual(employee.full_name, 'Karthick Kumar')
        self.assertEqual(employee.father_or_husband_name, 'Vasudevan')
        self.assertEqual(employee.qualification, 'B.E CSE')
        self.assertTrue(employee.application_form.name.endswith('.pdf'))
        self.assertTrue(default_storage.exists(employee.application_form.name))
        self.assertNotEqual(previous_form, '')

    def test_employee_list_shows_pdf_button_for_supported_application_companies(self):
        msa_employee = self.create_employee(employee_code='MSA-EMP-0003')
        tsa_employee = self.create_employee(
            company=self.tsa_company,
            employee_code='TSA-EMP-0001',
        )
        a9_employee = self.create_employee(
            company=self.a9_company,
            employee_code='A9-EMP-0001',
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse('employee-list'))

        self.assertContains(response, 'Application')
        self.assertContains(response, reverse('employee-update', args=[msa_employee.pk]))
        self.assertContains(response, reverse('employee-detail', args=[msa_employee.pk]))
        self.assertContains(response, reverse('employee-application-form', args=[msa_employee.pk]))
        self.assertContains(response, reverse('employee-application-form', args=[msa_employee.pk]) + '?download=1')
        self.assertContains(response, reverse('employee-application-form', args=[tsa_employee.pk]))
        self.assertContains(response, reverse('employee-application-form', args=[tsa_employee.pk]) + '?download=1')
        self.assertContains(response, reverse('employee-application-form', args=[a9_employee.pk]))
        self.assertContains(response, reverse('employee-application-form', args=[a9_employee.pk]) + '?download=1')
        self.assertNotContains(response, 'Pending template')
