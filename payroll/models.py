import calendar
from decimal import Decimal, ROUND_HALF_UP

from django.db import models


class PayrollCycle(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        VERIFIED = 'verified', 'Verified'
        APPROVED = 'approved', 'Approved'
        EXPORTED = 'exported', 'Exported'

    company = models.ForeignKey('organization.Company', on_delete=models.CASCADE, related_name='payroll_cycles')
    site = models.ForeignKey('organization.Site', on_delete=models.CASCADE, related_name='payroll_cycles')
    month = models.DateField(help_text='Use the first day of the month.')
    prepared_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        related_name='prepared_payroll_cycles',
        null=True,
        blank=True,
    )
    verified_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        related_name='verified_payroll_cycles',
        null=True,
        blank=True,
    )
    approved_by = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        related_name='approved_payroll_cycles',
        null=True,
        blank=True,
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('site', 'month')
        ordering = ['-month', 'site__name']

    def __str__(self):
        return f'{self.site.name} - {self.month:%b %Y}'


class PayrollLine(models.Model):
    payroll_cycle = models.ForeignKey(PayrollCycle, on_delete=models.CASCADE, related_name='lines')
    employee = models.ForeignKey('employees.Employee', on_delete=models.CASCADE, related_name='payroll_lines')
    salary_rule = models.ForeignKey('organization.SalaryRule', on_delete=models.SET_NULL, null=True, blank=True)
    working_days = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    payable_days = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    gross_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fixed_basic_enabled = models.BooleanField(default=True)
    fixed_da_enabled = models.BooleanField(default=False)
    fixed_hra_enabled = models.BooleanField(default=False)
    fixed_special_allowance_enabled = models.BooleanField(default=False)
    fixed_conveyance_enabled = models.BooleanField(default=False)
    fixed_ot_enabled = models.BooleanField(default=False)
    fixed_pf_gross_enabled = models.BooleanField(default=True)
    fixed_esi_gross_enabled = models.BooleanField(default=True)
    fixed_basic = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fixed_da = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fixed_hra = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fixed_special_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fixed_conveyance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fixed_ot = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fixed_pf_gross = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fixed_esi_gross = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    earned_basic = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    earned_da = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    earned_hra = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    earned_special_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    earned_conveyance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    earned_ot = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    earned_pf_gross = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    earned_esi_gross = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    deduct_pf = models.BooleanField(default=True)
    deduct_esi = models.BooleanField(default=True)
    deduct_pt = models.BooleanField(default=False)
    deduct_uniform = models.BooleanField(default=True)
    deduct_advance = models.BooleanField(default=True)
    basic = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    da = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    hra = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    conveyance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    special_allowance = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    overtime_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    bonus = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    advance_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    uniform_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    pf_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    esi_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    professional_tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    late_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    leave_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    other_deduction = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    other_deduction_label = models.CharField(max_length=100, blank=True)
    net_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    bank_account_number = models.CharField(max_length=50, blank=True)
    bank_ifsc = models.CharField(max_length=20, blank=True)

    class Meta:
        unique_together = ('payroll_cycle', 'employee')
        ordering = ['employee__first_name']

    def __str__(self):
        return f'{self.employee.full_name} - {self.payroll_cycle}'

    def calculate_net_salary(self):
        earnings = self.earned_total
        deductions = self.total_deductions
        self.net_salary = round_currency(Decimal(earnings) - Decimal(deductions))
        return self.net_salary

    def apply_salary_rule_defaults(self, site=None):
        target_site = site or self.employee.site
        designation = self.salary_rule_designation(target_site)
        if not self.employee_id or not target_site or not designation:
            return False
        salary_rule = self.match_salary_rule(target_site, designation)
        if not salary_rule:
            return False

        updated = False
        mapping = {
            'fixed_basic': Decimal(salary_rule.basic or 0),
            'fixed_da': Decimal(salary_rule.da or 0),
            'fixed_hra': Decimal(salary_rule.hra or 0),
            'fixed_special_allowance': Decimal(salary_rule.special_allowance or 0),
            'fixed_conveyance': Decimal(salary_rule.conveyance or 0),
            'fixed_ot': Decimal(salary_rule.overtime_rate or 0),
            'fixed_pf_gross': Decimal(salary_rule.pf_gross or 0),
            'fixed_esi_gross': Decimal(salary_rule.esi_gross or 0),
        }
        if self.salary_rule_id != salary_rule.pk:
            self.salary_rule = salary_rule
            updated = True
        for field_name, value in mapping.items():
            if getattr(self, field_name) != value:
                setattr(self, field_name, value)
                updated = True
        enabled_map = {
            'fixed_basic_enabled': mapping['fixed_basic'] > 0,
            'fixed_da_enabled': mapping['fixed_da'] > 0,
            'fixed_hra_enabled': mapping['fixed_hra'] > 0,
            'fixed_special_allowance_enabled': mapping['fixed_special_allowance'] > 0,
            'fixed_conveyance_enabled': mapping['fixed_conveyance'] > 0,
            'fixed_ot_enabled': mapping['fixed_ot'] > 0,
            'fixed_pf_gross_enabled': mapping['fixed_pf_gross'] > 0,
            'fixed_esi_gross_enabled': mapping['fixed_esi_gross'] > 0,
        }
        for field_name, value in enabled_map.items():
            if getattr(self, field_name) != value:
                setattr(self, field_name, value)
                updated = True
        return updated

    def match_salary_rule(self, site, designation):
        normalized_designation = normalize_designation(designation)
        if not normalized_designation:
            return None
        for rule_site in self.matching_salary_rule_sites(site):
            exact_match = rule_site.salary_rules.filter(designation__iexact=designation.strip(), active=True).order_by('id').first()
            if exact_match:
                return exact_match
            for salary_rule in rule_site.salary_rules.filter(active=True).order_by('id'):
                if normalize_designation(salary_rule.designation) == normalized_designation:
                    return salary_rule
        return None

    def matching_salary_rule_sites(self, site):
        if not site or not site.pk:
            return []
        from organization.display import site_display_name

        selected_label = site_display_name(site).strip().casefold()
        matches = [site]
        for candidate in site.company.sites.select_related('company', 'client').exclude(pk=site.pk):
            if site_display_name(candidate).strip().casefold() == selected_label:
                matches.append(candidate)
        return matches

    def salary_rule_designation(self, site=None):
        target_site = site or self.employee.site
        if not self.employee_id:
            return ''
        if target_site:
            movement = self.employee.movements.filter(site=target_site, to_date__isnull=True).order_by('-from_date', '-id').first()
            if movement and movement.designation:
                return movement.designation.strip()
            matching_site_ids = [matching_site.pk for matching_site in self.matching_salary_rule_sites(target_site)]
            if matching_site_ids:
                movement = self.employee.movements.filter(
                    site_id__in=matching_site_ids,
                    to_date__isnull=True,
                ).order_by('-from_date', '-id').first()
                if movement and movement.designation:
                    return movement.designation.strip()
        return (self.employee.designation or '').strip()

    @property
    def fixed_total(self):
        component_map = (
            ('fixed_basic_enabled', self.fixed_basic),
            ('fixed_da_enabled', self.fixed_da),
            ('fixed_hra_enabled', self.fixed_hra),
            ('fixed_special_allowance_enabled', self.fixed_special_allowance),
            ('fixed_conveyance_enabled', self.fixed_conveyance),
            ('fixed_ot_enabled', self.fixed_ot),
            ('fixed_pf_gross_enabled', self.fixed_pf_gross),
            ('fixed_esi_gross_enabled', self.fixed_esi_gross),
        )
        return quantize_currency(sum(Decimal(value or 0) for enabled, value in component_map if getattr(self, enabled)))

    @property
    def fixed_setup_total(self):
        return quantize_currency(
            self.fixed_basic
            + self.fixed_da
            + self.fixed_hra
            + self.fixed_special_allowance
            + self.fixed_conveyance
            + self.fixed_ot
            + self.fixed_pf_gross
            + self.fixed_esi_gross
        )

    @property
    def earned_total(self):
        return quantize_currency(
            self.earned_basic
            + self.earned_da
            + self.earned_hra
            + self.earned_special_allowance
            + self.earned_conveyance
            + self.earned_ot
            + self.bonus
        )

    @property
    def total_deductions(self):
        return quantize_currency(
            self.advance_deduction
            + self.uniform_deduction
            + self.pf_deduction
            + self.esi_deduction
            + self.professional_tax
            + self.late_deduction
            + self.leave_deduction
            + self.other_deduction
        )

    @property
    def month_days(self):
        return calendar.monthrange(self.payroll_cycle.month.year, self.payroll_cycle.month.month)[1]

    @property
    def salary_divisor_days(self):
        divisor = getattr(getattr(self.payroll_cycle, 'site', None), 'default_salary_divisor', 'month_days')
        if divisor in {'26', '28', '30', '31'}:
            return int(divisor)
        return self.month_days

    def recalculate(self, attendance_record=None, advance_balance=Decimal('0'), uniform_balance=Decimal('0')):
        attendance_total = Decimal('0')
        late_count = 0
        leave_days = Decimal('0')
        if attendance_record:
            attendance_total = (
                Decimal(attendance_record.days_present or 0)
                + Decimal(attendance_record.weekly_off_days or 0)
                + Decimal(attendance_record.overtime_hours or 0)
            )
            late_count = attendance_record.late_count or 0
            leave_days = Decimal(attendance_record.leave_days or 0)

        month_days = Decimal(self.month_days)
        salary_divisor_days = Decimal(self.salary_divisor_days)
        payable_days = min(attendance_total, month_days) if month_days else Decimal('0')
        self.working_days = payable_days
        self.payable_days = payable_days
        self.leave_deduction = quantize_currency(leave_days)
        self.late_deduction = quantize_currency(Decimal(late_count))

        for field_name in (
            'basic',
            'da',
            'hra',
            'special_allowance',
            'conveyance',
            'overtime_amount',
            'earned_basic',
            'earned_da',
            'earned_hra',
            'earned_special_allowance',
            'earned_conveyance',
            'earned_ot',
            'earned_pf_gross',
            'earned_esi_gross',
        ):
            setattr(self, field_name, Decimal('0'))

        component_map = (
            ('basic', 'fixed_basic', 'fixed_basic_enabled', 'earned_basic'),
            ('da', 'fixed_da', 'fixed_da_enabled', 'earned_da'),
            ('hra', 'fixed_hra', 'fixed_hra_enabled', 'earned_hra'),
            ('special_allowance', 'fixed_special_allowance', 'fixed_special_allowance_enabled', 'earned_special_allowance'),
            ('conveyance', 'fixed_conveyance', 'fixed_conveyance_enabled', 'earned_conveyance'),
            ('overtime_amount', 'fixed_ot', 'fixed_ot_enabled', 'earned_ot'),
        )
        for target_field, fixed_field, enabled_field, earned_field in component_map:
            fixed_value = Decimal(getattr(self, fixed_field) or 0) if getattr(self, enabled_field) else Decimal('0')
            earned_value = prorate_amount(fixed_value, payable_days, salary_divisor_days)
            setattr(self, earned_field, earned_value)
            setattr(self, target_field, earned_value)

        fixed_pf_gross = Decimal(self.fixed_pf_gross or 0) if self.fixed_pf_gross_enabled else Decimal('0')
        fixed_esi_gross = Decimal(self.fixed_esi_gross or 0) if self.fixed_esi_gross_enabled else Decimal('0')
        self.earned_pf_gross = prorate_amount(fixed_pf_gross, payable_days, salary_divisor_days)
        self.earned_esi_gross = prorate_amount(fixed_esi_gross, payable_days, salary_divisor_days)

        self.pf_deduction = quantize_currency(self.earned_pf_gross * Decimal('0.12')) if self.deduct_pf else Decimal('0')
        self.esi_deduction = quantize_currency(self.earned_esi_gross * Decimal('0.0075')) if self.deduct_esi else Decimal('0')
        self.professional_tax = (
            quantize_currency(Decimal(self.employee.professional_tax_amount or 0))
            if self.deduct_pt and self.employee.professional_tax_applicable
            else Decimal('0')
        )
        self.advance_deduction = quantize_currency(advance_balance) if self.deduct_advance else Decimal('0')
        self.uniform_deduction = quantize_currency(uniform_balance) if self.deduct_uniform else Decimal('0')

        self.gross_salary = self.fixed_total
        self.calculate_net_salary()


def quantize_currency(value):
    return Decimal(value or 0).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def round_currency(value):
    return Decimal(value or 0).quantize(Decimal('1'), rounding=ROUND_HALF_UP)


def prorate_amount(amount, payable_days, month_days):
    if not month_days:
        return Decimal('0')
    return quantize_currency((Decimal(amount or 0) * Decimal(payable_days or 0)) / Decimal(month_days or 1))


def normalize_designation(value):
    return ' '.join(str(value or '').split()).casefold()


class BankTransferBatch(models.Model):
    payroll_cycle = models.OneToOneField(PayrollCycle, on_delete=models.CASCADE, related_name='bank_transfer_batch')
    generated_at = models.DateTimeField(auto_now_add=True)
    generated_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True)
    file = models.FileField(upload_to='exports/bank_transfers/', blank=True)
    remarks = models.TextField(blank=True)

    def __str__(self):
        return f'Bank Transfer - {self.payroll_cycle}'
