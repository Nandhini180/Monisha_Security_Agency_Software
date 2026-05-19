from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        SUPER_ADMIN = 'super_admin', 'Super Admin'
        HR_EXECUTIVE = 'hr_executive', 'HR Executive'
        HR_VERIFIER = 'hr_verifier', 'HR Verifier'
        PAYROLL_EXECUTIVE = 'payroll_executive', 'Payroll Executive'
        ACCOUNTS_MANAGER = 'accounts_manager', 'Accounts Manager'
        FIELD_OFFICER = 'field_officer', 'Field Officer'
        READ_ONLY = 'read_only', 'Read Only'

    role = models.CharField(max_length=32, choices=Role.choices, default=Role.READ_ONLY)
    phone_number = models.CharField(max_length=20, blank=True)
    companies = models.ManyToManyField('organization.Company', related_name='users', blank=True)
    branches = models.ManyToManyField('organization.Branch', related_name='users', blank=True)
    can_authorize_bank_details = models.BooleanField(default=False)
    can_approve_payroll = models.BooleanField(default=False)
    can_manage_invoices = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.get_full_name() or self.username} ({self.get_role_display()})'
