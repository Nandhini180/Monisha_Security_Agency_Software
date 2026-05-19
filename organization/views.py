from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView, View

from .forms import BranchForm, ClientForm, DesignationForm, FieldOfficerForm, SiteForm
from .display import DEFAULT_BRANCH_NAMES
from .models import Branch, Client, Designation, FieldOfficer, SalaryRule, Site


class ClientCreateView(LoginRequiredMixin, CreateView):
    model = Client
    form_class = ClientForm
    template_name = 'shared/form.html'
    success_url = reverse_lazy('client-list')


class ClientUpdateView(LoginRequiredMixin, UpdateView):
    model = Client
    form_class = ClientForm
    template_name = 'shared/form.html'
    success_url = reverse_lazy('client-list')


class ClientDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        client = get_object_or_404(Client, pk=pk)
        name = client.name
        client.delete()
        messages.success(request, f'Client {name} deleted successfully.')
        return redirect('client-list')


class ClientListView(LoginRequiredMixin, TemplateView):
    template_name = 'organization/client_list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        self.ensure_default_branches()
        context['clients'] = Client.objects.select_related('company', 'branch').order_by('name')
        return context

    def ensure_default_branches(self):
        companies = Client._meta.get_field('company').remote_field.model.objects.filter(is_active=True)
        for company in companies:
            for branch_name in DEFAULT_BRANCH_NAMES:
                if Branch.objects.filter(company=company, name__iexact=branch_name).exists():
                    continue
                Branch.objects.create(
                    company=company,
                    name=branch_name,
                    code=Branch.generate_code(company),
                    is_active=True,
                )


class SiteHubView(LoginRequiredMixin, TemplateView):
    template_name = 'organization/site_list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        edit_branch = self.get_branch_instance()
        edit_field_officer = self.get_field_officer_instance()
        edit_designation = self.get_designation_instance()
        edit_salary_rule = self.get_salary_rule_instance()
        edit_site = edit_salary_rule.site if edit_salary_rule else self.get_site_instance()

        context['branches'] = Branch.objects.select_related('company').order_by('company__name', 'name')
        context['field_officers'] = FieldOfficer.objects.select_related('company', 'branch').order_by('company__name', 'name')
        context['designations'] = Designation.objects.select_related('company').order_by('company__name', 'name')
        context['site_rules'] = SalaryRule.objects.select_related(
            'site',
            'site__company',
            'site__branch',
            'site__field_officer',
        ).order_by('site__company__name', 'site__branch__name', 'site__name', 'designation')
        context['branch_form'] = kwargs.get('branch_form') or BranchForm(prefix='branch', instance=edit_branch)
        context['field_officer_form'] = kwargs.get('field_officer_form') or FieldOfficerForm(
            prefix='field_officer',
            instance=edit_field_officer,
        )
        context['designation_form'] = kwargs.get('designation_form') or DesignationForm(
            prefix='designation',
            instance=edit_designation,
        )
        context['site_form'] = kwargs.get('site_form') or SiteForm(
            prefix='site',
            instance=edit_site,
            salary_rule=edit_salary_rule,
        )
        context['editing_branch'] = edit_branch
        context['editing_field_officer'] = edit_field_officer
        context['editing_designation'] = edit_designation
        context['editing_site_rule'] = edit_salary_rule
        return context

    def post(self, request, *args, **kwargs):
        action = request.POST.get('action')
        if action == 'delete_branch':
            branch = get_object_or_404(Branch, pk=request.POST.get('branch_id'))
            branch.delete()
            messages.success(request, 'Branch deleted successfully.')
            return redirect('site-list')

        if action == 'delete_field_officer':
            officer = get_object_or_404(FieldOfficer, pk=request.POST.get('field_officer_id'))
            officer.delete()
            messages.success(request, 'Field officer deleted successfully.')
            return redirect('site-list')

        if action == 'delete_designation':
            designation = get_object_or_404(Designation, pk=request.POST.get('designation_id'))
            designation.delete()
            messages.success(request, 'Designation deleted successfully.')
            return redirect('site-list')

        if action == 'delete_site_rule':
            rule = get_object_or_404(SalaryRule, pk=request.POST.get('salary_rule_id'))
            site = rule.site
            rule.delete()
            if site and not site.salary_rules.exists():
                site.delete()
            messages.success(request, 'Site salary setup deleted successfully.')
            return redirect('site-list')

        if action == 'branch':
            instance = self.get_branch_instance(from_post=True)
            form = BranchForm(request.POST, prefix='branch', instance=instance)
            if form.is_valid():
                form.save()
                messages.success(request, 'Branch saved successfully.')
                return redirect('site-list')
            messages.error(request, 'Please correct the branch details.')
            return self.render_to_response(self.get_context_data(branch_form=form))

        if action == 'field_officer':
            instance = self.get_field_officer_instance(from_post=True)
            form = FieldOfficerForm(request.POST, prefix='field_officer', instance=instance)
            if form.is_valid():
                form.save()
                messages.success(request, 'Field officer saved successfully.')
                return redirect('site-list')
            messages.error(request, 'Please correct the field officer details.')
            return self.render_to_response(self.get_context_data(field_officer_form=form))

        if action == 'designation':
            instance = self.get_designation_instance(from_post=True)
            form = DesignationForm(request.POST, prefix='designation', instance=instance)
            if form.is_valid():
                form.save()
                messages.success(request, 'Designation saved successfully.')
                return redirect('site-list')
            messages.error(request, 'Please correct the designation details.')
            return self.render_to_response(self.get_context_data(designation_form=form))

        if action == 'site':
            rule_instance = self.get_salary_rule_instance(from_post=True)
            site_instance = rule_instance.site if rule_instance else self.get_site_instance(from_post=True)
            form = SiteForm(request.POST, prefix='site', instance=site_instance, salary_rule=rule_instance)
            if form.is_valid():
                site, salary_rule = self.save_site_bundle(form, site_instance, rule_instance)
                updated_count = self.refresh_payroll_lines_for_salary_setup(site)
                messages.success(
                    request,
                    f'Site saved successfully for {site.name} - {salary_rule.designation}. Updated {updated_count} salary line(s).',
                )
                return redirect('site-list')
            messages.error(request, 'Please correct the site details.')
            return self.render_to_response(self.get_context_data(site_form=form))

        messages.error(request, 'Unknown action.')
        return redirect('site-list')

    def get_branch_instance(self, from_post=False):
        key = 'branch_id' if from_post else 'edit_branch'
        value = self.request.POST.get(key) if from_post else self.request.GET.get(key)
        return get_object_or_404(Branch, pk=value) if value else None

    def get_field_officer_instance(self, from_post=False):
        key = 'field_officer_id' if from_post else 'edit_field_officer'
        value = self.request.POST.get(key) if from_post else self.request.GET.get(key)
        return get_object_or_404(FieldOfficer, pk=value) if value else None

    def get_designation_instance(self, from_post=False):
        key = 'designation_id' if from_post else 'edit_designation'
        value = self.request.POST.get(key) if from_post else self.request.GET.get(key)
        return get_object_or_404(Designation, pk=value) if value else None

    def get_site_instance(self, from_post=False):
        key = 'site_id' if from_post else 'edit_site'
        value = self.request.POST.get(key) if from_post else self.request.GET.get(key)
        return get_object_or_404(Site, pk=value) if value else None

    def get_salary_rule_instance(self, from_post=False):
        key = 'salary_rule_id' if from_post else 'edit_salary_rule'
        value = self.request.POST.get(key) if from_post else self.request.GET.get(key)
        return get_object_or_404(SalaryRule.objects.select_related('site'), pk=value) if value else None

    def save_site_bundle(self, form, site_instance=None, salary_rule_instance=None):
        cleaned = form.cleaned_data
        client = cleaned['client']
        company = cleaned['company']
        branch = cleaned.get('branch')
        field_officer = cleaned.get('field_officer')

        site = site_instance or Site.objects.filter(
            company=company,
            client=client,
            branch=branch,
            field_officer=field_officer,
        ).first()
        if not site:
            site = Site(company=company, client=client)

        site.company = company
        site.branch = branch
        site.client = client
        site.field_officer = field_officer
        site.name = client.name
        site.address = cleaned.get('address', '')
        site.invoice_type = cleaned['invoice_type']
        site.default_salary_divisor = Site.SalaryDayDivisor.MONTH_DAYS
        site.exclude_sundays = cleaned['exclude_sundays']
        site.contract_start_date = cleaned.get('contract_start_date')
        site.contract_end_date = cleaned.get('contract_end_date')
        site.status = cleaned['status']
        site.save()

        designation = cleaned['designation']
        designation_name = ' '.join(designation.name.split())
        salary_rule = salary_rule_instance or SalaryRule.objects.filter(
            site=site,
            designation__iexact=designation_name,
        ).first()
        if not salary_rule:
            salary_rule = SalaryRule(site=site, designation=designation_name)

        salary_rule.designation = designation_name
        salary_rule.basic = cleaned.get('basic') or 0
        salary_rule.da = cleaned.get('da') or 0
        salary_rule.hra = cleaned.get('hra') or 0
        salary_rule.special_allowance = cleaned.get('special_allowance') or 0
        salary_rule.conveyance = cleaned.get('conveyance') or 0
        salary_rule.overtime_rate = cleaned.get('overtime_rate') or 0
        salary_rule.pf_gross = cleaned.get('pf_gross') or 0
        salary_rule.esi_gross = cleaned.get('esi_gross') or 0
        salary_rule.gross_salary = sum(
            [
                salary_rule.basic,
                salary_rule.da,
                salary_rule.hra,
                salary_rule.special_allowance,
                salary_rule.conveyance,
                salary_rule.overtime_rate,
                salary_rule.pf_gross,
                salary_rule.esi_gross,
            ]
        )
        salary_rule.save()
        return site, salary_rule

    def refresh_payroll_lines_for_salary_setup(self, site):
        from decimal import Decimal

        from payroll.views import PAYROLL_LINE_CALCULATED_FIELDS, PayrollSheetView
        from payroll.models import PayrollCycle, PayrollLine

        payroll_view = PayrollSheetView()
        matching_site_ids = payroll_view.matching_site_ids(site)
        cycles = PayrollCycle.objects.filter(site_id__in=matching_site_ids).select_related('site')
        updated_count = 0

        for cycle in cycles:
            employees = payroll_view.get_payroll_employee_queryset(cycle.site)
            attendance_map = payroll_view.get_attendance_map(cycle)
            advance_map, uniform_map = payroll_view.get_deduction_maps(cycle)
            dirty_lines = []
            lines = PayrollLine.objects.filter(payroll_cycle=cycle, employee__in=employees).select_related(
                'employee',
                'employee__site',
                'employee__branch',
                'employee__field_officer',
            )
            for line in lines:
                original_values = tuple(getattr(line, field_name) for field_name in PAYROLL_LINE_CALCULATED_FIELDS)
                line.apply_salary_rule_defaults(site=cycle.site)
                line.recalculate(
                    attendance_record=attendance_map.get(line.employee_id),
                    advance_balance=advance_map.get(line.employee_id, Decimal('0')),
                    uniform_balance=uniform_map.get(line.employee_id, Decimal('0')),
                )
                if tuple(getattr(line, field_name) for field_name in PAYROLL_LINE_CALCULATED_FIELDS) != original_values:
                    dirty_lines.append(line)

            if dirty_lines:
                PayrollLine.objects.bulk_update(dirty_lines, PAYROLL_LINE_CALCULATED_FIELDS)
                updated_count += len(dirty_lines)

        return updated_count
