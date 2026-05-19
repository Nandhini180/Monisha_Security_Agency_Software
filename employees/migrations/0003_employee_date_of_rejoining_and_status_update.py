from django.db import migrations, models


def set_draft_employees_active(apps, schema_editor):
    Employee = apps.get_model('employees', 'Employee')
    Employee.objects.filter(status='draft').update(status='active')


class Migration(migrations.Migration):

    dependencies = [
        ('employees', '0002_employee_professional_tax_amount_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='employee',
            name='date_of_rejoining',
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AlterField(
            model_name='employee',
            name='status',
            field=models.CharField(
                choices=[('active', 'Active'), ('exited', 'Exited'), ('rejoined', 'Rejoined')],
                default='active',
                max_length=20,
            ),
        ),
        migrations.RunPython(set_draft_employees_active, migrations.RunPython.noop),
    ]
