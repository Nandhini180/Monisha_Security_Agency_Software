from django.db import migrations


def update_company_display_names(apps, schema_editor):
    Company = apps.get_model('organization', 'Company')
    names = {
        'MSA': 'Monisha Security Agency',
        'TSA': 'Thirumalai Security Service',
        'TSS': 'Thirumalai Security Service',
        'A9': 'A9 Security and Allied Services',
    }
    for code, name in names.items():
        Company.objects.filter(code__iexact=code).update(name=name, is_active=True)


class Migration(migrations.Migration):

    dependencies = [
        ('organization', '0003_salaryrule_esi_gross_salaryrule_pf_gross_designation'),
    ]

    operations = [
        migrations.RunPython(update_company_display_names, migrations.RunPython.noop),
    ]
