from django.conf import settings
from django.db import models

from .display import clean_site_name


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Company(TimeStampedModel):
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=20, unique=True)
    gst_number = models.CharField(max_length=20, blank=True)
    pan_number = models.CharField(max_length=20, blank=True)
    registered_address = models.TextField(blank=True)
    billing_address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = 'companies'
        ordering = ['name']

    def __str__(self):
        return self.name


class Branch(TimeStampedModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='branches')
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=20)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('company', 'code')
        ordering = ['company__name', 'name']

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        name = (self.name or '').strip()
        company_tokens = [
            self.company.code if self.company_id and self.company else '',
            self.company.name if self.company_id and self.company else '',
            'MSA',
            'TSA',
            'TSS',
            'A9',
        ]
        for token in company_tokens:
            token = (token or '').strip()
            if not token:
                continue
            for separator in (' - ', '-', ' / ', '/'):
                prefix = f'{token}{separator}'
                if name.lower().startswith(prefix.lower()):
                    return name[len(prefix):].strip()
        return name

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self.generate_code(self.company)
        super().save(*args, **kwargs)

    @classmethod
    def generate_code(cls, company):
        prefix = f"{(company.code if company else 'BR')}-BR-"
        last_branch = cls.objects.filter(company=company, code__startswith=prefix).order_by('code').last()
        next_number = 1
        if last_branch:
            try:
                next_number = int(last_branch.code.split('-')[-1]) + 1
            except (TypeError, ValueError):
                next_number = cls.objects.filter(company=company).count() + 1
        return f'{prefix}{next_number:03d}'


class FieldOfficer(TimeStampedModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='field_officers')
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, related_name='field_officers', null=True, blank=True)
    name = models.CharField(max_length=255)
    phone_number = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='field_officer_profile',
        null=True,
        blank=True,
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Designation(TimeStampedModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='designations')
    name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['company__name', 'name']
        unique_together = ('company', 'name')

    def __str__(self):
        return self.name


class Client(TimeStampedModel):
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='clients')
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, related_name='clients', null=True, blank=True)
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=30, unique=True)
    address = models.TextField(blank=True)
    billing_address = models.TextField(blank=True)
    gst_number = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    status = models.CharField(max_length=30, default='active')
    service_start_date = models.DateField(null=True, blank=True)
    service_end_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self.generate_code(self.company)
        super().save(*args, **kwargs)

    @classmethod
    def generate_code(cls, company):
        prefix = f"{(company.code if company else 'CL')}-CL-"
        last_client = cls.objects.filter(company=company, code__startswith=prefix).order_by('code').last()
        next_number = 1
        if last_client:
            try:
                next_number = int(last_client.code.split('-')[-1]) + 1
            except (TypeError, ValueError):
                next_number = cls.objects.filter(company=company).count() + 1
        return f'{prefix}{next_number:03d}'


class ClientContact(TimeStampedModel):
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='contacts')
    name = models.CharField(max_length=255)
    designation = models.CharField(max_length=255, blank=True)
    phone_number = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ['client__name', '-is_primary', 'name']

    def __str__(self):
        return f'{self.client.name} - {self.name}'


class Site(TimeStampedModel):
    class InvoiceType(models.TextChoices):
        GST = 'gst', 'GST Invoice'
        MANUAL = 'manual', 'Manual Invoice'

    class SalaryDayDivisor(models.TextChoices):
        MONTH_DAYS = 'month_days', 'Calendar Month Days'
        DAYS_26 = '26', '26 Days'
        DAYS_28 = '28', '28 Days'
        DAYS_30 = '30', '30 Days'
        DAYS_31 = '31', '31 Days'

    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='sites')
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, related_name='sites', null=True, blank=True)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='sites')
    field_officer = models.ForeignKey(FieldOfficer, on_delete=models.SET_NULL, related_name='sites', null=True, blank=True)
    name = models.CharField(max_length=255)
    code = models.CharField(max_length=30, unique=True)
    address = models.TextField(blank=True)
    invoice_type = models.CharField(max_length=20, choices=InvoiceType.choices, default=InvoiceType.GST)
    default_salary_divisor = models.CharField(
        max_length=20,
        choices=SalaryDayDivisor.choices,
        default=SalaryDayDivisor.MONTH_DAYS,
    )
    exclude_sundays = models.BooleanField(default=False)
    contract_start_date = models.DateField(null=True, blank=True)
    contract_end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=30, default='active')

    class Meta:
        ordering = ['name']

    def __str__(self):
        return clean_site_name(self)

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self.generate_code(self.company)
        super().save(*args, **kwargs)

    @classmethod
    def generate_code(cls, company):
        prefix = f"{(company.code if company else 'ST')}-SITE-"
        last_site = cls.objects.filter(company=company, code__startswith=prefix).order_by('code').last()
        next_number = 1
        if last_site:
            try:
                next_number = int(last_site.code.split('-')[-1]) + 1
            except (TypeError, ValueError):
                next_number = cls.objects.filter(company=company).count() + 1
        return f'{prefix}{next_number:03d}'


class SalaryRule(TimeStampedModel):
    site = models.ForeignKey(Site, on_delete=models.CASCADE, related_name='salary_rules')
    designation = models.CharField(max_length=255)
    gross_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    basic = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    da = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    hra = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    conveyance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    special_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    overtime_rate = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    pf_gross = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    esi_gross = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    bonus = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pf_enabled = models.BooleanField(default=True)
    esi_enabled = models.BooleanField(default=True)
    professional_tax_enabled = models.BooleanField(default=False)
    pf_mode = models.CharField(max_length=20, default='percentage')
    pf_value = models.DecimalField(max_digits=10, decimal_places=2, default=12)
    esi_value = models.DecimalField(max_digits=10, decimal_places=2, default=0.75)
    professional_tax_value = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    other_deduction_label = models.CharField(max_length=100, blank=True)
    other_deduction_value = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ['site__name', 'designation']
        unique_together = ('site', 'designation')

    def __str__(self):
        return f'{self.site.name} - {self.designation}'
