from __future__ import annotations

from datetime import timedelta
from io import BytesIO
from pathlib import Path

from django.conf import settings
from PIL import Image, ImageOps
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter, portrait
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from employees.document_storage import get_employee_photo_bytes


TSS_CODES = {'TSA', 'TSS'}


FONT_FALLBACKS = {
    'MSACooperBlack': 'Times-Bold',
    'MSAArial': 'Helvetica',
    'MSAArialBold': 'Helvetica-Bold',
    'MSAArialNarrow': 'Helvetica',
    'MSAArialNarrowBold': 'Helvetica-Bold',
    'MSAArialNarrowBoldItalic': 'Helvetica-BoldOblique',
}


COMPANY_CARD_CONFIGS = {
    'MSA': {
        'key': 'msa',
        'display_name': 'MONISHA\nSECURITY AGENCY',
        'subtitle': 'ISO 9001 - 2015 Certified Company',
        'employee_id_label': 'EMP ID No.',
        'address_label': 'Regd Office',
        'office_address': 'No: 619, Thai Apartments (Basement)\nT.H. Road, Tondiarpet, Chennai, Tamilnadu 600081',
        'email': 'monisha.security@gmail.com',
        'phone': '044-4850 1183',
        'primary': colors.HexColor('#0958aa'),
        'accent': colors.HexColor('#b51620'),
    },
    'TSA': {
        'key': 'tss',
        'display_name': 'THIRUMALAI SECURITY SERVICE',
        'subtitle': 'ISO 9001 - 2015 Certified Company',
        'employee_id_label': 'Emp ID No.',
        'address_label': 'Regd Office',
        'office_address': '97/102, Kamaraj Colony, Ellayamudali Street,\nKorukkupet, Chennai - 600021',
        'email': 'thirumalai_service@yahoo.com',
        'phone': '044-2574 2099',
        'primary': colors.HexColor('#053876'),
        'accent': colors.HexColor('#ffd525'),
    },
    'A9': {
        'key': 'a9',
        'display_name': 'A9 SECURITY\nAND ALLIED SERVICES',
        'subtitle': '',
        'employee_id_label': 'Emp ID',
        'address_label': 'Head Office',
        'office_address': 'No. 117, Ground Floor,\nSpencer Plaza, Phase II, 769 Anna Salai,\nChennai - 600 002.',
        'email': 'a9manpower@gmail.com',
        'phone': '044 - 4280 9299, Mob. No 98416 71099',
        'primary': colors.HexColor('#37363a'),
        'accent': colors.HexColor('#df1684'),
    },
}


def company_config(company):
    code = (getattr(company, 'code', '') or '').upper()
    if code in TSS_CODES:
        code = 'TSA'
    return COMPANY_CARD_CONFIGS.get(code, COMPANY_CARD_CONFIGS['MSA'])


def company_config_for_payload(employee, payload):
    template_key = (payload.get('template_key') or '').lower()
    for config in COMPANY_CARD_CONFIGS.values():
        if config['key'] == template_key:
            return config
    return company_config(employee.company)


def id_card_defaults(employee):
    config = company_config(employee.company)
    site_name = _active_site_name(employee)
    designation = _active_designation(employee)
    validity_date = _default_validity(employee)
    address = employee.current_address or employee.permanent_address
    office_address = config['office_address'] if config['key'] in {'msa', 'tss'} else employee.company.registered_address or config['office_address']

    return {
        'template_key': config['key'],
        'company_name': config['display_name'],
        'company_subtitle': config['subtitle'],
        'address_label': config['address_label'],
        'full_name': employee.full_name,
        'designation': designation,
        'employee_code': employee.employee_code,
        'site_name': site_name,
        'date_of_birth': employee.date_of_birth.strftime('%d-%m-%Y') if employee.date_of_birth else '',
        'date_of_birth_iso': employee.date_of_birth.isoformat() if employee.date_of_birth else '',
        'contact_number': employee.contact_number,
        'emergency_number': employee.emergency_number,
        'blood_group': '-',
        'residence_address': address,
        'office_address': office_address,
        'validity_upto': validity_date.strftime('%d-%m-%Y') if validity_date else '',
        'validity_upto_iso': validity_date.isoformat() if validity_date else '',
        'return_text': 'If found, please return the card to the Regd. Office Address.',
        'authorised_name': _authorised_name(config['key']),
        'phone': config['phone'],
        'email': config['email'],
        'layout': 'landscape',
        'print_layout': 'landscape',
    }


def id_card_payload(employee, source):
    payload = id_card_defaults(employee)
    for key in payload:
        if key in source:
            payload[key] = source.get(key, payload[key]).strip()
    if source.get('date_of_birth'):
        payload['date_of_birth'] = _display_date(source.get('date_of_birth'))
        payload['date_of_birth_iso'] = source.get('date_of_birth')
    if source.get('validity_upto'):
        payload['validity_upto'] = _display_date(source.get('validity_upto'))
        payload['validity_upto_iso'] = source.get('validity_upto')
    return payload


def generate_employee_id_card_pdf(employee, payload):
    config = company_config_for_payload(employee, payload)
    buffer = BytesIO()
    layout = (payload.get('layout') or payload.get('print_layout') or 'landscape').lower()
    page_size = portrait(letter) if layout == 'portrait' else landscape(letter)
    pdf = canvas.Canvas(buffer, pagesize=page_size)
    pdf.setTitle(f'{employee.employee_code} ID Card')
    page_width, page_height = page_size
    if config['key'] == 'msa':
        card_width, card_height = (697.0, 527.0)
    elif config['key'] == 'tss':
        card_width, card_height = (720.0, 543.0)
    else:
        card_width, card_height = (840, 593)

    if layout == 'portrait' and config['key'] in {'msa', 'tss', 'a9'}:
        horizontal_margin = 72
        vertical_margin = 144
        available_width = page_width - (horizontal_margin * 2)
        available_height = page_height - (vertical_margin * 2)
        scale = min(1.0, available_width / card_width, available_height / card_height)
        offset_x = horizontal_margin + ((available_width - (card_width * scale)) / 2)
        offset_y = page_height - vertical_margin - (card_height * scale)
    else:
        horizontal_margin = 72
        vertical_margin = 72
        available_width = page_width - (horizontal_margin * 2)
        available_height = page_height - (vertical_margin * 2)
        scale = min(1.0, available_width / card_width, available_height / card_height)
        offset_x = horizontal_margin + ((available_width - (card_width * scale)) / 2)
        offset_y = vertical_margin + ((available_height - (card_height * scale)) / 2)

    pdf.saveState()
    pdf.translate(offset_x, offset_y)
    pdf.scale(scale, scale)

    if config['key'] == 'msa':
        _draw_original_msa_card(pdf, employee, payload, config, card_width, card_height)
    elif config['key'] == 'a9':
        _draw_a9_card(pdf, employee, payload, config, card_width, card_height)
    elif config['key'] == 'tss':
        _draw_tss_card(pdf, employee, payload, config, card_width, card_height)
    pdf.restoreState()
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _draw_original_msa_card(pdf, employee, payload, config, width, height):
    _register_msa_fonts()
    blue = colors.HexColor('#0958aa')
    red = colors.HexColor('#ad151f')
    text = colors.HexColor('#22262c')
    source_width = 697.0
    source_height = 527.0
    sx = width / source_width
    sy = height / source_height
    font_scale = (sx + sy) / 2

    def x(value):
        return value * sx

    def y_from_top(value):
        return height - (value * sy)

    def size(value):
        return value * font_scale

    def draw_at(label, x_pos, top, font_size, font='MSAArial', color=text):
        _draw_text(pdf, label, x(x_pos), y_from_top(top), size(font_size), font, color)

    def centered_at(label, x_pos, top, font_size, font='MSAArial', color=text, max_width=None):
        _draw_centered(
            pdf,
            label,
            x(x_pos),
            y_from_top(top),
            size(font_size),
            font,
            color,
            max_width=x(max_width) if max_width else None,
        )

    def draw_polygon(points, color):
        pdf.setFillColor(color)
        path = pdf.beginPath()
        path.moveTo(x(points[0][0]), y_from_top(points[0][1]))
        for point_x, point_y in points[1:]:
            path.lineTo(x(point_x), y_from_top(point_y))
        path.close()
        pdf.drawPath(path, stroke=0, fill=1)

    pdf.setFillColor(blue)
    pdf.rect(0, 0, width, height, stroke=0, fill=1)
    draw_polygon([(0, 39), (125, 39), (179, 37), (347, 38), (347, 489), (151, 488), (0, 488)], colors.white)
    draw_polygon([(348, 38), (527, 37), (697, 39), (697, 490), (528, 490), (348, 489)], colors.white)

    pdf.setStrokeColor(colors.HexColor('#8da2b4'))
    pdf.setLineWidth(.45)
    pdf.line(x(347), y_from_top(0), x(347), y_from_top(527))

    _draw_msa_brand_lockup(pdf, x(386), y_from_top(126), x(272), x(86))

    dob = (payload['date_of_birth'] or '-').replace('-', '.')
    draw_at('D.O.B.', 50, 112, 17, 'MSAArialBold')
    draw_at(f': {dob}', 142, 112, 17, 'MSAArialBold')
    draw_at('Contact No.', 50, 147, 17, 'MSAArialBold')
    draw_at(f": {payload['contact_number'] or '-'}", 142, 147, 17, 'MSAArialBold')
    draw_at('Emergency', 50, 181, 17, 'MSAArialBold')
    draw_at('Contact No.', 50, 202, 17, 'MSAArialBold')
    draw_at(f": {payload['emergency_number'] or '-'}", 142, 181, 17, 'MSAArialBold')

    draw_at('Residence Address:', 50, 229, 15, 'MSAArial')
    address_lines = _wrap_text(pdf, payload['residence_address'] or '-', 'MSAArialBold', size(16), x(250))
    line_top = 255
    for line in address_lines[:4]:
        draw_at(line.upper(), 50, line_top, 16, 'MSAArialBold')
        line_top += 25

    _draw_msa_signature(pdf, x(100), y_from_top(493), scale=font_scale)

    _draw_photo(pdf, employee, x(451), y_from_top(318), x(143), y_from_top(166) - y_from_top(318), config, rounded=True, stroke=False, scale=5)
    centered_at(payload['full_name'] or '-', 522, 342, 16, 'MSAArialBold', text, max_width=230)
    centered_at(payload['designation'] or '-', 522, 362, 15, 'MSAArial', text, max_width=230)
    centered_at(f"{config['employee_id_label']}: {payload['employee_code'] or '-'}", 522, 382, 14, 'MSAArial', text, max_width=230)
    for index, line in enumerate(_wrap_text(pdf, f"Site : {payload['site_name'] or '-'}", 'MSAArial', size(16), x(260))[:2]):
        centered_at(line, 522, 404 + (index * 16), 14, 'MSAArial', text)

    _draw_msa_office_address(pdf, x(370), y_from_top(490), x(304), x(70))


def _register_msa_fonts():
    fonts = {
        'MSACooperBlack': r'C:\Windows\Fonts\COOPBL.TTF',
        'MSAArial': r'C:\Windows\Fonts\arial.ttf',
        'MSAArialBold': r'C:\Windows\Fonts\arialbd.ttf',
        'MSAArialNarrow': r'C:\Windows\Fonts\ARIALN.TTF',
        'MSAArialNarrowBold': r'C:\Windows\Fonts\ARIALNB.TTF',
        'MSAArialNarrowBoldItalic': r'C:\Windows\Fonts\ARIALNBI.TTF',
    }
    for name, filename in fonts.items():
        if name not in pdfmetrics.getRegisteredFontNames() and Path(filename).exists():
            pdfmetrics.registerFont(TTFont(name, filename))


def _safe_font(font):
    if font in pdfmetrics.getRegisteredFontNames() or font in pdfmetrics.standardFonts:
        return font
    return FONT_FALLBACKS.get(font, 'Helvetica')


def _draw_msa_logo(pdf, x, y, width, height):
    asset = _asset_path('msa-logo.png')
    if not asset.exists():
        asset = _asset_path('msa-logo.jpeg')
    if asset.exists():
        pdf.drawImage(str(asset), x, y, width=width, height=height, mask='auto', preserveAspectRatio=True)


def _draw_msa_brand_lockup(pdf, x, y, width, height):
    logo = _asset_path('msa-logo.png')
    company_name = _asset_path('msa-company-name.png')
    if logo.exists() and company_name.exists():
        pdf.drawImage(str(logo), x, y + (8 * (height / 86)), width=70 * (width / 272), height=76 * (height / 86), mask='auto', preserveAspectRatio=True)
        pdf.drawImage(str(company_name), x + (78 * (width / 272)), y - (1 * (height / 86)), width=202 * (width / 272), height=89 * (height / 86), mask='auto')
        return
    asset = _asset_path('msa-brand-lockup.png')
    if asset.exists():
        pdf.drawImage(str(asset), x, y, width=width, height=height, mask='auto', preserveAspectRatio=True)
        return
    _draw_msa_logo(pdf, x, y + 18, 82, 67)
    _draw_text(pdf, 'ISO 9001 - 2015 Certified Company', x + 115, y + 70, 14, 'MSAArialNarrowBold', colors.HexColor('#18288c'))
    _draw_text(pdf, 'MONISHA', x + 115, y + 39, 38, 'MSACooperBlack', colors.HexColor('#ad151f'))
    _draw_text(pdf, 'SECURITY AGENCY', x + 115, y + 13, 24, 'MSACooperBlack', colors.HexColor('#ad151f'))


def _draw_msa_office_address(pdf, x, y, width, height):
    asset = _asset_path('msa-office-address.png')
    if asset.exists():
        pdf.drawImage(str(asset), x + (12 * (width / 304)), y + (8 * (height / 70)), width=280 * (width / 304), height=56 * (height / 70), mask='auto', preserveAspectRatio=True)


def _draw_msa_signature(pdf, x, y, scale=1):
    asset = _asset_path('msa-authorised-signatory.png')
    if asset and asset.exists():
        pdf.drawImage(str(asset), x + (22 * scale), y + (18 * scale), width=175 * scale, height=111 * scale, mask='auto', preserveAspectRatio=True)
        return
    asset = _signature_path('msa')
    if asset and asset.exists():
        image_buffer = _transparent_white_image(asset)
        source = ImageReader(image_buffer) if image_buffer else str(asset)
        pdf.drawImage(source, x, y + (45 * scale), width=50 * scale, height=38 * scale, mask='auto', preserveAspectRatio=True)
    _draw_centered(pdf, 'Authorised Signatory', x + (88 * scale), y, 15 * scale, 'MSAArialNarrowBoldItalic', colors.HexColor('#075da8'))


def _transparent_white_image(asset):
    try:
        with Image.open(asset) as opened_image:
            image = ImageOps.exif_transpose(opened_image).convert('RGBA')
            pixels = image.load()
            for y in range(image.height):
                for x in range(image.width):
                    red, green, blue, alpha = pixels[x, y]
                    if red > 238 and green > 238 and blue > 238:
                        pixels[x, y] = (red, green, blue, 0)
            image_buffer = BytesIO()
            image.save(image_buffer, format='PNG')
            image_buffer.seek(0)
            return image_buffer
    except OSError:
        return None
    return None


def _msa_office_lines(payload):
    address = ' '.join(str(payload.get('office_address') or '').split())
    replacements = [
        ('Head Office :', ''),
        ('Head Office:', ''),
        ('Regd Office :', ''),
        ('Regd Office:', ''),
    ]
    for old, new in replacements:
        address = address.replace(old, new).strip()
    if not address:
        address = 'No: 619, Thai Apartments (Basement) T.H. Road, Tondiarpet, Chennai, Tamilnadu 600081'
    if ' T.H. Road' in address:
        first, second = address.split(' T.H. Road', 1)
        address_lines = [f'Regd Office: {first}', f'T.H. Road{second}']
    else:
        address_lines = [f'Regd Office: {address}']
    return [
        *address_lines[:2],
        f"Email: {payload.get('email') or 'monisha.security@gmail.com'}",
        f"Tel: {payload.get('phone') or '044-4850 1183'}",
    ]


def _draw_back_side(pdf, payload, config, width, height):
    x = 58
    top = height - (122 if config['key'] != 'a9' else 150)
    label_gap = 120 if config['key'] != 'a9' else 150
    field_size = 13 if config['key'] != 'a9' else 17
    line_height = 16 if config['key'] != 'a9' else 22
    fields = [
        ('D.O.B.', payload['date_of_birth'] or '-'),
        ('Contact No.', payload['contact_number'] or '-'),
        ('Emergency\nContact No.', payload['emergency_number'] or '-'),
    ]
    pdf.setFillColor(colors.HexColor('#20272d'))
    for label, value in fields:
        _draw_multiline(pdf, label, x, top, field_size, 'Helvetica-Bold', line_height)
        _draw_text(pdf, ':', x + label_gap, top, field_size, 'Helvetica-Bold')
        _draw_multiline(pdf, value, x + label_gap + 26, top, field_size, 'Helvetica-Bold', line_height, max_width=210)
        top -= 56 if '\n' not in label else 76

    _draw_text(pdf, 'Residence Address :', x, top, field_size, 'Helvetica')
    top -= 28
    _draw_multiline(pdf, payload['residence_address'] or '-', x, top, field_size, 'Helvetica-Bold', line_height + 3, max_width=300, max_lines=5)

    _draw_signature(pdf, 246 if config['key'] != 'a9' else 230, 58, config)


def _draw_front_side(pdf, employee, payload, config, width, height):
    left = width / 2
    center = left + (width / 4)
    logo_y = height - 116
    if config['key'] == 'a9':
        logo_y = height - 76
    logo_x = center - (112 if config['key'] == 'msa' else 128 if config['key'] == 'tss' else 40)
    if config['key'] == 'a9':
        logo_x = center - 32
    _draw_logo(pdf, logo_x, logo_y - 18, config)
    pdf.setFillColor(config['primary'])
    if config['key'] == 'msa':
        pdf.setFillColor(config['accent'])
    if config['key'] == 'tss':
        pdf.setFillColor(config['accent'])

    if payload['company_subtitle']:
        subtitle_x = center + 28 if config['key'] == 'msa' else center + 50 if config['key'] == 'tss' else center - 20
        _draw_text(pdf, payload['company_subtitle'], subtitle_x, logo_y + 24, 9, 'Helvetica-Bold', colors.HexColor('#0958aa') if config['key'] == 'msa' else colors.black)

    company_lines = str(payload['company_name']).splitlines()
    company_size = 25 if config['key'] == 'msa' else 27 if config['key'] == 'tss' else 30
    line_y = height - 132 if config['key'] == 'a9' else logo_y
    title_x = center + (80 if config['key'] == 'msa' else 70 if config['key'] == 'tss' else 0)
    for line in company_lines:
        font = 'Times-Bold' if config['key'] == 'a9' else 'Helvetica-Bold'
        title_color = config['accent'] if config['key'] in {'msa', 'tss'} else config['primary']
        max_width = 285 if config['key'] == 'msa' else 300 if config['key'] == 'tss' else 380
        _draw_centered(pdf, line, title_x, line_y, company_size, font, title_color, max_width=max_width)
        line_y -= 34

    photo_w = 168 if config['key'] != 'a9' else 186
    photo_h = 186 if config['key'] != 'a9' else 216
    photo_x = center - (photo_w / 2)
    photo_y = 230 if config['key'] == 'msa' else 178
    if config['key'] == 'a9':
        photo_y = 190
    _draw_photo(pdf, employee, photo_x, photo_y, photo_w, photo_h, config)

    name_y = photo_y - 25
    name_size = 17 if config['key'] != 'a9' else 24
    body_size = 12 if config['key'] != 'a9' else 18
    _draw_centered(pdf, payload['full_name'] or '-', center, name_y, name_size, 'Helvetica-Bold', config['primary'])
    _draw_centered(pdf, payload['designation'] or '-', center, name_y - 23, body_size, 'Helvetica')
    _draw_centered(pdf, f"{config['employee_id_label']} : {payload['employee_code'] or '-'}", center, name_y - 45, body_size, 'Helvetica')
    _draw_centered(pdf, f"Site: {payload['site_name'] or '-'}", center, name_y - 70, body_size if config['key'] == 'a9' else 11, 'Helvetica', max_width=360)

    office_y = 62 if config['key'] != 'a9' else 78
    office_size = 8 if config['key'] != 'a9' else 10
    _draw_centered(pdf, f"{config['address_label']} : {payload['office_address'].replace(chr(10), ' ')}", center, office_y, office_size, 'Helvetica-Bold', max_width=360)
    _draw_centered(pdf, f"Tel: {payload['phone']}  Email: {payload['email']}", center, office_y - (32 if config['key'] == 'a9' else 16), office_size - 1, 'Helvetica-Bold', max_width=370)


def _draw_tss_card(pdf, employee, payload, config, width, height):
    _register_msa_fonts()
    left_w = width / 2
    right_x = left_w
    right_w = width / 2
    blue = config['primary']
    yellow = config['accent']
    dark_text = colors.HexColor('#111111')

    pdf.setFillColor(colors.white)
    pdf.rect(0, 0, left_w, height, stroke=0, fill=1)
    pdf.setFillColor(blue)
    pdf.rect(right_x, 0, right_w, height, stroke=0, fill=1)
    pdf.setStrokeColor(colors.HexColor('#b9c0c9'))
    pdf.setLineWidth(0.65)
    pdf.line(left_w, 0, left_w, height)
    pdf.setStrokeColor(blue)
    pdf.setLineWidth(1)
    pdf.rect(0.5, 0.5, width - 1, height - 1, stroke=1, fill=0)

    label_x = 38
    colon_x = 167
    value_x = 185
    top_y = height - 102
    field_size = 19
    label_font = 'Times-Bold'
    body_font = 'Times-Bold'
    line_gap = 27

    fields = [
        ('D.O.B.', (payload['date_of_birth'] or '-').replace('-', '.')),
        ('Contact No.', payload['contact_number'] or '-'),
    ]
    for index, (label, value) in enumerate(fields):
        y = top_y - (index * line_gap)
        _draw_text(pdf, label, label_x, y, field_size, label_font, dark_text)
        _draw_text(pdf, ':', colon_x, y, field_size, label_font, dark_text)
        _draw_text(pdf, value, value_x, y, field_size, body_font, dark_text)

    emergency_y = top_y - (2 * line_gap)
    _draw_text(pdf, 'Emergency', label_x, emergency_y, field_size, label_font, dark_text)
    _draw_text(pdf, ':', colon_x, emergency_y, field_size, label_font, dark_text)
    _draw_text(pdf, payload['emergency_number'] or '-', value_x, emergency_y, field_size, body_font, dark_text)
    _draw_text(pdf, 'contact No.', label_x, emergency_y - 25, field_size, label_font, dark_text)

    address_top = emergency_y - 58
    address_size = 19
    _draw_text(pdf, 'Residence Address:', label_x, address_top, address_size, 'Times-Bold', dark_text)
    _draw_wrapped_text_in_area(
        pdf,
        payload['residence_address'] or '-',
        label_x,
        address_top - 30,
        left_w - 76,
        232,
        address_size,
        'Times-Bold',
        dark_text,
        line_height=24,
        min_size=14,
    )

    _draw_tss_office_address(pdf, left_w / 2, 124, width=310, height=112, payload=payload, config=config)
    _draw_tss_signature(pdf, (left_w / 2) + 74, 38, width=155, height=78)

    brand_y = height - 152
    _draw_tss_brand_lockup(pdf, right_x + 32, brand_y + 17, right_w - 50, 116, payload, yellow)

    photo_w = 166
    photo_h = 198
    photo_x = right_x + ((right_w - photo_w) / 2)
    photo_y = 181
    _draw_photo(pdf, employee, photo_x, photo_y, photo_w, photo_h, config, rounded=True, stroke=False, scale=8)

    detail_center = right_x + (right_w / 2)
    name_y = photo_y - 45
    _draw_centered(pdf, payload['full_name'] or '-', detail_center, name_y, 23, 'Times-Bold', yellow, max_width=right_w - 56)
    _draw_centered(pdf, payload['designation'] or '-', detail_center, name_y - 32, 20, 'Times-Bold', colors.white, max_width=right_w - 56)
    _draw_centered(pdf, f"{config['employee_id_label']} : {payload['employee_code'] or '-'}", detail_center, name_y - 60, 18, 'Times-Bold', colors.white, max_width=right_w - 56)

    site_lines = _wrap_text(pdf, f"Site name: {payload['site_name'] or '-'}", 'Times-Bold', 22, right_w - 58)
    for index, line in enumerate(site_lines[:2]):
        _draw_centered(pdf, line, detail_center, name_y - 90 - (index * 28), 22, 'Times-Bold', colors.white)


def _draw_tss_office_address(pdf, center_x, y, width, height, payload=None, config=None):
    payload = payload or {}
    config = config or COMPANY_CARD_CONFIGS['TSA']
    office_address = str(payload.get('office_address') or config['office_address'])
    address_text = ' '.join(office_address.replace('\r', ' ').split())
    lines = [
        f"{config['address_label']}:",
        '97/102, Kamaraj Colony,',
        'Ellayamudali Street, Korukkupet,',
        'Chennai - 600021',
        f"Email : {payload.get('email') or config['email']}",
        f"Tel : {payload.get('phone') or config['phone']}",
    ]
    if address_text and '97/102, Kamaraj Colony' not in address_text:
        wrapped_address = _wrap_text(pdf, address_text, 'MSAArialNarrowBold', 10.5, width)
        lines = [
            f"{config['address_label']}:",
            *wrapped_address[:3],
            f"Email : {payload.get('email') or config['email']}",
            f"Tel : {payload.get('phone') or config['phone']}",
        ]
    line_height = 13.5
    start_y = y + height - 20
    for index, line in enumerate(lines):
        _draw_centered(pdf, line, center_x, start_y - (index * line_height), 10.5, 'MSAArialNarrowBold', colors.HexColor('#123652'), max_width=width)


def _draw_tss_brand_lockup(pdf, x, y, width, height, payload, yellow):
    emblem_w = 94
    emblem_h = 82
    text_x = x + 94
    text_w = width - 94
    text_center = text_x + (text_w / 2)
    logo_asset = _asset_path('tss-emblem-clean.png')
    if logo_asset.exists():
        pdf.drawImage(str(logo_asset), x, y + 15, width=emblem_w, height=emblem_h, mask='auto', preserveAspectRatio=True)

    company_name_asset = _asset_path('tss-company-name.png')
    if company_name_asset.exists():
        subtitle = payload.get('company_subtitle') or 'ISO 9001 - 2015 Certified Company'
        _draw_centered(pdf, subtitle, text_center, y + height - 19, 10.5, 'Helvetica-Bold', colors.white, max_width=text_w)
        pdf.drawImage(str(company_name_asset), text_x, y + 8, width=text_w, height=height - 38, mask='auto', preserveAspectRatio=True)
        return

    top_y = y + height - 22
    subtitle = payload.get('company_subtitle') or 'ISO 9001 - 2015 Certified Company'
    _draw_centered(pdf, subtitle, text_center, top_y, 10.5, 'Helvetica-Bold', colors.white, max_width=text_w)
    _draw_centered(pdf, 'THIRUMALAI', text_center, top_y - 24, 35, 'MSAArialNarrowBold', yellow, max_width=text_w)
    _draw_centered(pdf, 'SECURITY SERVICE', text_center, top_y - 58, 25, 'MSAArialNarrowBold', yellow, max_width=text_w)


def _draw_tss_signature(pdf, center_x, y, width, height):
    asset = _asset_path('tss-authorised-signatory.png')
    if asset.exists():
        pdf.drawImage(str(asset), center_x - (width / 2), y, width=width, height=height, mask='auto', preserveAspectRatio=True)
        return
    _draw_signature(pdf, center_x - 45, y, COMPANY_CARD_CONFIGS['TSA'])


def _draw_tss_background(pdf, width, height, config):
    pdf.setFillColor(colors.white)
    pdf.rect(0, 0, width, height, stroke=0, fill=1)
    pdf.setFillColor(config['primary'])
    pdf.rect(width / 2, 0, width / 2, height, stroke=0, fill=1)
    pdf.setFillColor(config['accent'])
    pdf.wedge(width / 2 - 72, -90, width + 170, 286, 18, 166, stroke=0, fill=1)
    pdf.setFillColor(colors.white)
    pdf.wedge(width / 2 - 72, -54, width + 170, 256, 18, 166, stroke=0, fill=1)
    pdf.setFillColor(config['primary'])
    path = pdf.beginPath()
    path.moveTo(width / 2, 0)
    path.lineTo(width, 0)
    path.lineTo(width, 104)
    path.lineTo(width / 2 + 250, 64)
    path.lineTo(width / 2, 48)
    path.close()
    pdf.drawPath(path, stroke=0, fill=1)
    pdf.setStrokeColor(colors.HexColor('#b8b8b8'))
    pdf.line(width / 2, 0, width / 2, height)


def _draw_a9_card(pdf, employee, payload, config, width, height):
    _register_msa_fonts()
    side_w = width / 2
    purple = colors.HexColor('#8f409c')
    purple_light = colors.HexColor('#bd69ae')
    dark = colors.HexColor('#202020')

    pdf.setFillColor(colors.white)
    pdf.rect(0, 0, width, height, stroke=0, fill=1)
    pdf.setStrokeColor(colors.black)
    pdf.setLineWidth(2)
    pdf.rect(10, 8, width - 20, height - 16, stroke=1, fill=0)
    pdf.line(side_w, 8, side_w, height - 8)

    for side_x in (0, side_w):
        _draw_a9_panel_border(pdf, side_x, 0, side_w, height, purple, purple_light)

    _draw_a9_back_side(pdf, payload, side_w, height, dark)
    _draw_a9_front_side(pdf, employee, payload, config, side_w, height, dark)


def _draw_a9_panel_border(pdf, x, y, width, height, purple, purple_light):
    inset = 24
    border = 16
    pdf.setFillColor(purple)
    pdf.rect(x + inset, y + inset, width - (inset * 2), border, stroke=0, fill=1)
    pdf.rect(x + inset, y + height - inset - border, width - (inset * 2), border, stroke=0, fill=1)
    pdf.rect(x + inset, y + inset, border, height - (inset * 2), stroke=0, fill=1)
    pdf.rect(x + width - inset - border, y + inset, border, height - (inset * 2), stroke=0, fill=1)
    pdf.setFillColor(purple_light)
    pdf.rect(x + inset + border, y + height - inset - border, width - (inset * 2) - border, 9, stroke=0, fill=1)
    pdf.rect(x + width - inset - border, y + inset + border, 9, height - (inset * 2) - border, stroke=0, fill=1)


def _draw_a9_back_side(pdf, payload, side_w, height, dark):
    x = 84
    colon_x = 198
    value_x = 222
    top = height - 132
    label_size = 17
    body_size = 17
    line_height = 22
    rows = [
        ('D.O.B.', payload['date_of_birth'] or '-'),
        ('Contact No.', payload['contact_number'] or '-'),
        ('Blood Group', payload.get('blood_group') or '-'),
        ('Emergency\nContact No.', payload['emergency_number'] or '-'),
    ]
    for label, value in rows:
        _draw_multiline(pdf, label, x, top, label_size, 'Helvetica-Bold', line_height)
        _draw_text(pdf, ':', colon_x, top, label_size, 'Helvetica-Bold', dark)
        _draw_multiline(pdf, value, value_x, top, body_size, 'Helvetica-Bold', line_height, max_width=150, max_lines=2)
        top -= 44 if '\n' not in label else 60

    _draw_text(pdf, 'Residence Address :', x, top - 4, 17, 'Helvetica', dark)
    address_top = top - 38
    _draw_wrapped_text_in_area(
        pdf,
        payload['residence_address'] or '-',
        x,
        address_top,
        side_w - 140,
        178,
        17,
        'Helvetica-Bold',
        dark,
        line_height=24,
        min_size=12,
    )
    signature = _asset_path('a9-authorised-signatory.png')
    if signature.exists():
        pdf.drawImage(str(signature), side_w - 198, 98, width=142, height=65, mask='auto', preserveAspectRatio=True)
    else:
        _draw_signature(pdf, side_w - 172, 106, COMPANY_CARD_CONFIGS['A9'])


def _draw_a9_front_side(pdf, employee, payload, config, side_w, height, dark):
    left = side_w
    center = left + (side_w / 2)

    logo = _asset_path('a9-logo-full.png')
    if not logo.exists():
        logo = _asset_path('a9-logo.png')
    if logo.exists():
        pdf.drawImage(str(logo), center - 43, height - 105, width=86, height=64, mask='auto', preserveAspectRatio=True)
    _draw_centered(pdf, 'A9 SECURITY', center, height - 116, 24, 'Times-Bold', dark, max_width=330)
    _draw_centered(pdf, 'AND ALLIED SERVICES', center, height - 144, 24, 'Times-Bold', dark, max_width=350)

    photo_w = 150
    photo_h = 170
    photo_x = center - (photo_w / 2)
    photo_y = height - 343
    _draw_photo(pdf, employee, photo_x, photo_y, photo_w, photo_h, config, rounded=False, stroke=False, scale=6)

    name_y = photo_y - 26
    _draw_centered(pdf, payload['full_name'] or '-', center, name_y, 23, 'Helvetica-Bold', dark, max_width=side_w - 82)
    _draw_centered(pdf, payload['designation'] or '-', center, name_y - 28, 17, 'Helvetica', dark, max_width=side_w - 82)
    _draw_centered(pdf, f"Emp ID : {payload['employee_code'] or '-'}", center, name_y - 51, 17, 'Helvetica', dark, max_width=side_w - 82)

    site_lines = _wrap_text(pdf, f"Site: {payload['site_name'] or '-'}", 'Helvetica', 17, side_w - 72)
    for index, line in enumerate(site_lines[:2]):
        _draw_centered(pdf, line, center, name_y - 78 - (index * 19), 17, 'Helvetica', dark)

    address = _asset_path('a9-office-address.png')
    if address.exists():
        pdf.drawImage(str(address), center - 126, 34, width=252, height=91, mask='auto', preserveAspectRatio=True)
    else:
        _draw_centered(pdf, f"{config['address_label']} : {payload['office_address'].replace(chr(10), ' ')}", center, 96, 11, 'Helvetica-Bold', dark, max_width=310)
        _draw_centered(pdf, f"Tel. No.: {payload['phone']}", center, 68, 10, 'Helvetica-Bold', dark, max_width=310)
        _draw_centered(pdf, f"Email : {payload['email']}", center, 48, 10, 'Helvetica-Bold', dark, max_width=310)


def _draw_a9_background(pdf, width, height, config):
    pdf.setFillColor(colors.white)
    pdf.rect(0, 0, width, height, stroke=0, fill=1)
    for points, color in [
        ([(0, height), (188, height), (0, height - 76)], '#7a2f96'),
        ([(0, height - 76), (186, height), (360, height), (0, height - 140)], '#f2769d'),
        ([(290, height), (420, height - 44), (420, height - 222)], '#f2769d'),
        ([(420, height), (522, height - 88), (420, height - 248)], '#d8d8d8'),
        ([(260, height), (420, height - 60), (328, height - 170)], '#75309b'),
        ([(width, height), (width - 140, height), (width, height - 140)], '#7a2f96'),
        ([(width, 0), (width - 150, 0), (width, 128)], '#d8d8d8'),
        ([(0, 0), (155, 0), (0, 40)], '#e84c96'),
        ([(width / 2, 0), (width / 2 + 90, 82), (width / 2, 160)], '#f07b94'),
    ]:
        pdf.setFillColor(colors.HexColor(color))
        path = pdf.beginPath()
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
        path.close()
        pdf.drawPath(path, stroke=0, fill=1)
    pdf.setStrokeColor(colors.HexColor('#d4d4d4'))
    pdf.line(width / 2, 0, width / 2, height)


def _draw_logo(pdf, x, y, config):
    pdf.saveState()
    asset = _asset_path(f"{config['key']}-logo.png")
    if asset.exists():
        if config['key'] == 'msa':
            pdf.drawImage(str(asset), x, y - 16, width=70, height=84, mask='auto')
        elif config['key'] == 'tss':
            pdf.drawImage(str(asset), x, y - 10, width=72, height=84, mask='auto')
        else:
            pdf.drawImage(str(asset), x, y, width=64, height=50, mask='auto')
    else:
        _draw_centered(pdf, config['key'].upper(), x + 25, y + 4, 20, 'Helvetica-Bold', config['primary'])
    pdf.restoreState()


def _draw_photo(pdf, employee, x, y, width, height, config, rounded=False, stroke=True, scale=4):
    radius = 9 if rounded else 12
    photo_bytes = get_employee_photo_bytes(employee)
    if photo_bytes:
        try:
            with Image.open(BytesIO(photo_bytes)) as opened_image:
                normalized = ImageOps.exif_transpose(opened_image).convert('RGB')
                target_size = (max(1, int(width * scale)), max(1, int(height * scale)))
                contained = ImageOps.contain(normalized, target_size, method=Image.Resampling.LANCZOS)
                draw_width = contained.width / scale
                draw_height = contained.height / scale
                draw_x = x + ((width - draw_width) / 2)
                draw_y = y + ((height - draw_height) / 2)
                image_buffer = BytesIO()
                contained.save(image_buffer, format='PNG')
            image_buffer.seek(0)
            if rounded:
                pdf.saveState()
                path = pdf.beginPath()
                path.roundRect(x, y, width, height, radius)
                pdf.clipPath(path, stroke=0, fill=0)
            pdf.drawImage(ImageReader(image_buffer), draw_x, draw_y, width=draw_width, height=draw_height)
            if rounded:
                pdf.restoreState()
        except OSError:
            pass
    else:
        pdf.setFillColor(colors.HexColor('#f5f7fa'))
        pdf.roundRect(x, y, width, height, radius, stroke=0, fill=1)
        if config['key'] != 'msa':
            _draw_centered(pdf, 'No Photo', x + width / 2, y + height / 2, 11, 'Helvetica-Bold', config['primary'] if config['key'] != 'a9' else config['accent'])
    if stroke and not photo_bytes:
        pdf.setStrokeColor(config['accent'])
        pdf.setLineWidth(2)
        pdf.roundRect(x, y, width, height, radius, stroke=1, fill=0)


def _draw_signature(pdf, x, y, config):
    asset = _signature_path(config['key'])
    if asset and asset.exists():
        pdf.drawImage(str(asset), x - 16, y + 4, width=118, height=44, mask='auto', preserveAspectRatio=True)
        return
    pdf.setFillColor(colors.HexColor('#075da8'))
    pdf.setFont('Helvetica-Oblique', 20)
    pdf.drawString(x, y + 20, 'Authorised')
    pdf.setFillColor(config['accent'])
    pdf.setFont('Helvetica-BoldOblique', 10)
    pdf.drawString(x - 10, y, 'Authorised Signatory')


def _signature_path(template_key):
    filenames = {
        'a9': 'a9-authorised-signatory.png',
        'tss': 'tss-authorised-signatory.png',
        'msa': 'msa-sign.jpg',
    }
    filename = filenames.get(template_key)
    return _asset_path(filename) if filename else None


def _asset_path(filename):
    return Path(settings.BASE_DIR) / 'static' / 'reports' / 'id_cards' / 'assets' / filename


def _draw_text(pdf, text, x, y, size, font='Helvetica', color=colors.black):
    font = _safe_font(font)
    pdf.setFont(font, size)
    pdf.setFillColor(color)
    pdf.drawString(x, y, str(text or ''))


def _draw_centered(pdf, text, x, y, size, font='Helvetica', color=colors.black, max_width=None):
    font = _safe_font(font)
    text = str(text or '')
    if max_width and pdf.stringWidth(text, font, size) > max_width:
        lines = _wrap_text(pdf, text, font, size, max_width)
        current_y = y
        for line in lines[:2]:
            _draw_centered(pdf, line, x, current_y, size, font, color)
            current_y -= size + 3
        return
    pdf.setFont(font, size)
    pdf.setFillColor(color)
    pdf.drawCentredString(x, y, text)


def _draw_multiline(pdf, text, x, y, size, font='Helvetica', line_height=14, max_width=None, max_lines=4):
    font = _safe_font(font)
    lines = str(text or '').splitlines()
    if max_width:
        wrapped = []
        for line in lines or ['']:
            wrapped.extend(_wrap_text(pdf, line, font, size, max_width))
        lines = wrapped
    pdf.setFont(font, size)
    pdf.setFillColor(colors.HexColor('#20272d'))
    for line in lines[:max_lines]:
        pdf.drawString(x, y, line)
        y -= line_height


def _draw_wrapped_text_in_area(pdf, text, x, top_y, max_width, bottom_y, size, font='Helvetica', color=colors.black, line_height=None, min_size=8):
    font = _safe_font(font)
    line_height = line_height or size + 3
    current_size = size
    current_line_height = line_height
    lines = _wrap_text(pdf, text, font, current_size, max_width)
    while current_size > min_size and top_y - ((len(lines) - 1) * current_line_height) < bottom_y:
        current_size -= 1
        current_line_height = max(current_size + 3, line_height - (size - current_size))
        lines = _wrap_text(pdf, text, font, current_size, max_width)

    available_lines = max(1, int((top_y - bottom_y) // current_line_height) + 1)
    visible_lines = lines[:available_lines]
    if len(lines) > available_lines:
        visible_lines[-1] = _ellipsize_text(pdf, visible_lines[-1], font, current_size, max_width)

    pdf.setFont(font, current_size)
    pdf.setFillColor(color)
    for index, line in enumerate(visible_lines):
        pdf.drawString(x, top_y - (index * current_line_height), line)


def _ellipsize_text(pdf, text, font, size, max_width):
    ellipsis = '...'
    value = str(text or '')
    while value and pdf.stringWidth(f'{value}{ellipsis}', font, size) > max_width:
        value = value[:-1].rstrip()
    return f'{value}{ellipsis}' if value else ellipsis


def _wrap_text(pdf, text, font, size, max_width):
    font = _safe_font(font)
    words = str(text or '').replace('\r', ' ').split()
    if not words:
        return ['']
    lines = []
    current = ''
    for word in words:
        candidate = f'{current} {word}'.strip()
        if current and pdf.stringWidth(candidate, font, size) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _active_site_name(employee):
    assignments = employee.active_site_assignments()
    if assignments:
        return ', '.join(assignment.site.name for assignment in assignments if assignment.site)
    return employee.site.name if employee.site else ''


def _active_designation(employee):
    assignments = employee.active_site_assignments()
    if assignments:
        return assignments[0].designation or employee.designation
    return employee.designation


def _default_validity(employee):
    start = employee.date_of_joining
    if not start:
        return None
    return start.replace(year=start.year + 1) if start.month != 2 or start.day != 29 else start + timedelta(days=365)


def _authorised_name(template_key):
    if template_key == 'a9':
        return 'J. R. Babu'
    return 'Authorised Signatory'


def _display_date(value):
    parts = str(value or '').split('-')
    if len(parts) == 3 and len(parts[0]) == 4:
        return '-'.join([parts[2], parts[1], parts[0]])
    return value
