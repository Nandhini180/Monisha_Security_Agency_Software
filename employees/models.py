from django.db import models
from django.db.models import Q
from django.utils import timezone


class Employee(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        EXITED = 'exited', 'Exited'
        REJOINED = 'rejoined', 'Rejoined'

    company = models.ForeignKey('organization.Company', on_delete=models.CASCADE, related_name='employees')
    branch = models.ForeignKey('organization.Branch', on_delete=models.SET_NULL, related_name='employees', null=True, blank=True)
    site = models.ForeignKey('organization.Site', on_delete=models.SET_NULL, related_name='employees', null=True, blank=True)
    field_officer = models.ForeignKey(
        'organization.FieldOfficer',
        on_delete=models.SET_NULL,
        related_name='employees',
        null=True,
        blank=True,
    )
    employee_code = models.CharField(max_length=30, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100, blank=True)
    father_or_husband_name = models.CharField(max_length=255, blank=True)
    designation = models.CharField(max_length=255)
    date_of_joining = models.DateField()
    date_of_rejoining = models.DateField(null=True, blank=True)
    date_of_exit = models.DateField(null=True, blank=True)
    contact_number = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    emergency_number = models.CharField(max_length=20, blank=True)
    permanent_address = models.TextField(blank=True)
    current_address = models.TextField(blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    nominee_name = models.CharField(max_length=255, blank=True)
    relationship = models.CharField(max_length=100, blank=True)
    experience = models.CharField(max_length=255, blank=True)
    qualification = models.CharField(max_length=255, blank=True)
    photo = models.ImageField(upload_to='employees/photos/', blank=True)
    photo_blob = models.BinaryField(null=True, blank=True, editable=False)
    photo_name = models.CharField(max_length=255, blank=True)
    photo_content_type = models.CharField(max_length=100, blank=True)
    aadhaar_number = models.CharField(max_length=20, blank=True, db_index=True)
    aadhaar_document = models.FileField(upload_to='employees/aadhaar/', blank=True)
    aadhaar_document_blob = models.BinaryField(null=True, blank=True, editable=False)
    aadhaar_document_name = models.CharField(max_length=255, blank=True)
    aadhaar_document_content_type = models.CharField(max_length=100, blank=True)
    pf_uan = models.CharField(max_length=30, blank=True)
    esi_ip = models.CharField(max_length=30, blank=True)
    professional_tax_applicable = models.BooleanField(default=False)
    professional_tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    application_form = models.FileField(upload_to='employees/application_forms/', blank=True)
    application_form_blob = models.BinaryField(null=True, blank=True, editable=False)
    application_form_name = models.CharField(max_length=255, blank=True)
    application_form_content_type = models.CharField(max_length=100, blank=True)
    bank_name = models.CharField(max_length=255, blank=True)
    bank_account_number = models.CharField(max_length=50, blank=True, db_index=True)
    bank_ifsc = models.CharField(max_length=20, blank=True)
    bank_branch_name = models.CharField(max_length=255, blank=True)
    bank_account_holder_name = models.CharField(max_length=255, blank=True)
    bank_verified = models.BooleanField(default=False)
    hr_verified = models.BooleanField(default=False)
    second_level_authorized = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['first_name', 'last_name']

    def __str__(self):
        return f'{self.employee_code} - {self.full_name}'

    def save(self, *args, **kwargs):
        if not self.employee_code:
            self.employee_code = self.generate_employee_code(self.company)
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'.strip()

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = timezone.localdate()
        return today.year - self.date_of_birth.year - (
            (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day)
        )

    @classmethod
    def employee_code_prefix(cls, company):
        company_code = (company.code if company else 'EMP').upper()
        employee_prefixes = {
            'MSA': 'MSA',
            'TSA': 'TSS',
            'TSS': 'TSS',
            'A9': 'A9',
        }
        return employee_prefixes.get(company_code, company_code)

    @classmethod
    def is_company_employee_code(cls, employee_code, company):
        prefix = f'{cls.employee_code_prefix(company)}-'
        code = str(employee_code or '').upper()
        if not code.startswith(prefix):
            return False
        suffix = code[len(prefix):]
        return len(suffix) == 5 and suffix.isdigit()

    @classmethod
    def generate_employee_code(cls, company):
        prefix = f'{cls.employee_code_prefix(company)}-'
        last_employee = cls.objects.filter(employee_code__startswith=prefix).order_by('employee_code').last()
        next_number = 1
        if last_employee:
            try:
                next_number = int(last_employee.employee_code.split('-')[-1]) + 1
            except (TypeError, ValueError):
                next_number = cls.objects.count() + 1
        return f'{prefix}{next_number:05d}'

    @classmethod
    def assigned_to_site(cls, site):
        return cls.objects.filter(
            company=site.company,
            status__in=[cls.Status.ACTIVE, cls.Status.REJOINED],
        ).filter(
            Q(site=site) | Q(movements__site=site, movements__to_date__isnull=True)
        ).distinct()

    def active_site_assignments(self):
        assignments = list(self.movements.filter(to_date__isnull=True).select_related('site'))
        if assignments:
            return assignments
        if self.site_id:
            fallback = EmploymentMovement(
                employee=self,
                site=self.site,
                designation=self.designation,
                from_date=self.date_of_joining,
            )
            fallback.pk = None
            return [fallback]
        return []


class EmploymentMovement(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name='movements')
    site = models.ForeignKey('organization.Site', on_delete=models.CASCADE, related_name='employee_movements')
    designation = models.CharField(max_length=255, blank=True)
    from_date = models.DateField(default=timezone.localdate)
    to_date = models.DateField(null=True, blank=True)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['employee', '-from_date']

    def __str__(self):
        return f'{self.employee.full_name} @ {self.site.name}'
