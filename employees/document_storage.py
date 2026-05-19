import mimetypes

from django.urls import reverse


def _store_uploaded_blob(instance, *, file_attr, blob_attr, name_attr, content_type_attr, uploaded_file):
    if not uploaded_file:
        return
    uploaded_file.seek(0)
    setattr(instance, blob_attr, uploaded_file.read())
    filename = getattr(uploaded_file, 'name', '') or ''
    setattr(instance, name_attr, filename)
    content_type = getattr(uploaded_file, 'content_type', '') or mimetypes.guess_type(filename)[0] or ''
    setattr(instance, content_type_attr, content_type)
    setattr(instance, file_attr, '')


def _store_generated_blob(instance, *, blob_attr, name_attr, content_type_attr, filename, content, content_type):
    setattr(instance, blob_attr, content)
    setattr(instance, name_attr, filename)
    setattr(instance, content_type_attr, content_type or mimetypes.guess_type(filename)[0] or 'application/octet-stream')


def _clear_blob(instance, *, file_attr, blob_attr, name_attr, content_type_attr):
    setattr(instance, file_attr, '')
    setattr(instance, blob_attr, None)
    setattr(instance, name_attr, '')
    setattr(instance, content_type_attr, '')


def _get_document_bytes(instance, *, file_attr, blob_attr):
    blob = getattr(instance, blob_attr)
    if blob:
        return bytes(blob)
    stored_file = getattr(instance, file_attr)
    if stored_file:
        stored_file.open('rb')
        try:
            return stored_file.read()
        finally:
            stored_file.close()
    return b''


def _get_document_url(instance, *, route_name, blob_attr, file_attr):
    if getattr(instance, blob_attr):
        return reverse(route_name, args=[instance.pk])
    stored_file = getattr(instance, file_attr)
    if stored_file:
        return stored_file.url
    return ''


def store_employee_photo(employee, uploaded_file):
    _store_uploaded_blob(
        employee,
        file_attr='photo',
        blob_attr='photo_blob',
        name_attr='photo_name',
        content_type_attr='photo_content_type',
        uploaded_file=uploaded_file,
    )


def store_employee_aadhaar_document(employee, uploaded_file):
    _store_uploaded_blob(
        employee,
        file_attr='aadhaar_document',
        blob_attr='aadhaar_document_blob',
        name_attr='aadhaar_document_name',
        content_type_attr='aadhaar_document_content_type',
        uploaded_file=uploaded_file,
    )


def store_employee_application_form(employee, pdf_bytes, filename):
    _store_generated_blob(
        employee,
        blob_attr='application_form_blob',
        name_attr='application_form_name',
        content_type_attr='application_form_content_type',
        filename=filename,
        content=pdf_bytes,
        content_type='application/pdf',
    )
    employee.application_form = ''


def clear_employee_application_form(employee):
    _clear_blob(
        employee,
        file_attr='application_form',
        blob_attr='application_form_blob',
        name_attr='application_form_name',
        content_type_attr='application_form_content_type',
    )


def get_employee_photo_bytes(employee):
    return _get_document_bytes(employee, file_attr='photo', blob_attr='photo_blob')


def get_employee_aadhaar_document_bytes(employee):
    return _get_document_bytes(employee, file_attr='aadhaar_document', blob_attr='aadhaar_document_blob')


def get_employee_application_form_bytes(employee):
    return _get_document_bytes(employee, file_attr='application_form', blob_attr='application_form_blob')


def get_employee_photo_url(employee):
    return _get_document_url(employee, route_name='employee-photo', blob_attr='photo_blob', file_attr='photo')


def get_employee_aadhaar_document_url(employee):
    return _get_document_url(
        employee,
        route_name='employee-aadhaar-document',
        blob_attr='aadhaar_document_blob',
        file_attr='aadhaar_document',
    )
