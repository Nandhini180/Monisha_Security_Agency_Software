import mimetypes

from django.core.management.base import BaseCommand

from employees.models import Employee


class Command(BaseCommand):
    help = 'Copy existing employee photo and Aadhaar files from file storage into PostgreSQL binary columns.'

    def handle(self, *args, **options):
        updated = 0
        for employee in Employee.objects.all().iterator():
            dirty_fields = []

            if employee.photo and not employee.photo_blob:
                employee.photo.open('rb')
                try:
                    employee.photo_blob = employee.photo.read()
                finally:
                    employee.photo.close()
                employee.photo_name = employee.photo_name or employee.photo.name.rsplit('/', 1)[-1]
                employee.photo_content_type = employee.photo_content_type or mimetypes.guess_type(employee.photo_name)[0] or ''
                dirty_fields.extend(['photo_blob', 'photo_name', 'photo_content_type'])

            if employee.aadhaar_document and not employee.aadhaar_document_blob:
                employee.aadhaar_document.open('rb')
                try:
                    employee.aadhaar_document_blob = employee.aadhaar_document.read()
                finally:
                    employee.aadhaar_document.close()
                employee.aadhaar_document_name = employee.aadhaar_document_name or employee.aadhaar_document.name.rsplit('/', 1)[-1]
                employee.aadhaar_document_content_type = (
                    employee.aadhaar_document_content_type
                    or mimetypes.guess_type(employee.aadhaar_document_name)[0]
                    or ''
                )
                dirty_fields.extend(
                    ['aadhaar_document_blob', 'aadhaar_document_name', 'aadhaar_document_content_type']
                )

            if employee.application_form and not employee.application_form_blob:
                employee.application_form.open('rb')
                try:
                    employee.application_form_blob = employee.application_form.read()
                finally:
                    employee.application_form.close()
                employee.application_form_name = employee.application_form_name or employee.application_form.name.rsplit('/', 1)[-1]
                employee.application_form_content_type = (
                    employee.application_form_content_type
                    or mimetypes.guess_type(employee.application_form_name)[0]
                    or 'application/pdf'
                )
                dirty_fields.extend(
                    ['application_form_blob', 'application_form_name', 'application_form_content_type']
                )

            if dirty_fields:
                employee.save(update_fields=dirty_fields)
                updated += 1

        self.stdout.write(self.style.SUCCESS(f'Migrated documents for {updated} employee(s).'))
