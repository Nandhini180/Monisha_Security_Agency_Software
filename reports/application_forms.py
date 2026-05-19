from __future__ import annotations

from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, ImageOps
from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


MONISHA_COMPANY_CODE = 'MSA'
THIRUMALAI_COMPANY_CODE = 'TSA'
THIRUMALAI_COMPANY_ALIASES = {'TSA', 'TSS'}
A9_COMPANY_CODE = 'A9'
APPLICATION_TEMPLATE_COMPANY_CODES = {MONISHA_COMPANY_CODE, *THIRUMALAI_COMPANY_ALIASES, A9_COMPANY_CODE}
MONISHA_TEMPLATE_PATH = Path(settings.BASE_DIR) / 'data' / 'monisha_application_form_template.pdf'
APPLICATION_ASSET_DIR = Path(settings.BASE_DIR) / 'static' / 'billing' / 'invoice_manual' / 'assets'

APPLICATION_HEADER_CONFIGS = {
    MONISHA_COMPANY_CODE: {
        'code': MONISHA_COMPANY_CODE,
        'name': 'Monisha Security Agency',
        'display_name': 'MONISHA SECURITY AGENCY',
        'logo': 'reports/application_form/assets/logo.png',
        'address': 'Head Office : No.618, T.H. Road, Thai Apartment (Basement), Tondiarpet, Chennai - 600 081.',
        'phone_lines': ['Off : 4850 1183', 'Mob : 9381029301'],
    },
    THIRUMALAI_COMPANY_CODE: {
        'code': THIRUMALAI_COMPANY_CODE,
        'name': 'Thirumalai Security Service',
        'display_name': 'THIRUMALAI SECURITY SERVICE',
        'logo': 'billing/invoice_manual/assets/tss-logo-transparent.png',
        'address': 'No. 97/102, Kamaraj Colony, Ellayamudali Street,\nKorukkupet, Chennai - 600 021',
        'phone_lines': ['Ph : 044-2574 2099', 'Cell : 9884269996'],
    },
    A9_COMPANY_CODE: {
        'code': A9_COMPANY_CODE,
        'name': 'A9 Security and Allied Services',
        'display_name': 'A9 SECURITY AND ALLIED SERVICES',
        'logo': 'billing/invoice_manual/assets/a9-logo.png',
        'address': 'Ground Floor, No.117, Spencer Plaza, Phase II, 769, Anna Salai, Chennai - 600 002.',
        'subtitle': '(Security Agency & Manpower Outsourcing Service on Contract Basis)',
        'phone_lines': ['Ph : 044-42809299', 'Cell : 9841671099'],
    },
}


def company_has_application_template(company) -> bool:
    return bool(company and (company.code or '').upper() in APPLICATION_TEMPLATE_COMPANY_CODES and MONISHA_TEMPLATE_PATH.exists())


def application_template_config(company):
    code = (getattr(company, 'code', '') or '').upper()
    if code in THIRUMALAI_COMPANY_ALIASES:
        code = THIRUMALAI_COMPANY_CODE
    return APPLICATION_HEADER_CONFIGS.get(code, APPLICATION_HEADER_CONFIGS[MONISHA_COMPANY_CODE])


def employee_application_reference(employee):
    if not employee.employee_code:
        return str(employee.pk or '')
    return employee.employee_code.split('-')[-1]


def generate_employee_application_form(employee, *, save=True):
    if not company_has_application_template(employee.company):
        if save:
            clear_employee_application_form(employee)
        return None

    pdf_bytes = _build_application_form(employee)
    if save:
        _store_employee_application_form(employee, pdf_bytes)
    return pdf_bytes


def backfill_employee_application_forms(employees):
    for employee in employees:
        if company_has_application_template(employee.company) and not employee.application_form:
            generate_employee_application_form(employee, save=True)


def clear_employee_application_form(employee):
    existing_name = employee.application_form.name
    if existing_name and default_storage.exists(existing_name):
        default_storage.delete(existing_name)
    employee.__class__.objects.filter(pk=employee.pk).update(application_form='')
    employee.application_form.name = ''


def _store_employee_application_form(employee, pdf_bytes):
    existing_name = employee.application_form.name
    if existing_name and default_storage.exists(existing_name):
        default_storage.delete(existing_name)

    filename = f'employees/application_forms/{employee.employee_code.lower()}-application-form.pdf'
    stored_name = default_storage.save(filename, ContentFile(pdf_bytes))
    employee.__class__.objects.filter(pk=employee.pk).update(application_form=stored_name)
    employee.application_form.name = stored_name


def _build_application_form(employee) -> bytes:
    reader = PdfReader(str(MONISHA_TEMPLATE_PATH))
    template_page = reader.pages[0]
    page_width = float(template_page.mediabox.width)
    page_height = float(template_page.mediabox.height)

    overlay_stream = BytesIO()
    pdf_canvas = canvas.Canvas(overlay_stream, pagesize=(page_width, page_height))
    pdf_canvas.setTitle(f'{employee.employee_code} Application Form')
    if application_template_config(employee.company)['code'] != MONISHA_COMPANY_CODE:
        _draw_company_header(pdf_canvas, employee, page_width, page_height)
    _draw_monisha_fields(pdf_canvas, employee, page_width, page_height)
    pdf_canvas.save()

    overlay_stream.seek(0)
    overlay_page = PdfReader(overlay_stream).pages[0]
    template_page.merge_page(overlay_page)

    output = BytesIO()
    writer = PdfWriter()
    writer.add_page(template_page)
    writer.write(output)
    return output.getvalue()


def _draw_monisha_fields(pdf_canvas, employee, page_width, page_height):
    pdf_canvas.setFillColorRGB(0, 0, 0)

    # These coordinates target data/monisha_application_form_template.pdf
    # directly. The editable HTML sheet is similar, but its content starts lower
    # than the scanned PDF template, so scaling the CSS offsets misaligns values.
    value_x = 248
    _draw_value(pdf_canvas, employee_application_reference(employee), 125, 611, font_size=12)
    _draw_value(
        pdf_canvas,
        employee.date_of_joining.strftime('%d/%m/%Y') if employee.date_of_joining else '',
        450,
        604,
        font_size=12,
    )
    _draw_value(pdf_canvas, employee.full_name, value_x, 580, font_size=12)
    _draw_value(pdf_canvas, employee.father_or_husband_name, value_x, 537, font_size=12)
    _draw_value(pdf_canvas, str(employee.age or ''), value_x, 511, font_size=12)
    _draw_value(pdf_canvas, employee.qualification, value_x, 483, font_size=12)
    _draw_multiline_value(
        pdf_canvas,
        employee.current_address or employee.permanent_address,
        value_x,
        438,
        max_width=205,
        max_lines=4,
        font_size=12,
        line_height=14,
    )
    _draw_value(pdf_canvas, employee.nominee_name, value_x, 363, font_size=12)
    _draw_value(pdf_canvas, employee.experience, value_x, 294, font_size=12)
    _draw_value(pdf_canvas, employee.contact_number, value_x, 267, font_size=12)
    _draw_value(pdf_canvas, employee.emergency_number, value_x, 223, font_size=12)
    _draw_photo(pdf_canvas, employee)


def _draw_company_header(pdf_canvas, employee, page_width, page_height):
    config = application_template_config(employee.company)
    pdf_canvas.saveState()
    pdf_canvas.setFillColor(colors.white)
    pdf_canvas.rect(0, page_height - 160, page_width, 160, stroke=0, fill=1)
    pdf_canvas.setFillColor(colors.black)

    if config['code'] == THIRUMALAI_COMPANY_CODE:
        _draw_tss_header(pdf_canvas, page_width, page_height)
    elif config['code'] == A9_COMPANY_CODE:
        _draw_a9_header(pdf_canvas, page_width, page_height)

    pdf_canvas.restoreState()


def _draw_tss_header(pdf_canvas, page_width, page_height):
    logo_path = APPLICATION_ASSET_DIR / 'tss-logo-transparent.png'
    _draw_image_if_exists(pdf_canvas, logo_path, 78, page_height - 139, 108, 104)
    _draw_value(pdf_canvas, 'Ph : 044-2574 2099', page_width - 170, page_height - 36, font_name='Helvetica-Bold', font_size=10.5)
    _draw_value(pdf_canvas, 'Cell : 9884269996', page_width - 170, page_height - 53, font_name='Helvetica-Bold', font_size=10.5)
    _draw_centered(pdf_canvas, 'THIRUMALAI SECURITY SERVICE', page_width / 2 + 40, page_height - 76, 22, 'Helvetica-Bold')
    _draw_centered(
        pdf_canvas,
        'No. 97/102, Kamaraj Colony, Ellayamudali Street,',
        page_width / 2 + 40,
        page_height - 112,
        11.5,
        'Helvetica-Bold',
    )
    _draw_centered(
        pdf_canvas,
        'Korukkupet, Chennai - 600 021',
        page_width / 2 + 40,
        page_height - 130,
        11.5,
        'Helvetica-Bold',
    )


def _draw_a9_header(pdf_canvas, page_width, page_height):
    logo_path = APPLICATION_ASSET_DIR / 'a9-logo.png'
    _draw_image_if_exists(pdf_canvas, logo_path, 61, page_height - 111, 60, 48)
    _draw_value(pdf_canvas, 'Ph  : 044-42809299', page_width - 206, page_height - 50, font_name='Helvetica-Bold', font_size=10.5)
    _draw_value(pdf_canvas, 'Cell : 9841671099', page_width - 206, page_height - 67, font_name='Helvetica-Bold', font_size=10.5)
    _draw_value(pdf_canvas, 'A9 SECURITY AND ALLIED SERVICES', 138, page_height - 101, font_name='Helvetica-Bold', font_size=23)
    _draw_centered(
        pdf_canvas,
        '(Security Agency & Manpower Outsourcing Service on Contract Basis)',
        page_width / 2,
        page_height - 122,
        12.5,
        'Helvetica-Bold',
    )
    _draw_centered(
        pdf_canvas,
        'Ground Floor, No.117, Spencer Plaza, Phase II, 769, Anna Salai, Chennai - 600 002.',
        page_width / 2,
        page_height - 142,
        12,
        'Helvetica-Bold',
    )


def _draw_centered(pdf_canvas, value, x, y, font_size, font_name='Helvetica-Bold'):
    pdf_canvas.setFont(font_name, font_size)
    pdf_canvas.drawCentredString(x, y, value)


def _draw_image_if_exists(pdf_canvas, image_path, x, y, width, height):
    if not image_path.exists():
        return
    try:
        pdf_canvas.drawImage(str(image_path), x, y, width=width, height=height, preserveAspectRatio=True, mask='auto')
    except OSError:
        return


def _draw_value(pdf_canvas, value, x, y, font_name='Helvetica-Bold', font_size=12):
    pdf_canvas.setFont(font_name, font_size)
    pdf_canvas.drawString(x, y, str(value or ''))


def _draw_multiline_value(
    pdf_canvas,
    value,
    x,
    y,
    *,
    max_width,
    max_lines,
    font_name='Helvetica-Bold',
    font_size=12,
    line_height=14,
):
    lines = _wrap_text(pdf_canvas, str(value or ''), font_name, font_size, max_width)
    text_object = pdf_canvas.beginText()
    text_object.setTextOrigin(x, y)
    text_object.setFont(font_name, font_size)
    text_object.setLeading(line_height)
    for line in lines[:max_lines]:
        text_object.textLine(line)
    pdf_canvas.drawText(text_object)


def _wrap_text(pdf_canvas, value, font_name, font_size, max_width):
    if not value:
        return ['']

    words = value.replace('\r', ' ').replace('\n', ' ').split()
    lines = []
    current = ''
    for word in words:
        candidate = f'{current} {word}'.strip()
        if current and pdf_canvas.stringWidth(candidate, font_name, font_size) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or ['']


def _draw_photo(pdf_canvas, employee):
    if not employee.photo:
        return

    photo_width = 98
    photo_height = 111
    photo_pixel_size = (max(1, round(photo_width * 4)), max(1, round(photo_height * 4)))
    photo_x = 435
    photo_y = 482
    try:
        with Image.open(employee.photo.path) as opened_image:
            normalized = ImageOps.exif_transpose(opened_image).convert('RGB')
            canvas_image = ImageOps.fit(
                normalized,
                photo_pixel_size,
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
            image_buffer = BytesIO()
            canvas_image.save(image_buffer, format='PNG')
        image_buffer.seek(0)
        image = ImageReader(image_buffer)
        pdf_canvas.drawImage(image, photo_x, photo_y, width=photo_width, height=photo_height)
    except OSError:
        return
