from django.db import models


class LeaveType(models.Model):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    yearly_limit = models.PositiveIntegerField(default=0)
    is_paid = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class AttendanceMonth(models.Model):
    site = models.ForeignKey('organization.Site', on_delete=models.CASCADE, related_name='attendance_months')
    month = models.DateField(help_text='Use the first day of the month.')
    prepared_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True)
    is_locked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('site', 'month')
        ordering = ['-month', 'site__name']

    def __str__(self):
        return f'{self.site.name} - {self.month:%b %Y}'


class AttendanceRecord(models.Model):
    attendance_month = models.ForeignKey(AttendanceMonth, on_delete=models.CASCADE, related_name='records')
    employee = models.ForeignKey('employees.Employee', on_delete=models.CASCADE, related_name='attendance_records')
    days_present = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    weekly_off_days = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    overtime_hours = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    late_count = models.PositiveIntegerField(default=0)
    leave_type = models.ForeignKey(LeaveType, on_delete=models.SET_NULL, null=True, blank=True)
    leave_days = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    remarks = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ('attendance_month', 'employee')
        ordering = ['employee__first_name']

    def __str__(self):
        return f'{self.employee.full_name} - {self.attendance_month}'


class LeaveBalance(models.Model):
    employee = models.ForeignKey('employees.Employee', on_delete=models.CASCADE, related_name='leave_balances')
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE, related_name='balances')
    year = models.PositiveIntegerField()
    allotted = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    availed = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    class Meta:
        unique_together = ('employee', 'leave_type', 'year')

    @property
    def pending(self):
        return self.allotted - self.availed
