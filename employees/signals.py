from django.db.models.signals import post_save
from django.dispatch import receiver

from reports.application_forms import generate_employee_application_form

from .models import Employee


@receiver(post_save, sender=Employee)
def sync_application_form(sender, instance, **kwargs):
    if getattr(instance, '_skip_application_form_sync', False):
        return
    generate_employee_application_form(instance, save=True)
