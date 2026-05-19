from django.db import models


class Advance(models.Model):
    class Mode(models.TextChoices):
        ONLINE = 'online', 'Online'
        CASH_OFFICE = 'cash_office', 'Cash from Office'
        CASH_FIELD_OFFICER = 'cash_field_officer', 'Cash from Field Officer'

    employee = models.ForeignKey('employees.Employee', on_delete=models.CASCADE, related_name='advances')
    site = models.ForeignKey('organization.Site', on_delete=models.SET_NULL, related_name='advances', null=True, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_on = models.DateField()
    mode = models.CharField(max_length=30, choices=Mode.choices)
    remarks = models.CharField(max_length=255, blank=True)
    recovery_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ['-paid_on']

    @property
    def balance(self):
        return self.amount - self.recovery_amount

    def __str__(self):
        return f'{self.employee.full_name} - {self.amount}'


class Expense(models.Model):
    class Type(models.TextChoices):
        PETTY_CASH = 'petty_cash', 'Petty Cash'
        FIELD_OFFICER = 'field_officer', 'Field Officer Expense'

    class PettyCashType(models.TextChoices):
        RELIEVER_SALARY = 'reliever_salary', 'Reliever Salary'
        SALARY_ADVANCE = 'salary_advance', 'Salary Advance'
        PETROL = 'petrol', 'Petrol'
        POSTAGE_COURIER = 'postage_courier', 'Postage (Courier)'
        TRAVELLING = 'travelling', 'Travelling'
        STATIONERY = 'stationery', 'Stationery'
        OTHERS = 'others', 'Others'

    company = models.ForeignKey('organization.Company', on_delete=models.CASCADE, related_name='expenses')
    branch = models.ForeignKey('organization.Branch', on_delete=models.SET_NULL, related_name='expenses', null=True, blank=True)
    field_officer = models.ForeignKey(
        'organization.FieldOfficer',
        on_delete=models.SET_NULL,
        related_name='expenses',
        null=True,
        blank=True,
    )
    expense_type = models.CharField(max_length=30, choices=Type.choices)
    petty_cash_type = models.CharField(max_length=30, choices=PettyCashType.choices, blank=True)
    expense_date = models.DateField()
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=255)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-expense_date']

    def __str__(self):
        return f'{self.get_expense_type_display()} - {self.amount}'


class UniformPurchase(models.Model):
    site = models.ForeignKey('organization.Site', on_delete=models.CASCADE, related_name='uniform_purchases')
    purchase_date = models.DateField()
    item_name = models.CharField(max_length=255)
    size = models.CharField(max_length=20, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ['-purchase_date']

    def __str__(self):
        return f'{self.item_name} - {self.site.name}'


class UniformIssue(models.Model):
    employee = models.ForeignKey('employees.Employee', on_delete=models.CASCADE, related_name='uniform_issues')
    site = models.ForeignKey('organization.Site', on_delete=models.CASCADE, related_name='uniform_issues')
    purchase = models.ForeignKey(UniformPurchase, on_delete=models.SET_NULL, related_name='issues', null=True, blank=True)
    issue_date = models.DateField()
    item_name = models.CharField(max_length=255)
    size = models.CharField(max_length=20, blank=True)
    issue_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    recovered_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        ordering = ['-issue_date']

    @property
    def balance(self):
        return self.issue_amount - self.recovered_amount

    def __str__(self):
        return f'{self.employee.full_name} - {self.item_name}'
