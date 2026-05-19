from decimal import Decimal

from django import forms
from django.forms import inlineformset_factory

from .bank_data import BANK_NAMES
from .document_storage import store_employee_aadhaar_document, store_employee_photo
from .models import Employee, EmploymentMovement
from organization.display import branch_display_name, site_display_name, unique_site_ids
from organization.models import Designation, Site


def format_numeric_input(value):
    decimal_value = Decimal(value or 0)
    if decimal_value == 0:
        return ''
    formatted = format(decimal_value, 'f').rstrip('0').rstrip('.')
    return formatted or ''


class EmployeeForm(forms.ModelForm):
    bank_name = forms.ChoiceField(
        required=False,
        choices=[('', '---------')] + [(bank, bank) for bank in BANK_NAMES],
    )
    bank_branch_name = forms.CharField(
        required=False,
        widget=forms.TextInput(
            attrs={
                'autocomplete': 'off',
                'placeholder': 'Type branch name',
            }
        ),
    )
    date_of_birth = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    date_of_joining = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    date_of_rejoining = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    date_of_exit = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    same_as_permanent_address = forms.BooleanField(required=False, label='Same as Permanent Address')
    sites = forms.ModelMultipleChoiceField(
        queryset=Site.objects.order_by('name'),
        required=False,
        widget=forms.SelectMultiple(attrs={'size': 5}),
        label='Sites',
    )
    designations = forms.ModelMultipleChoiceField(
        queryset=Designation.objects.order_by('company__name', 'name'),
        required=False,
        widget=forms.SelectMultiple(attrs={'size': 5}),
        label='Designations',
    )

    class Meta:
        model = Employee
        fields = [
            'company',
            'branch',
            'field_officer',
            'employee_code',
            'first_name',
            'last_name',
            'father_or_husband_name',
            'sites',
            'designations',
            'date_of_joining',
            'date_of_rejoining',
            'date_of_exit',
            'contact_number',
            'email',
            'emergency_number',
            'permanent_address',
            'current_address',
            'date_of_birth',
            'nominee_name',
            'relationship',
            'experience',
            'qualification',
            'photo',
            'aadhaar_number',
            'aadhaar_document',
            'pf_uan',
            'esi_ip',
            'professional_tax_applicable',
            'professional_tax_amount',
            'bank_name',
            'bank_account_number',
            'bank_ifsc',
            'bank_branch_name',
            'bank_account_holder_name',
            'bank_verified',
            'hr_verified',
            'second_level_authorized',
            'status',
            'notes',
        ]
        widgets = {
            'employee_code': forms.TextInput(attrs={'readonly': 'readonly', 'placeholder': 'Auto generated on save'}),
            'permanent_address': forms.Textarea(attrs={'rows': 3}),
            'current_address': forms.Textarea(attrs={'rows': 3}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['employee_code'].required = False
        self.fields['professional_tax_amount'].required = False
        sites = Site.objects.select_related('company', 'client').order_by('company__code', 'name', 'pk')
        self.fields['sites'].queryset = Site.objects.filter(pk__in=unique_site_ids(sites)).select_related('company', 'client')
        self.fields['branch'].label_from_instance = branch_display_name
        self.fields['sites'].label_from_instance = site_display_name
        if not self.is_bound and not self.instance.pk:
            self.fields['status'].initial = Employee.Status.ACTIVE
        self.fields['sites'].help_text = 'Use Ctrl or Cmd to select multiple sites.'
        self.fields['designations'].help_text = 'Use Ctrl or Cmd to select multiple designations. The selection order maps to the selected sites.'
        if self.instance.pk and not self.is_bound:
            assignments = list(self.instance.active_site_assignments())
            self.initial['sites'] = [assignment.site_id for assignment in assignments]
            self.initial['designations'] = [
                designation.pk
                for designation in Designation.objects.filter(
                    company=self.instance.company,
                    name__in=[assignment.designation for assignment in assignments if assignment.designation],
                )
            ]
        if not self.is_bound:
            self._blank_zero_initials('professional_tax_amount')

    def _blank_zero_initials(self, *field_names):
        for field_name in field_names:
            value = getattr(self.instance, field_name, self.initial.get(field_name))
            self.initial[field_name] = format_numeric_input(value)

    def clean(self):
        cleaned_data = super().clean()
        professional_tax_applicable = cleaned_data.get('professional_tax_applicable')
        professional_tax_amount = cleaned_data.get('professional_tax_amount')
        if professional_tax_applicable:
            if professional_tax_amount in (None, ''):
                self.add_error('professional_tax_amount', 'Enter the professional tax amount when PT applicable is enabled.')
        else:
            cleaned_data['professional_tax_amount'] = Decimal('0')

        sites = cleaned_data.get('sites') or []
        designations = cleaned_data.get('designations') or []
        if sites and not designations:
            self.add_error('designations', 'Select at least one designation for the selected sites.')
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)
        uploaded_photo = self.files.get('photo')
        uploaded_aadhaar = self.files.get('aadhaar_document')
        if uploaded_photo:
            store_employee_photo(instance, uploaded_photo)
        if uploaded_aadhaar:
            store_employee_aadhaar_document(instance, uploaded_aadhaar)
        if self.cleaned_data.get('same_as_permanent_address'):
            instance.current_address = instance.permanent_address
        selected_sites = list(self.cleaned_data.get('sites') or [])
        selected_designations = list(self.cleaned_data.get('designations') or [])
        primary_site = selected_sites[0] if selected_sites else None
        primary_designation = selected_designations[0].name if selected_designations else instance.designation
        instance.site = primary_site
        instance.designation = primary_designation or instance.designation
        if primary_site and not instance.branch:
            instance.branch = primary_site.branch
        if primary_site and not instance.field_officer:
            instance.field_officer = primary_site.field_officer
        if commit:
            instance.save()
            self.save_m2m()
            self.sync_site_assignments(instance, selected_sites, selected_designations)
        return instance

    def sync_site_assignments(self, instance, selected_sites, selected_designations):
        active_assignments = {movement.site_id: movement for movement in instance.movements.filter(to_date__isnull=True)}
        designation_names = [designation.name for designation in selected_designations]
        default_designation = designation_names[0] if designation_names else instance.designation

        for index, site in enumerate(selected_sites):
            designation_name = (
                designation_names[index]
                if index < len(designation_names)
                else default_designation
            )
            movement = active_assignments.pop(site.pk, None)
            if not movement:
                movement = EmploymentMovement(
                    employee=instance,
                    site=site,
                    from_date=instance.date_of_joining,
                )
            movement.designation = designation_name
            movement.save()

        for movement in active_assignments.values():
            movement.to_date = instance.date_of_exit or instance.date_of_joining
            movement.save(update_fields=['to_date'])


class EmploymentMovementForm(forms.ModelForm):
    class Meta:
        model = EmploymentMovement
        fields = ['site', 'designation']


EmploymentMovementFormSet = inlineformset_factory(
    Employee,
    EmploymentMovement,
    form=EmploymentMovementForm,
    extra=1,
    can_delete=True,
)
