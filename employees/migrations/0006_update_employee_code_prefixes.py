from django.db import migrations


def update_employee_code_prefixes(apps, schema_editor):
    Employee = apps.get_model('employees', 'Employee')

    prefix_map = {
        'MSA': 'MSA',
        'TSA': 'TSS',
        'TSS': 'TSS',
        'A9': 'A9',
    }
    employees = list(
        Employee.objects.filter(company__code__in=prefix_map.keys())
        .select_related('company')
        .order_by('company__code', 'id')
    )

    for employee in employees:
        employee.employee_code = f'TEMP-{employee.pk}'
        employee.save(update_fields=['employee_code'])

    counters = {}
    for employee in employees:
        company_code = (employee.company.code or '').upper()
        prefix = prefix_map[company_code]
        counters[prefix] = counters.get(prefix, 0) + 1
        employee.employee_code = f'{prefix}-{counters[prefix]:05d}'
        employee.save(update_fields=['employee_code'])


class Migration(migrations.Migration):

    dependencies = [
        ('employees', '0005_employee_email'),
    ]

    operations = [
        migrations.RunPython(update_employee_code_prefixes, migrations.RunPython.noop),
    ]
