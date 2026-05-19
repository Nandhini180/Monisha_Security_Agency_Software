from decimal import Decimal

from django import forms

from .display import DEFAULT_BRANCH_NAMES, branch_display_name, client_display_name
from .models import Branch, Client, Designation, FieldOfficer, Site


class ClientForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = [
            'company',
            'branch',
            'name',
            'address',
            'billing_address',
            'gst_number',
            'email',
            'status',
            'service_start_date',
            'service_end_date',
        ]
        widgets = {
            'service_start_date': forms.DateInput(attrs={'type': 'date'}),
            'service_end_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        company = None
        company_key = self.add_prefix('company')
        if self.is_bound:
            company = self.data.get(company_key)
        elif self.instance.pk:
            company = self.instance.company_id
        if company:
            self.fields['branch'].queryset = Branch.objects.filter(
                company_id=company,
                is_active=True,
            ).select_related('company').order_by('name', 'pk')
        else:
            self.fields['branch'].queryset = Branch.objects.none()
        self.fields['branch'].label_from_instance = branch_display_name


class BranchForm(forms.ModelForm):
    class Meta:
        model = Branch
        fields = ['company', 'name', 'address', 'is_active']
        widgets = {
            'address': forms.Textarea(attrs={'rows': 3}),
        }


class FieldOfficerForm(forms.ModelForm):
    class Meta:
        model = FieldOfficer
        fields = ['company', 'branch', 'name', 'phone_number', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['branch'].label_from_instance = branch_display_name


class DesignationForm(forms.ModelForm):
    class Meta:
        model = Designation
        fields = ['company', 'name', 'is_active']


class SiteForm(forms.ModelForm):
    branch_choice = forms.ChoiceField(label='Branch', required=False)
    designation = forms.ModelChoiceField(queryset=Designation.objects.none())
    basic = forms.DecimalField(required=False, decimal_places=2, max_digits=12)
    da = forms.DecimalField(required=False, decimal_places=2, max_digits=12)
    hra = forms.DecimalField(required=False, decimal_places=2, max_digits=12)
    special_allowance = forms.DecimalField(required=False, decimal_places=2, max_digits=12, label='Special')
    conveyance = forms.DecimalField(required=False, decimal_places=2, max_digits=12)
    overtime_rate = forms.DecimalField(required=False, decimal_places=2, max_digits=12, label='OT')
    pf_gross = forms.DecimalField(required=False, decimal_places=2, max_digits=12, label='PF Gross')
    esi_gross = forms.DecimalField(required=False, decimal_places=2, max_digits=12, label='ESI Gross')

    class Meta:
        model = Site
        fields = [
            'company',
            'branch_choice',
            'client',
            'field_officer',
            'designation',
            'basic',
            'da',
            'hra',
            'special_allowance',
            'conveyance',
            'overtime_rate',
            'pf_gross',
            'esi_gross',
            'address',
            'invoice_type',
            'exclude_sundays',
            'contract_start_date',
            'contract_end_date',
            'status',
        ]
        widgets = {
            'address': forms.Textarea(attrs={'rows': 3}),
            'contract_start_date': forms.DateInput(attrs={'type': 'date'}),
            'contract_end_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        salary_rule = kwargs.pop('salary_rule', None)
        super().__init__(*args, **kwargs)
        self.fields['client'].required = True
        branch_names = list(DEFAULT_BRANCH_NAMES)
        existing_branch_names = [
            branch_display_name(branch)
            for branch in Branch.objects.filter(is_active=True).select_related('company').order_by('name')
        ]
        for name in existing_branch_names:
            if name and name.casefold() not in {branch.casefold() for branch in branch_names}:
                branch_names.append(name)
        self.fields['branch_choice'].choices = [('', '---------')] + [(name, name) for name in branch_names]
        self.fields['client'].label_from_instance = client_display_name
        self.fields['designation'].queryset = Designation.objects.filter(is_active=True).order_by('company__name', 'name')
        if not self.is_bound:
            if self.instance.pk and self.instance.branch_id:
                self.initial['branch_choice'] = branch_display_name(self.instance.branch)
            for field_name in (
                'basic',
                'da',
                'hra',
                'special_allowance',
                'conveyance',
                'overtime_rate',
                'pf_gross',
                'esi_gross',
            ):
                self.initial[field_name] = ''
            if salary_rule:
                designation = Designation.objects.filter(
                    company=self.instance.company if self.instance.pk else None,
                    name=salary_rule.designation,
                ).first()
                self.initial.update(
                    {
                        'designation': designation,
                        'basic': '' if salary_rule.basic in (0, Decimal('0.00')) else salary_rule.basic,
                        'da': '' if salary_rule.da in (0, Decimal('0.00')) else salary_rule.da,
                        'hra': '' if salary_rule.hra in (0, Decimal('0.00')) else salary_rule.hra,
                        'special_allowance': '' if salary_rule.special_allowance in (0, Decimal('0.00')) else salary_rule.special_allowance,
                        'conveyance': '' if salary_rule.conveyance in (0, Decimal('0.00')) else salary_rule.conveyance,
                        'overtime_rate': '' if salary_rule.overtime_rate in (0, Decimal('0.00')) else salary_rule.overtime_rate,
                        'pf_gross': '' if salary_rule.pf_gross in (0, Decimal('0.00')) else salary_rule.pf_gross,
                        'esi_gross': '' if salary_rule.esi_gross in (0, Decimal('0.00')) else salary_rule.esi_gross,
                    }
                )

    def clean(self):
        cleaned_data = super().clean()
        company = cleaned_data.get('company')
        branch_name = cleaned_data.get('branch_choice')
        cleaned_data['branch'] = None
        if company and branch_name:
            branch = Branch.objects.filter(company=company, name__iexact=branch_name).first()
            if not branch:
                branch = Branch.objects.create(
                    company=company,
                    name=branch_name,
                    code=Branch.generate_code(company),
                    is_active=True,
                )
            cleaned_data['branch'] = branch
        return cleaned_data
