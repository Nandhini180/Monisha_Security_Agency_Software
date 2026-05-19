from django.core.management.base import BaseCommand
from django.db import transaction

from employees.models import Employee


class Command(BaseCommand):
    help = 'Rewrite MSA, TSS/TSA, and A9 employee codes to PREFIX-00001 format.'

    company_codes = ('MSA', 'TSA', 'TSS', 'A9')

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show the changes without saving them.',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        employees = list(
            Employee.objects.filter(company__code__in=self.company_codes)
            .select_related('company')
            .order_by('company__code', 'id')
        )

        changes = self.build_changes(employees)
        if not changes:
            self.stdout.write(self.style.SUCCESS('All employee codes already match the company format.'))
            return

        for employee, new_code in changes:
            self.stdout.write(f'{employee.employee_code} -> {new_code} ({employee.full_name})')

        if dry_run:
            self.stdout.write(self.style.WARNING(f'Dry run only: {len(changes)} employee code(s) would change.'))
            return

        with transaction.atomic():
            for employee, _new_code in changes:
                employee.employee_code = f'TEMP-{employee.pk}'
                employee.save(update_fields=['employee_code'])
            for employee, new_code in changes:
                employee.employee_code = new_code
                employee.save(update_fields=['employee_code'])

        self.stdout.write(self.style.SUCCESS(f'Normalized {len(changes)} employee code(s).'))

    def build_changes(self, employees):
        counters = {}
        changes = []
        for employee in employees:
            prefix = Employee.employee_code_prefix(employee.company)
            counters[prefix] = counters.get(prefix, 0) + 1
            new_code = f'{prefix}-{counters[prefix]:05d}'
            if employee.employee_code != new_code:
                changes.append((employee, new_code))
        return changes
