from django.contrib import admin

from .models import Branch, Client, ClientContact, Company, FieldOfficer, SalaryRule, Site


class ClientContactInline(admin.TabularInline):
    model = ClientContact
    extra = 1


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'gst_number', 'is_active')
    search_fields = ('name', 'code', 'gst_number')


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'code', 'is_active')
    list_filter = ('company', 'is_active')
    search_fields = ('name', 'code')


@admin.register(FieldOfficer)
class FieldOfficerAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'branch', 'phone_number', 'is_active')
    list_filter = ('company', 'branch', 'is_active')
    search_fields = ('name', 'phone_number', 'email')


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ('name', 'company', 'branch', 'gst_number', 'status')
    list_filter = ('company', 'branch', 'status')
    search_fields = ('name', 'code', 'gst_number')
    inlines = [ClientContactInline]


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = ('name', 'client', 'company', 'branch', 'field_officer', 'invoice_type', 'status')
    list_filter = ('company', 'branch', 'invoice_type', 'status')
    search_fields = ('name', 'code', 'client__name')


@admin.register(SalaryRule)
class SalaryRuleAdmin(admin.ModelAdmin):
    list_display = ('site', 'designation', 'gross_salary', 'pf_enabled', 'esi_enabled', 'active')
    list_filter = ('site', 'active', 'pf_enabled', 'esi_enabled')
    search_fields = ('site__name', 'designation')
