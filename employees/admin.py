from django.contrib import admin

from .models import Employee, EmploymentMovement


class EmploymentMovementInline(admin.TabularInline):
    model = EmploymentMovement
    extra = 0


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = (
        'employee_code',
        'full_name',
        'designation',
        'company',
        'site',
        'bank_verified',
        'second_level_authorized',
        'status',
    )
    list_filter = ('company', 'branch', 'site', 'status', 'bank_verified', 'second_level_authorized')
    search_fields = ('employee_code', 'first_name', 'last_name', 'aadhaar_number', 'bank_account_number')
    inlines = [EmploymentMovementInline]


@admin.register(EmploymentMovement)
class EmploymentMovementAdmin(admin.ModelAdmin):
    list_display = ('employee', 'site', 'from_date', 'to_date')
    list_filter = ('site',)
