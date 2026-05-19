import csv
import logging
import mimetypes
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import TextIOWrapper
from pathlib import Path
from zipfile import BadZipFile

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core.files import File
from django.db import DataError, DatabaseError, IntegrityError, transaction
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView, View
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .forms import EmployeeForm
from .models import Employee, EmploymentMovement
from .document_storage import (
    get_employee_aadhaar_document_bytes,
    get_employee_photo_bytes,
    store_employee_aadhaar_document,
    store_employee_photo,
)
from organization.display import clean_site_name, site_display_name, unique_site_ids
from organization.models import Branch, Client, Company, Designation, FieldOfficer, Site
from reports.application_forms import (
    APPLICATION_TEMPLATE_COMPANY_CODES,
    backfill_employee_application_forms,
    generate_employee_application_form,
)


logger = logging.getLogger(__name__)


class EmployeeListView(LoginRequiredMixin, ListView):
    model = Employee
    template_name = 'employees/employee_list.html'
    context_object_name = 'employees'
    paginate_by = 25
    search_stop_words = {'in', 'at', 'for', 'the'}

    def get_queryset(self):
        queryset = super().get_queryset().select_related('company', 'site', 'branch', 'field_officer').prefetch_related(
            'movements__site'
        )
        search = self.request.GET.get('q')
        company = self.request.GET.get('company')
        site = self.request.GET.get('site')
        status = self.request.GET.get('status')
        if search:
            queryset = self.apply_search(queryset, search)
        if company:
            queryset = queryset.filter(company_id=company)
        if site:
            selected_site = Site.objects.filter(pk=site).only('pk', 'company_id').first()
            if selected_site:
                site_ids = self.matching_site_ids(selected_site)
                queryset = queryset.filter(company_id=selected_site.company_id).filter(
                    Q(site_id__in=site_ids) | Q(movements__site_id__in=site_ids)
                ).distinct()
            else:
                queryset = queryset.none()
        if status:
            queryset = queryset.filter(status=status)
        return queryset

    def apply_search(self, queryset, search):
        terms = [term for term in str(search).split() if term.casefold() not in self.search_stop_words]
        if not terms:
            terms = [search]
        for term in terms:
            queryset = queryset.filter(
                Q(first_name__icontains=term)
                | Q(last_name__icontains=term)
                | Q(employee_code__icontains=term)
                | Q(email__icontains=term)
                | Q(aadhaar_number__icontains=term)
                | Q(bank_account_number__icontains=term)
                | Q(company__code__icontains=term)
                | Q(company__name__icontains=term)
                | Q(site__name__icontains=term)
                | Q(site__client__name__icontains=term)
                | Q(movements__site__name__icontains=term)
                | Q(movements__site__client__name__icontains=term)
            ).distinct()
        return queryset

    def matching_site_ids(self, selected_site):
        selected_site = (
            Site.objects.filter(pk=selected_site.pk)
            .select_related('company', 'client')
            .first()
        )
        if not selected_site:
            return []
        selected_label = site_display_name(selected_site).strip().casefold()
        matches = []
        for site in Site.objects.filter(company_id=selected_site.company_id).select_related('company', 'client'):
            if site_display_name(site).strip().casefold() == selected_label:
                matches.append(site.pk)
        return matches or [selected_site.pk]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        backfill_employee_application_forms(context['employees'])
        context['statuses'] = Employee.Status.choices
        context['selected_company'] = self.request.GET.get('company', '')
        context['selected_site'] = self.request.GET.get('site', '')
        context['selected_status'] = self.request.GET.get('status', '')
        context['search_query'] = self.request.GET.get('q', '')
        context['companies'] = (
            Employee._meta.get_field('company').remote_field.model.objects.filter(is_active=True).order_by('name')
        )
        site_queryset = Site.objects.select_related('company', 'client').order_by('company__code', 'name', 'pk')
        context['sites'] = [
            {'pk': site.pk, 'label': site_display_name(site)}
            for site in Site.objects.filter(pk__in=unique_site_ids(site_queryset)).select_related('company', 'client')
        ]
        context['application_template_company_codes'] = APPLICATION_TEMPLATE_COMPANY_CODES
        return context


class EmployeeDetailView(LoginRequiredMixin, DetailView):
    model = Employee
    template_name = 'employees/employee_detail.html'
    context_object_name = 'employee'

    def get_queryset(self):
        return super().get_queryset().select_related('company', 'site', 'branch', 'field_officer').prefetch_related(
            'movements__site'
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['application_template_company_codes'] = APPLICATION_TEMPLATE_COMPANY_CODES
        return context


class EmployeeCreateView(LoginRequiredMixin, CreateView):
    model = Employee
    form_class = EmployeeForm
    template_name = 'employees/employee_form.html'
    success_url = reverse_lazy('employee-list')


class EmployeeUpdateView(LoginRequiredMixin, UpdateView):
    model = Employee
    form_class = EmployeeForm
    template_name = 'employees/employee_form.html'
    success_url = reverse_lazy('employee-list')


class EmployeeDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        name = employee.full_name or employee.employee_code
        employee.delete()
        messages.success(request, f'Employee {name} deleted successfully.')
        return redirect('employee-list')


class EmployeePhotoView(LoginRequiredMixin, View):
    def get(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        content = get_employee_photo_bytes(employee)
        if not content:
            raise Http404('Employee photo not found.')
        return HttpResponse(content, content_type=employee.photo_content_type or 'image/jpeg')


class EmployeeAadhaarDocumentView(LoginRequiredMixin, View):
    def get(self, request, pk):
        employee = get_object_or_404(Employee, pk=pk)
        content = get_employee_aadhaar_document_bytes(employee)
        if not content:
            raise Http404('Employee Aadhaar document not found.')
        response = HttpResponse(content, content_type=employee.aadhaar_document_content_type or 'application/octet-stream')
        if employee.aadhaar_document_name:
            response['Content-Disposition'] = f'inline; filename="{employee.aadhaar_document_name}"'
        return response


class EmployeeImportView(LoginRequiredMixin, View):
    field_aliases = {
        'employee_code': {'employee code', 'employee id', 'emp code', 'emp id', 'employee no', 'employee number', 'staff id', 'staff code', 'code'},
        'first_name': {'first name', 'name', 'employee name', 'full name', 'employee full name', 'worker name', 'staff name'},
        'middle_name': {'middle name'},
        'last_name': {'last name', 'surname', 'family name'},
        'father_or_husband_name': {'father/husband name', 'father or husband name', 'father name', 'husband name'},
        'company': {'company', 'company code', 'agency', 'organization', 'organisation'},
        'branch': {'office branch', 'organization branch', 'organisation branch', 'employee branch'},
        'site': {'site', 'site name', 'work location', 'location', 'posting location', 'client location', 'city'},
        'field_officer': {'field officer', 'fo'},
        'designation': {'designation', 'post', 'position', 'job title'},
        'date_of_joining': {'doj', 'date of joining', 'joining date'},
        'date_of_rejoining': {'date of rejoining', 'rejoining date'},
        'date_of_exit': {'date of exit', 'exit date'},
        'contact_number': {'contact number', 'mobile', 'mobile number', 'phone', 'phone number', 'contact no', 'mobile no'},
        'email': {'email', 'email id', 'official email id', 'official email', 'mail id', 'e mail'},
        'emergency_number': {'emergency number', 'emergency contact'},
        'permanent_address': {'permanent address', 'permanent address line', 'native address'},
        'current_address': {'current address', 'residence address', 'address', 'present address'},
        'date_of_birth': {'dob', 'date of birth'},
        'nominee_name': {'nominee', 'nominee name'},
        'relationship': {'relationship', 'nominee relationship'},
        'experience': {'experience'},
        'qualification': {'qualification'},
        'photo': {'photo', 'photo file', 'employee photo', 'image', 'employee image'},
        'aadhaar_number': {'aadhaar', 'aadhaar number', 'aadhar', 'aadhar number'},
        'aadhaar_document': {'aadhaar document', 'aadhar document', 'aadhaar photo', 'aadhar photo', 'aadhaar card photo', 'aadhar card photo'},
        'pf_uan': {'pf uan', 'uan', 'pf'},
        'esi_ip': {'esi ip', 'esi'},
        'professional_tax_applicable': {'pt applicable', 'professional tax applicable'},
        'professional_tax_amount': {'pt amount', 'professional tax amount'},
        'bank_name': {'bank name', 'bank'},
        'bank_account_number': {'bank account number', 'account number', 'account no', 'bank account no', 'bene account no', 'beneficiary account number'},
        'bank_ifsc': {'bank ifsc', 'ifsc', 'ifsc code'},
        'bank_branch_name': {'bank branch name', 'bank branch', 'branch', 'branch name', 'bank branch city'},
        'bank_account_holder_name': {'bank account holder name', 'account holder', 'bene name', 'beneficiary name'},
        'bank_verified': {'bank verified'},
        'hr_verified': {'hr verified'},
        'second_level_authorized': {'second level authorized', 'authorized'},
        'status': {'status'},
        'notes': {'notes', 'remarks'},
    }

    def get(self, request, *args, **kwargs):
        messages.info(request, 'Use the upload button on Employee Master Data to import an employee sheet.')
        return redirect('employee-list')

    def post(self, request, *args, **kwargs):
        try:
            return self.import_employees(request)
        except Exception:
            logger.exception('Unexpected employee import failure')
            messages.error(
                request,
                'Employee import could not be completed. Please check the sheet and try again. The issue was recorded for review.',
            )
            return redirect('employee-list')

    def import_employees(self, request):
        uploads = request.FILES.getlist('employee_file')
        if not uploads:
            messages.error(request, 'Choose one or more employee Excel or CSV files to upload.')
            return redirect('employee-list')

        totals = {
            'created': 0,
            'updated': 0,
            'skipped': 0,
            'empty': 0,
            'application_form_failures': 0,
            'large_import_forms_skipped': False,
        }
        file_summaries = []
        all_errors = []
        for upload in uploads:
            result = self.import_employee_file(upload)
            for key in ('created', 'updated', 'skipped', 'empty'):
                totals[key] += result[key]
            if result['application_form_failures'] is None:
                totals['large_import_forms_skipped'] = True
            else:
                totals['application_form_failures'] += result['application_form_failures']
            all_errors.extend(result['errors'])
            file_summaries.append(
                f"{upload.name}: {result['created']} created, {result['updated']} updated, {result['skipped']} skipped"
            )

        if totals['created'] or totals['updated']:
            messages.success(
                request,
                f"Employee import completed: {totals['created']} created, {totals['updated']} updated across {len(uploads)} file(s).",
            )
            messages.info(request, '; '.join(file_summaries[:4]))
        if totals['skipped']:
            messages.warning(request, f"{totals['skipped']} row(s) skipped. {'; '.join(all_errors[:3])}")
        if totals['large_import_forms_skipped']:
            messages.info(
                request,
                'Application forms were not generated during this large import. They will be created when employees are viewed.',
            )
        elif totals['application_form_failures']:
            messages.warning(
                request,
                f"{totals['application_form_failures']} application form(s) could not be generated. Employee data was still imported.",
            )
        if not totals['created'] and not totals['updated'] and not totals['skipped']:
            if totals['empty']:
                messages.warning(request, 'No employee rows with data were found in the uploaded file(s).')
            else:
                messages.warning(request, 'No employee rows were found in the uploaded file(s).')
        return redirect('employee-list')

    def import_employee_file(self, upload):
        try:
            rows = self.read_rows(upload)
        except ValueError as exc:
            return {
                'created': 0,
                'updated': 0,
                'skipped': 1,
                'empty': 0,
                'errors': [f'{upload.name}: {exc}'],
                'application_form_failures': 0,
            }
        except Exception:
            logger.exception('Unexpected employee import read error for %s', getattr(upload, 'name', 'uploaded file'))
            return {
                'created': 0,
                'updated': 0,
                'skipped': 1,
                'empty': 0,
                'errors': [f'{upload.name}: the file could not be read. Upload a valid .xlsx, .xlsm, or .csv file.'],
                'application_form_failures': 0,
            }

        created = updated = skipped = empty = 0
        errors = []
        imported_employee_ids = []
        normalized_rows = []
        for row_number, raw_row in rows:
            try:
                data = self.normalize_row(raw_row)
            except Exception:
                logger.exception('Unexpected employee import normalization error on row %s', row_number)
                skipped += 1
                errors.append(f'Row {row_number}: could not be read. Please check the row values.')
                continue
            if not any(data.values()):
                empty += 1
                continue
            normalized_rows.append((row_number, data))

        self.prepare_import_cache(normalized_rows)
        try:
            for row_number, data in normalized_rows:
                try:
                    employee, was_created = self.upsert_employee(data)
                except (ValueError, ValidationError, IntegrityError, DataError, DatabaseError) as exc:
                    skipped += 1
                    errors.append(f'Row {row_number}: {self.readable_error(exc)}')
                    continue
                except Exception:
                    logger.exception('Unexpected employee import error on row %s', row_number)
                    skipped += 1
                    errors.append(f'Row {row_number}: could not be imported. Please check the row values.')
                    continue
                imported_employee_ids.append(employee.pk)
                created += 1 if was_created else 0
                updated += 0 if was_created else 1
        finally:
            self.clear_import_cache()

        application_form_failures = self.refresh_application_forms(imported_employee_ids)
        return {
            'created': created,
            'updated': updated,
            'skipped': skipped,
            'empty': empty,
            'errors': [f'{upload.name} row: {error}' for error in errors],
            'application_form_failures': application_form_failures,
        }

    def prepare_import_cache(self, normalized_rows):
        data_rows = [data for _, data in normalized_rows]
        self._company_lookup = self.build_company_lookup()
        self._default_company = self.default_company()
        self._branch_lookup = self.build_branch_lookup()
        self._field_officer_lookup = self.build_field_officer_lookup()
        self._site_lookup = self.build_site_lookup()
        self._designation_cache = {
            (designation.company_id, self.clean_header(designation.name))
            for designation in Designation.objects.only('company_id', 'name')
        }
        self._existing_employee_lookup = self.build_existing_employee_lookup(data_rows)
        self._employee_code_sequences = self.build_employee_code_sequences()

    def clear_import_cache(self):
        for attr in (
            '_company_lookup',
            '_default_company',
            '_branch_lookup',
            '_field_officer_lookup',
            '_site_lookup',
            '_designation_cache',
            '_existing_employee_lookup',
            '_employee_code_sequences',
        ):
            if hasattr(self, attr):
                delattr(self, attr)

    def build_company_lookup(self):
        lookup = {}
        aliases = {
            'thirumalai security agency': 'TSA',
            'thirumalai security service': 'TSA',
            'thirumalai security services': 'TSA',
            'tss': 'TSA',
            'tsa': 'TSA',
            'monisha security agency': 'MSA',
            'msa': 'MSA',
            'a9 security and allied services': 'A9',
            'a9': 'A9',
        }
        companies = list(Company.objects.all())
        by_code = {self.clean_header(company.code): company for company in companies}
        for company in companies:
            lookup[self.clean_header(company.code)] = company
            lookup[self.clean_header(company.name)] = company
        for alias, code in aliases.items():
            company = by_code.get(self.clean_header(code))
            if company:
                lookup[alias] = company
        return lookup

    def build_branch_lookup(self):
        lookup = {}
        for branch in Branch.objects.select_related('company'):
            keys = {
                self.clean_header(branch.code),
                self.clean_header(branch.name),
                self.clean_header(branch.display_name),
            }
            for key in keys:
                if key:
                    lookup[(branch.company_id, key)] = branch
                    lookup.setdefault((None, key), branch)
        return lookup

    def add_branch_to_lookup(self, branch):
        lookup = getattr(self, '_branch_lookup', None)
        if lookup is None:
            return
        keys = {
            self.clean_header(branch.code),
            self.clean_header(branch.name),
            self.clean_header(branch.display_name),
        }
        for key in keys:
            if key:
                lookup[(branch.company_id, key)] = branch
                lookup.setdefault((None, key), branch)

    def build_field_officer_lookup(self):
        lookup = {}
        for field_officer in FieldOfficer.objects.only('id', 'company_id', 'name'):
            key = self.clean_header(field_officer.name)
            if key:
                lookup[(field_officer.company_id, key)] = field_officer
        return lookup

    def build_site_lookup(self):
        lookup = {}
        for site in Site.objects.select_related('client', 'branch', 'field_officer'):
            keys = {
                self.clean_header(site.code),
                self.clean_header(site.name),
                self.clean_header(site.client.name if site.client_id else ''),
                self.clean_header(clean_site_name(site)),
                self.clean_header(site_display_name(site)),
                self.clean_header(site_display_name(site, include_company_for_duplicates=False)),
            }
            company_code = (site.company.code if site.company_id and site.company else '').strip()
            for key in list(keys):
                keys.add(self.clean_site_import_name(key, company_code))
            for key in keys:
                if key:
                    lookup[(site.company_id, key)] = site
        return lookup

    def add_site_to_lookup(self, site):
        lookup = getattr(self, '_site_lookup', None)
        if lookup is None:
            return
        keys = {
            self.clean_header(site.code),
            self.clean_header(site.name),
            self.clean_header(site.client.name if site.client_id else ''),
            self.clean_header(clean_site_name(site)),
            self.clean_header(site_display_name(site)),
            self.clean_header(site_display_name(site, include_company_for_duplicates=False)),
        }
        company_code = (site.company.code if site.company_id and site.company else '').strip()
        for key in list(keys):
            keys.add(self.clean_site_import_name(key, company_code))
        for key in keys:
            if key:
                lookup[(site.company_id, key)] = site

    def build_existing_employee_lookup(self, data_rows):
        lookup = {}
        employee_codes = {data.get('employee_code') for data in data_rows if data.get('employee_code')}
        aadhaar_numbers = {data.get('aadhaar_number') for data in data_rows if data.get('aadhaar_number')}
        bank_accounts = {data.get('bank_account_number') for data in data_rows if data.get('bank_account_number')}
        emails = {data.get('email') for data in data_rows if data.get('email')}
        contact_numbers = {data.get('contact_number') for data in data_rows if data.get('contact_number')}
        query = Q()
        if employee_codes:
            query |= Q(employee_code__in=employee_codes)
        if aadhaar_numbers:
            query |= Q(aadhaar_number__in=aadhaar_numbers)
        if bank_accounts:
            query |= Q(bank_account_number__in=bank_accounts)
        if emails:
            query |= Q(email__in=emails)
        if contact_numbers:
            query |= Q(contact_number__in=contact_numbers)
        if not query:
            return lookup
        employees = Employee.objects.filter(query).select_related('company')
        for employee in employees:
            company_id = employee.company_id
            if employee.employee_code:
                lookup[('employee_code', company_id, employee.employee_code.lower())] = employee
            if employee.aadhaar_number:
                lookup[('aadhaar_number', company_id, employee.aadhaar_number)] = employee
            if employee.bank_account_number:
                lookup[('bank_account_number', company_id, employee.bank_account_number)] = employee
            if employee.email:
                lookup[('email', company_id, employee.email.lower())] = employee
            if employee.contact_number:
                lookup[('contact_number', company_id, employee.contact_number)] = employee
        return lookup

    def add_employee_to_lookup(self, employee):
        lookup = getattr(self, '_existing_employee_lookup', None)
        if lookup is None:
            return
        company_id = employee.company_id
        if employee.employee_code:
            lookup[('employee_code', company_id, employee.employee_code.lower())] = employee
        if employee.aadhaar_number:
            lookup[('aadhaar_number', company_id, employee.aadhaar_number)] = employee
        if employee.bank_account_number:
            lookup[('bank_account_number', company_id, employee.bank_account_number)] = employee
        if employee.email:
            lookup[('email', company_id, employee.email.lower())] = employee
        if employee.contact_number:
            lookup[('contact_number', company_id, employee.contact_number)] = employee

    def build_employee_code_sequences(self):
        sequences = {}
        for company in Company.objects.all():
            prefix = f'{Employee.employee_code_prefix(company)}-'
            last_employee = (
                Employee.objects.filter(employee_code__startswith=prefix)
                .order_by('employee_code')
                .only('employee_code')
                .last()
            )
            next_number = 1
            if last_employee:
                try:
                    next_number = int(last_employee.employee_code.split('-')[-1]) + 1
                except (TypeError, ValueError):
                    next_number = Employee.objects.filter(company=company).count() + 1
            sequences[company.pk] = next_number
        return sequences

    def next_employee_code(self, company):
        sequences = getattr(self, '_employee_code_sequences', None)
        if sequences is None:
            return Employee.generate_employee_code(company)
        next_number = sequences.get(company.pk, 1)
        sequences[company.pk] = next_number + 1
        return f'{Employee.employee_code_prefix(company)}-{next_number:05d}'

    def read_rows(self, upload):
        name = upload.name.lower()
        if name.endswith('.csv'):
            try:
                wrapper = TextIOWrapper(upload.file, encoding='utf-8-sig')
                return self.rows_from_matrix(list(csv.reader(wrapper)))
            except (csv.Error, UnicodeDecodeError) as exc:
                raise ValueError('The CSV file could not be read. Please save it as UTF-8 CSV and try again.') from exc
        if name.endswith(('.xlsx', '.xlsm')):
            workbook = None
            try:
                workbook = load_workbook(upload, data_only=True, read_only=True)
            except (BadZipFile, InvalidFileException, OSError) as exc:
                raise ValueError('The Excel file could not be read. Please upload a valid .xlsx or .xlsm file.') from exc
            try:
                matrices = [list(sheet.iter_rows(values_only=True)) for sheet in workbook.worksheets]
                rows = [row for matrix in matrices for row in matrix]
                if not rows:
                    raise ValueError('The Excel file is empty.')
                return self.rows_from_matrix(rows)
            finally:
                workbook.close()
        raise ValueError('Upload a .xlsx, .xlsm, or .csv employee sheet.')

    def rows_from_matrix(self, rows):
        header_index, headers = self.detect_header_row(rows)
        if header_index is None:
            raise ValueError('The uploaded file has no recognizable employee header row.')
        imported_rows = []
        for index, row in enumerate(rows[header_index + 1:], start=header_index + 2):
            imported_rows.append(
                (index, {headers[col_index]: value for col_index, value in enumerate(row) if col_index < len(headers)})
            )
        return imported_rows

    def detect_header_row(self, rows):
        best_index = None
        best_headers = []
        best_score = 0
        for index, row in enumerate(rows[:30]):
            headers = [self.clean_header(value) for value in row]
            score = sum(1 for header in headers if self.field_for_header(header))
            has_employee_identity = any(
                self.field_for_header(header) in {'employee_code', 'first_name', 'contact_number', 'email'}
                for header in headers
            )
            if has_employee_identity and score > best_score:
                best_index = index
                best_headers = headers
                best_score = score
        if best_score < 2:
            return None, []
        return best_index, best_headers

    def normalize_row(self, row):
        normalized = {field_name: '' for field_name in self.field_aliases}
        source = {self.clean_header(key): value for key, value in row.items() if key}
        for header, source_value in source.items():
            field_name = self.field_for_header(header)
            if field_name and not normalized[field_name] and source_value not in (None, ''):
                normalized[field_name] = self.clean_value(source_value)
        normalized = self.combine_name_parts(normalized)
        return normalized

    def upsert_employee(self, data):
        company = self.resolve_company(data.get('company')) or self.infer_company_from_employee_code(
            data.get('employee_code')
        ) or self.default_company()
        if not company:
            raise ValueError('company is required or could not be matched.')

        lookup = self.find_existing_employee(data, company)
        employee = lookup or Employee(company=company)
        employee.company = company
        self.assign_text_fields(employee, data)
        imported_branch = self.resolve_branch(data.get('branch'), company)
        if imported_branch or data.get('branch') or lookup is None:
            employee.branch = imported_branch
        if data.get('field_officer') or lookup is None:
            employee.field_officer = self.resolve_field_officer(data.get('field_officer'), company)
        imported_site = self.resolve_site(data.get('site'), company, employee.branch)
        if imported_site or data.get('site') or lookup is None:
            employee.site = imported_site
        if employee.site:
            employee.branch = employee.branch or employee.site.branch
            employee.field_officer = employee.field_officer or employee.site.field_officer
        employee.designation = data.get('designation') or employee.designation or 'Security Guard'
        employee.date_of_joining = self.parse_date(data.get('date_of_joining')) or employee.date_of_joining or date.today()
        for field_name in ('date_of_rejoining', 'date_of_exit', 'date_of_birth'):
            if data.get(field_name):
                setattr(employee, field_name, self.parse_date(data.get(field_name)))
        for field_name in ('professional_tax_applicable', 'bank_verified', 'hr_verified', 'second_level_authorized'):
            if data.get(field_name):
                setattr(employee, field_name, self.parse_bool(data.get(field_name)))
        if data.get('professional_tax_amount'):
            employee.professional_tax_amount = self.parse_decimal(data.get('professional_tax_amount'))
        employee.status = self.parse_status(data.get('status')) or employee.status or Employee.Status.ACTIVE
        if not Employee.is_company_employee_code(employee.employee_code, company):
            employee.employee_code = self.next_employee_code(company)
        employee._skip_application_form_sync = True
        try:
            with transaction.atomic():
                self.assign_document_fields(employee, data)
                employee.full_clean()
                employee.save()
                self.ensure_designation(company, employee.designation)
                self.ensure_current_site_assignment(employee, employee.site, employee.designation)
                self.add_employee_to_lookup(employee)
        finally:
            if hasattr(employee, '_skip_application_form_sync'):
                delattr(employee, '_skip_application_form_sync')
        return employee, lookup is None

    def refresh_application_forms(self, employee_ids):
        unique_ids = {employee_id for employee_id in employee_ids if employee_id}
        if len(unique_ids) > 50:
            return None
        failures = 0
        employees = Employee.objects.filter(pk__in=unique_ids).select_related('company')
        for employee in employees:
            try:
                generate_employee_application_form(employee, save=True)
            except Exception:
                failures += 1
                logger.exception('Application form generation failed after employee import for employee %s', employee.pk)
        return failures

    def assign_text_fields(self, employee, data):
        for field_name in (
            'first_name',
            'last_name',
            'father_or_husband_name',
            'contact_number',
            'email',
            'emergency_number',
            'permanent_address',
            'current_address',
            'nominee_name',
            'relationship',
            'experience',
            'qualification',
            'aadhaar_number',
            'pf_uan',
            'esi_ip',
            'bank_name',
            'bank_account_number',
            'bank_ifsc',
            'bank_branch_name',
            'bank_account_holder_name',
            'notes',
        ):
            if data.get(field_name):
                setattr(employee, field_name, data[field_name])
        if not employee.first_name and data.get('bank_account_holder_name'):
            employee.first_name = data['bank_account_holder_name']
        if not employee.first_name:
            raise ValueError('employee name is required.')

    def assign_document_fields(self, employee, data):
        document_fields = (
            ('photo', store_employee_photo),
            ('aadhaar_document', store_employee_aadhaar_document),
        )
        for field_name, storage_func in document_fields:
            value = data.get(field_name)
            if not value:
                continue
            file_path = self.resolve_document_path(value)
            if not file_path:
                continue
            with file_path.open('rb') as handle:
                uploaded_file = File(handle, name=file_path.name)
                uploaded_file.content_type = mimetypes.guess_type(file_path.name)[0] or 'application/octet-stream'
                storage_func(employee, uploaded_file)

    def resolve_document_path(self, value):
        raw_path = str(value or '').strip().strip('"')
        if not raw_path or raw_path.lower().startswith(('http://', 'https://')):
            return None
        candidates = [Path(raw_path)]
        if not candidates[0].is_absolute():
            candidates.extend([Path.cwd() / raw_path, Path.cwd() / 'media' / raw_path])
        for candidate in candidates:
            try:
                resolved = candidate.expanduser().resolve()
            except OSError:
                continue
            if resolved.is_file():
                return resolved
        return None

    def find_existing_employee(self, data, company):
        lookup = getattr(self, '_existing_employee_lookup', None)
        company_id = company.pk
        if lookup is not None:
            if data.get('employee_code'):
                employee = lookup.get(('employee_code', company_id, data['employee_code'].lower()))
                if employee:
                    return employee
            if data.get('aadhaar_number'):
                employee = lookup.get(('aadhaar_number', company_id, data['aadhaar_number']))
                if employee:
                    return employee
            if data.get('bank_account_number'):
                employee = lookup.get(('bank_account_number', company_id, data['bank_account_number']))
                if employee:
                    return employee
            if data.get('email'):
                employee = lookup.get(('email', company_id, data['email'].lower()))
                if employee:
                    return employee
            if data.get('contact_number'):
                employee = lookup.get(('contact_number', company_id, data['contact_number']))
                if employee:
                    return employee
        if data.get('employee_code'):
            employee = Employee.objects.filter(company=company, employee_code__iexact=data['employee_code']).first()
            if employee:
                return employee
        if data.get('aadhaar_number'):
            employee = Employee.objects.filter(company=company, aadhaar_number=data['aadhaar_number']).first()
            if employee:
                return employee
        if data.get('bank_account_number'):
            employee = Employee.objects.filter(company=company, bank_account_number=data['bank_account_number']).first()
            if employee:
                return employee
        if data.get('email'):
            employee = Employee.objects.filter(company=company, email__iexact=data['email']).first()
            if employee:
                return employee
        if data.get('contact_number'):
            employee = Employee.objects.filter(company=company, contact_number=data['contact_number']).first()
            if employee:
                return employee
        return None

    def default_company(self):
        if hasattr(self, '_default_company'):
            return self._default_company
        preferred = Company.objects.filter(code__iexact='MSA').first() or Company.objects.filter(
            name__icontains='Monisha'
        ).first()
        if preferred:
            return preferred
        active_companies = Company.objects.filter(is_active=True)
        if active_companies.count() == 1:
            return active_companies.first()
        return Company.objects.first()

    def resolve_company(self, value):
        if not value:
            return None
        normalized = self.clean_header(value)
        company_lookup = getattr(self, '_company_lookup', None)
        if company_lookup is not None:
            return company_lookup.get(normalized)
        aliases = {
            'thirumalai security agency': 'TSA',
            'thirumalai security service': 'TSA',
            'thirumalai security services': 'TSA',
            'tss': 'TSA',
            'tsa': 'TSA',
            'monisha security agency': 'MSA',
            'msa': 'MSA',
            'a9 security and allied services': 'A9',
            'a9': 'A9',
        }
        if normalized in aliases:
            return Company.objects.filter(code__iexact=aliases[normalized]).first()
        return Company.objects.filter(code__iexact=value).first() or Company.objects.filter(name__iexact=value).first()

    def infer_company_from_employee_code(self, value):
        code = str(value or '').strip().upper()
        if not code:
            return None
        prefix_map = (
            (r'^T[A-Z-]*\d+', 'TSA'),
            (r'^A[A-Z-]*\d+', 'A9'),
            (r'^M[A-Z-]*\d+', 'MSA'),
        )
        for pattern, company_code in prefix_map:
            if re.match(pattern, code):
                return self.resolve_company(company_code)
        return None

    def resolve_branch(self, value, company):
        if not value:
            return None
        normalized = self.clean_header(value)
        branch_lookup = getattr(self, '_branch_lookup', None)
        if branch_lookup is not None:
            return branch_lookup.get((company.pk, normalized)) or branch_lookup.get((None, normalized))
        branch = Branch.objects.filter(company=company, code__iexact=value).first() or Branch.objects.filter(
            company=company,
            name__iexact=value,
        ).first()
        if branch:
            return branch
        for candidate in Branch.objects.filter(company=company):
            if self.clean_header(candidate.display_name) == normalized:
                return candidate
        for candidate in Branch.objects.all():
            if self.clean_header(candidate.display_name) == normalized:
                return candidate
        branch = Branch.objects.create(company=company, name=str(value).strip())
        self.add_branch_to_lookup(branch)
        return branch

    def resolve_field_officer(self, value, company):
        if not value:
            return None
        lookup = getattr(self, '_field_officer_lookup', None)
        if lookup is not None:
            return lookup.get((company.pk, self.clean_header(value)))
        return FieldOfficer.objects.filter(company=company, name__iexact=value).first()

    def resolve_site(self, value, company, branch=None):
        if not value:
            return None
        normalized = self.clean_header(value)
        normalized_without_company = self.clean_site_import_name(normalized, company.code)
        lookup = getattr(self, '_site_lookup', None)
        if lookup is not None:
            return lookup.get((company.pk, normalized)) or lookup.get((company.pk, normalized_without_company))
        site_name = self.strip_company_prefix(value, company.code)
        site = Site.objects.filter(company=company, code__iexact=value).first() or Site.objects.filter(
            company=company,
            name__iexact=site_name,
        ).first() or Site.objects.filter(company=company, client__name__iexact=site_name).first()
        if site:
            return site
        return self.create_site_from_import(site_name, company, branch)

    def create_site_from_import(self, value, company, branch=None):
        name = self.strip_company_prefix(value, company.code)
        if not name:
            return None
        branch = branch or Branch.objects.filter(company=company, is_active=True).order_by('pk').first()
        client_code_base = re.sub(r'[^A-Z0-9]+', '-', name.upper()).strip('-')[:18] or 'CLIENT'
        client_code = f'{company.code}-{client_code_base}'
        client, _ = Client.objects.get_or_create(
            company=company,
            name=name,
            defaults={'branch': branch, 'code': self.unique_client_code(client_code)},
        )
        site, _ = Site.objects.get_or_create(
            company=company,
            client=client,
            name=name,
            defaults={'branch': branch, 'field_officer': None},
        )
        self.add_site_to_lookup(site)
        return site

    def strip_company_prefix(self, value, company_code):
        name = str(value or '').strip()
        code = str(company_code or '').strip()
        if not name or not code:
            return name
        for separator in (' / ', '/', ' - ', '-', ':'):
            prefix = f'{code}{separator}'
            if name.casefold().startswith(prefix.casefold()):
                return name[len(prefix):].strip()
        return name

    def clean_site_import_name(self, value, company_code):
        normalized = self.clean_header(value)
        code = self.clean_header(company_code)
        if not normalized or not code:
            return normalized
        prefix = f'{code} '
        if normalized.startswith(prefix):
            return normalized[len(prefix):].strip()
        return normalized

    def unique_client_code(self, base_code):
        code = base_code[:30]
        if not Client.objects.filter(code=code).exists():
            return code
        for index in range(1, 1000):
            suffix = f'-{index}'
            candidate = f'{base_code[:30 - len(suffix)]}{suffix}'
            if not Client.objects.filter(code=candidate).exists():
                return candidate
        return base_code[:24]

    def ensure_designation(self, company, designation):
        if not designation:
            return
        cache = getattr(self, '_designation_cache', None)
        key = (company.pk, self.clean_header(designation))
        if cache is not None:
            if key not in cache:
                Designation.objects.get_or_create(company=company, name=designation)
                cache.add(key)
            return
        Designation.objects.get_or_create(company=company, name=designation)

    def ensure_current_site_assignment(self, employee, site, designation):
        if not site:
            return
        EmploymentMovement.objects.filter(
            employee=employee,
            to_date__isnull=True,
        ).exclude(site=site).update(to_date=employee.date_of_joining)
        movement, _ = EmploymentMovement.objects.get_or_create(
            employee=employee,
            site=site,
            to_date__isnull=True,
            defaults={'from_date': employee.date_of_joining},
        )
        updates = []
        if designation and movement.designation != designation:
            movement.designation = designation
            updates.append('designation')
        if not movement.from_date:
            movement.from_date = employee.date_of_joining
            updates.append('from_date')
        if updates:
            movement.save(update_fields=updates)

    def clean_header(self, value):
        value = re.sub(r'\([^)]*\)', '', str(value or '').strip().lower())
        value = value.replace('_', ' ').replace('/', ' ')
        value = re.sub(r'[^a-z0-9]+', ' ', value)
        return re.sub(r'\s+', ' ', value).strip()

    def clean_value(self, value):
        if value is None:
            return ''
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, float) and value.is_integer():
            return str(int(value))
        if isinstance(value, str):
            return value.strip()
        return str(value).strip()

    def field_for_header(self, header):
        if not header:
            return ''
        return self.field_alias_lookup().get(header, '')

    @classmethod
    def field_alias_lookup(cls):
        lookup = getattr(cls, '_field_alias_lookup', None)
        if lookup is None:
            lookup = {}
            cleaner = cls()
            for field_name, aliases in cls.field_aliases.items():
                for alias in aliases:
                    lookup[cleaner.clean_header(alias)] = field_name
            cls._field_alias_lookup = lookup
        return lookup

    def combine_name_parts(self, data):
        middle_name = data.pop('middle_name', '')
        if middle_name:
            if data.get('last_name'):
                data['first_name'] = f"{data.get('first_name', '')} {middle_name}".strip()
            else:
                data['last_name'] = middle_name
        if data.get('first_name') and not data.get('last_name'):
            parts = str(data['first_name']).split()
            if len(parts) > 1:
                data['first_name'] = parts[0]
                data['last_name'] = ' '.join(parts[1:])
        return data

    def parse_date(self, value):
        if not value:
            return None
        if isinstance(value, date):
            return value
        value = str(value).strip()
        for fmt in ('%Y-%m-%d', '%Y-%m-%d %H:%M:%S', '%d-%m-%Y', '%d/%m/%Y', '%m/%d/%Y', '%d.%m.%Y'):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                continue
        return None

    def parse_decimal(self, value):
        try:
            return Decimal(str(value or '0').replace(',', ''))
        except (InvalidOperation, ValueError):
            return Decimal('0')

    def parse_bool(self, value):
        return str(value or '').strip().lower() in {'1', 'yes', 'y', 'true', 'active', 'verified'}

    def parse_status(self, value):
        value = str(value or '').strip().lower()
        label_map = {label.lower(): key for key, label in Employee.Status.choices}
        if value in label_map:
            return label_map[value]
        valid = {choice[0] for choice in Employee.Status.choices}
        return value if value in valid else ''

    def readable_error(self, exc):
        if isinstance(exc, ValidationError):
            if hasattr(exc, 'message_dict'):
                parts = []
                for field_name, messages_for_field in exc.message_dict.items():
                    label = field_name.replace('_', ' ')
                    parts.append(f'{label}: {", ".join(messages_for_field)}')
                return '; '.join(parts)
            return '; '.join(exc.messages)
        text = str(exc).strip()
        if 'UNIQUE constraint failed' in text:
            return 'duplicate employee details found. Please check employee code or other unique values.'
        if 'too long' in text.lower() or 'value too long' in text.lower():
            return 'one or more values are too long for the employee form fields.'
        return text or 'could not be imported. Please check the row values.'
