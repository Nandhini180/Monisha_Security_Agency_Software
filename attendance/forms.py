from decimal import Decimal

from django import forms
from django.forms import modelformset_factory

from employees.models import Employee
from organization.display import site_display_name, unique_site_ids
from organization.models import Company, Site

from .models import AttendanceRecord


def format_numeric_input(value):
    decimal_value = Decimal(value or 0)
    if decimal_value == 0:
        return ''
    formatted = format(decimal_value, 'f').rstrip('0').rstrip('.')
    return formatted or ''


class AttendanceFilterForm(forms.Form):
    company = forms.ModelChoiceField(queryset=Company.objects.filter(is_active=True).order_by('name'), required=False)
    site = forms.ModelChoiceField(queryset=Site.objects.order_by('name'))
    month = forms.DateField(input_formats=['%Y-%m'], widget=forms.DateInput(attrs={'type': 'month'}, format='%Y-%m'))
    employee = forms.ModelChoiceField(queryset=Employee.objects.order_by('first_name'), required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        company_id = self.data.get(self.add_prefix('company')) if self.is_bound else None
        if not company_id and self.is_bound:
            site_id = self.data.get(self.add_prefix('site'))
            company_id = Site.objects.filter(pk=site_id).values_list('company_id', flat=True).first()
            if company_id:
                self.initial['company'] = company_id
        sites = Site.objects.select_related('company', 'client').order_by('company__code', 'name', 'pk')
        if company_id:
            sites = sites.filter(company_id=company_id)
        self.fields['site'].queryset = Site.objects.filter(pk__in=unique_site_ids(sites)).select_related('company', 'client')
        self.fields['site'].label_from_instance = site_display_name
        employees = Employee.objects.filter(
            status__in=[Employee.Status.ACTIVE, Employee.Status.REJOINED],
        )
        selected_site = None
        if self.is_bound:
            selected_site = Site.objects.filter(pk=self.data.get(self.add_prefix('site'))).select_related('company').first()
        if selected_site:
            employees = Employee.assigned_to_site(selected_site)
        elif company_id:
            employees = employees.filter(company_id=company_id)
        self.fields['employee'].queryset = employees.select_related('company').order_by('company__code', 'first_name', 'last_name')

    def clean(self):
        cleaned_data = super().clean()
        company = cleaned_data.get('company')
        site = cleaned_data.get('site')
        if company and site and site.company_id != company.pk:
            self.add_error('site', 'Select a site that belongs to the selected company.')
        return cleaned_data

    def clean_month(self):
        month = self.cleaned_data['month']
        return month.replace(day=1)


class AttendanceRecordForm(forms.ModelForm):
    class Meta:
        model = AttendanceRecord
        fields = ['days_present', 'weekly_off_days', 'overtime_hours', 'late_count', 'leave_type', 'leave_days', 'remarks']
        widgets = {
            'remarks': forms.TextInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in ('days_present', 'weekly_off_days', 'overtime_hours', 'late_count', 'leave_days'):
            self.fields[field_name].required = False
        if not self.is_bound:
            for field_name in ('days_present', 'weekly_off_days', 'overtime_hours', 'late_count', 'leave_days'):
                value = getattr(self.instance, field_name, self.initial.get(field_name))
                self.initial[field_name] = format_numeric_input(value)

    def clean(self):
        cleaned_data = super().clean()
        for field_name in ('days_present', 'weekly_off_days', 'overtime_hours', 'leave_days'):
            if cleaned_data.get(field_name) in (None, ''):
                cleaned_data[field_name] = Decimal('0')
        if cleaned_data.get('late_count') in (None, ''):
            cleaned_data['late_count'] = 0
        return cleaned_data


AttendanceRecordFormSet = modelformset_factory(
    AttendanceRecord,
    form=AttendanceRecordForm,
    extra=0,
)
