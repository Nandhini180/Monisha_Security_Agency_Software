from django.contrib import admin

from .models import Advance, Expense, UniformIssue, UniformPurchase


@admin.register(Advance)
class AdvanceAdmin(admin.ModelAdmin):
    list_display = ('employee', 'site', 'paid_on', 'amount', 'mode', 'balance')
    list_filter = ('mode', 'site')


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ('expense_type', 'company', 'branch', 'field_officer', 'expense_date', 'amount')
    list_filter = ('expense_type', 'company', 'branch')


@admin.register(UniformPurchase)
class UniformPurchaseAdmin(admin.ModelAdmin):
    list_display = ('item_name', 'site', 'purchase_date', 'quantity', 'amount')
    list_filter = ('site',)


@admin.register(UniformIssue)
class UniformIssueAdmin(admin.ModelAdmin):
    list_display = ('employee', 'item_name', 'site', 'issue_date', 'issue_amount', 'balance')
    list_filter = ('site',)
