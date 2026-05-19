from django.urls import path

from .views import BankTransferExportView, PayrollCycleDetailView, PayrollSheetView, SalarySheetExportView

urlpatterns = [
    path('', PayrollSheetView.as_view(), name='payroll-list'),
    path('<int:pk>/', PayrollCycleDetailView.as_view(), name='payroll-detail'),
    path('<int:pk>/bank-transfer/', BankTransferExportView.as_view(), name='bank-transfer-export'),
    path('<int:pk>/salary-sheet/', SalarySheetExportView.as_view(), name='salary-sheet-export'),
]
