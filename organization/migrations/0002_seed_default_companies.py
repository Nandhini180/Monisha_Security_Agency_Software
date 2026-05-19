from django.db import migrations


def seed_default_companies(apps, schema_editor):
    Company = apps.get_model('organization', 'Company')
    default_companies = [
        ('MSA', 'Monisha Security Agency'),
        ('TSA', 'Thirumalai Security Service'),
        ('A9', 'A9 Security and Allied Services'),
    ]
    for code, name in default_companies:
        Company.objects.update_or_create(
            code=code,
            defaults={
                'name': name,
                'is_active': True,
            },
        )


def remove_default_companies(apps, schema_editor):
    Company = apps.get_model('organization', 'Company')
    Company.objects.filter(code__in=['MSA', 'TSA', 'A9']).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('organization', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_default_companies, remove_default_companies),
    ]
