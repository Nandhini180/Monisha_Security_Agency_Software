from decimal import Decimal

from django import template

register = template.Library()


@register.filter
def input_number(value):
    decimal_value = Decimal(value or 0)
    if decimal_value == 0:
        return ''
    formatted = format(decimal_value, 'f').rstrip('0').rstrip('.')
    return formatted or ''
