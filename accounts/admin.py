from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            'Payroll Access',
            {
                'fields': (
                    'role',
                    'phone_number',
                    'companies',
                    'branches',
                    'can_authorize_bank_details',
                    'can_approve_payroll',
                    'can_manage_invoices',
                ),
            },
        ),
    )
    list_display = ('username', 'first_name', 'last_name', 'role', 'is_active', 'is_staff')
    list_filter = ('role', 'is_active', 'is_staff', 'companies', 'branches')
