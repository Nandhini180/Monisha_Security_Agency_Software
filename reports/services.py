import csv
from io import StringIO

from django.http import HttpResponse
from django.template.loader import render_to_string


def render_html_document(template_name, context, filename):
    content = render_to_string(template_name, context)
    response = HttpResponse(content, content_type='text/html; charset=utf-8')
    response['Content-Disposition'] = f'inline; filename="{filename}"'
    return response


def csv_response(filename, headers, rows):
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    response = HttpResponse(buffer.getvalue(), content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
