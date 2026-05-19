from django.contrib import admin

from .models import AttendanceMonth, AttendanceRecord, LeaveBalance, LeaveType


class AttendanceRecordInline(admin.TabularInline):
    model = AttendanceRecord
    extra = 0


@admin.register(LeaveType)
class LeaveTypeAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'yearly_limit', 'is_paid')


@admin.register(AttendanceMonth)
class AttendanceMonthAdmin(admin.ModelAdmin):
    list_display = ('site', 'month', 'prepared_by', 'is_locked', 'created_at')
    list_filter = ('site', 'is_locked')
    inlines = [AttendanceRecordInline]


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ('employee', 'attendance_month', 'days_present', 'late_count', 'leave_days')
    list_filter = ('attendance_month__site', 'leave_type')


@admin.register(LeaveBalance)
class LeaveBalanceAdmin(admin.ModelAdmin):
    list_display = ('employee', 'leave_type', 'year', 'allotted', 'availed', 'pending')
