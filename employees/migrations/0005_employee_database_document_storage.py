from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('employees', '0004_employmentmovement_designation_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='employee',
            name='aadhaar_document_blob',
            field=models.BinaryField(blank=True, editable=False, null=True),
        ),
        migrations.AddField(
            model_name='employee',
            name='aadhaar_document_content_type',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='employee',
            name='aadhaar_document_name',
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name='employee',
            name='application_form_blob',
            field=models.BinaryField(blank=True, editable=False, null=True),
        ),
        migrations.AddField(
            model_name='employee',
            name='application_form_content_type',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='employee',
            name='application_form_name',
            field=models.CharField(blank=True, max_length=255),
        ),
        migrations.AddField(
            model_name='employee',
            name='photo_blob',
            field=models.BinaryField(blank=True, editable=False, null=True),
        ),
        migrations.AddField(
            model_name='employee',
            name='photo_content_type',
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name='employee',
            name='photo_name',
            field=models.CharField(blank=True, max_length=255),
        ),
    ]
