from django.urls import path

from .views import (
    EmployeeApplicationFormView,
    EmployeeIdCardView,
    EsiExportView,
    PayrollLinePayslipView,
    PayrollStatementExportView,
    PfExportView,
)

urlpatterns = [
    path('employees/<int:pk>/application-form/', EmployeeApplicationFormView.as_view(), name='employee-application-form'),
    path('employees/<int:pk>/id-card/', EmployeeIdCardView.as_view(), name='employee-id-card'),
    path('payroll-lines/<int:pk>/payslip/', PayrollLinePayslipView.as_view(), name='payslip'),
    path('payroll/<int:pk>/statement/', PayrollStatementExportView.as_view(), name='payroll-statement-export'),
    path('payroll/<int:pk>/pf/', PfExportView.as_view(), name='pf-export'),
    path('payroll/<int:pk>/esi/', EsiExportView.as_view(), name='esi-export'),
]
