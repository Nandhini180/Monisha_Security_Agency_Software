from django import forms

from organization.display import DEFAULT_BRANCH_NAMES, branch_display_name, site_display_name, unique_site_ids
from organization.models import Branch, Site

from .models import Advance, Expense


class AdvanceSiteChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, site):
        return site_display_name(site)


class AdvanceForm(forms.ModelForm):
    site = AdvanceSiteChoiceField(
        queryset=Site.objects.none(),
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        sites = Site.objects.select_related('company', 'client').exclude(status='inactive').order_by('company__code', 'name', 'pk')
        self.fields['site'].queryset = Site.objects.filter(pk__in=unique_site_ids(sites)).select_related('company', 'client')

    class Meta:
        model = Advance
        fields = ['employee', 'site', 'amount', 'paid_on', 'mode', 'remarks', 'recovery_amount']


class ExpenseForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        branches = Branch.objects.select_related('company').filter(is_active=True).order_by('name', 'company__code', 'pk')
        allowed_names = {name.casefold() for name in DEFAULT_BRANCH_NAMES}
        allowed_branches = [branch for branch in branches if branch_display_name(branch).strip().casefold() in allowed_names]
        self.fields['branch'].queryset = Branch.objects.filter(pk__in=[branch.pk for branch in allowed_branches])
        self.fields['branch'].choices = self.branch_choices(allowed_branches)

    def branch_choices(self, branches):
        choices = [('', '---------')]
        seen = set()
        for branch in branches:
            label = branch_display_name(branch).strip()
            key = label.casefold()
            if key in seen:
                continue
            seen.add(key)
            choices.append((branch.pk, label))
        return choices

    def clean_branch(self):
        branch = self.cleaned_data.get('branch')
        company = self.cleaned_data.get('company')
        if not branch or not company:
            return branch

        label = branch_display_name(branch).strip()
        for candidate in self.fields['branch'].queryset.filter(company=company).select_related('company'):
            if branch_display_name(candidate).strip().casefold() == label.casefold():
                return candidate
        return branch

    class Meta:
        model = Expense
        fields = ['company', 'branch', 'field_officer', 'expense_type', 'petty_cash_type', 'expense_date', 'amount', 'description', 'remarks']
