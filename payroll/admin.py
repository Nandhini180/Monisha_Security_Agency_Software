from django.contrib import admin

from .models import BankTransferBatch, PayrollCycle, PayrollLine


class PayrollLineInline(admin.TabularInline):
    model = PayrollLine
    extra = 0


@admin.register(PayrollCycle)
class PayrollCycleAdmin(admin.ModelAdmin):
    list_display = ('site', 'month', 'status', 'prepared_by', 'verified_by', 'approved_by')
    list_filter = ('status', 'site', 'company')
    inlines = [PayrollLineInline]


@admin.register(PayrollLine)
class PayrollLineAdmin(admin.ModelAdmin):
    list_display = ('employee', 'payroll_cycle', 'gross_salary', 'total_deductions', 'net_salary')
    list_filter = ('payroll_cycle__status', 'payroll_cycle__site')

    @admin.display(description='Deductions')
    def total_deductions(self, obj):
        return (
            obj.advance_deduction
            + obj.uniform_deduction
            + obj.pf_deduction
            + obj.esi_deduction
            + obj.professional_tax
            + obj.late_deduction
            + obj.leave_deduction
            + obj.other_deduction
        )


@admin.register(BankTransferBatch)
class BankTransferBatchAdmin(admin.ModelAdmin):
    list_display = ('payroll_cycle', 'generated_at', 'generated_by')
