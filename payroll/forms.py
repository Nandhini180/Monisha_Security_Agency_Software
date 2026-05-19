from decimal import Decimal

from django import forms
from django.forms import modelformset_factory

from employees.models import Employee
from organization.display import branch_display_name, site_display_name, unique_site_ids
from organization.models import Branch, Company, FieldOfficer, Site

from .models import PayrollLine


def format_numeric_input(value):
    decimal_value = Decimal(value or 0)
    if decimal_value == 0:
        return ''
    formatted = format(decimal_value, 'f').rstrip('0').rstrip('.')
    return formatted or ''


class PayrollFilterForm(forms.Form):
    company = forms.ModelChoiceField(queryset=Company.objects.filter(is_active=True).order_by('name'), required=False)
    site = forms.ModelChoiceField(queryset=Site.objects.order_by('name'))
    month = forms.DateField(input_formats=['%Y-%m'], widget=forms.DateInput(attrs={'type': 'month'}, format='%Y-%m'))
    employee = forms.ModelChoiceField(queryset=Employee.objects.order_by('first_name'), required=False)
    field_officer = forms.ModelChoiceField(queryset=FieldOfficer.objects.order_by('name'), required=False)
    branch = forms.ChoiceField(required=False)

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
        self.fields['branch'].choices = self.unique_branch_choices(company_id)
        employees = Employee.objects.filter(status__in=[Employee.Status.ACTIVE, Employee.Status.REJOINED])
        field_officers = FieldOfficer.objects.order_by('name')
        if company_id:
            employees = employees.filter(company_id=company_id)
            field_officers = field_officers.filter(company_id=company_id)
        self.fields['employee'].queryset = employees.select_related('company').order_by('company__code', 'first_name', 'last_name')
        self.fields['field_officer'].queryset = field_officers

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

    def unique_branch_choices(self, company_id=None):
        seen = set()
        choices = [('', '---------')]
        branches = Branch.objects.filter(is_active=True).select_related('company').order_by('name', 'company__code', 'pk')
        if company_id:
            branches = branches.filter(company_id=company_id)
        for branch in branches:
            label = branch_display_name(branch).strip()
            key = label.casefold()
            if not key or key in seen:
                continue
            seen.add(key)
            choices.append((label, label))
        return choices


class PayrollLineForm(forms.ModelForm):
    class Meta:
        model = PayrollLine
        fields = [
            'fixed_basic_enabled',
            'fixed_basic',
            'fixed_da_enabled',
            'fixed_da',
            'fixed_hra_enabled',
            'fixed_hra',
            'fixed_special_allowance_enabled',
            'fixed_special_allowance',
            'fixed_conveyance_enabled',
            'fixed_conveyance',
            'fixed_ot_enabled',
            'fixed_ot',
            'fixed_pf_gross_enabled',
            'fixed_pf_gross',
            'fixed_esi_gross_enabled',
            'fixed_esi_gross',
            'deduct_pf',
            'deduct_esi',
            'deduct_pt',
            'deduct_uniform',
            'deduct_advance',
            'bonus',
            'other_deduction',
            'other_deduction_label',
        ]
        widgets = {
            'other_deduction_label': forms.TextInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field_name in (
            'fixed_basic',
            'fixed_da',
            'fixed_hra',
            'fixed_special_allowance',
            'fixed_conveyance',
            'fixed_ot',
            'fixed_pf_gross',
            'fixed_esi_gross',
            'bonus',
            'other_deduction',
        ):
            self.fields[field_name].widget.attrs.setdefault('placeholder', '')
        for field_name in (
            'fixed_basic',
            'fixed_da',
            'fixed_hra',
            'fixed_special_allowance',
            'fixed_conveyance',
            'fixed_ot',
            'fixed_pf_gross',
            'fixed_esi_gross',
        ):
            self.fields[field_name].widget.attrs['readonly'] = 'readonly'
        if not self.is_bound:
            for field_name in (
                'fixed_basic',
                'fixed_da',
                'fixed_hra',
                'fixed_special_allowance',
                'fixed_conveyance',
                'fixed_ot',
                'fixed_pf_gross',
                'fixed_esi_gross',
                'bonus',
                'other_deduction',
            ):
                value = getattr(self.instance, field_name, self.initial.get(field_name))
                self.initial[field_name] = format_numeric_input(value)


PayrollLineFormSet = modelformset_factory(PayrollLine, form=PayrollLineForm, extra=0)
