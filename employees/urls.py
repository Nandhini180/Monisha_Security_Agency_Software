from django.urls import path

from .views import (
    EmployeeAadhaarDocumentView,
    EmployeeCreateView,
    EmployeeDeleteView,
    EmployeeDetailView,
    EmployeeImportView,
    EmployeeListView,
    EmployeePhotoView,
    EmployeeUpdateView,
)

urlpatterns = [
    path('', EmployeeListView.as_view(), name='employee-list'),
    path('import/', EmployeeImportView.as_view(), name='employee-import'),
    path('new/', EmployeeCreateView.as_view(), name='employee-create'),
    path('<int:pk>/', EmployeeDetailView.as_view(), name='employee-detail'),
    path('<int:pk>/photo/', EmployeePhotoView.as_view(), name='employee-photo'),
    path('<int:pk>/aadhaar-document/', EmployeeAadhaarDocumentView.as_view(), name='employee-aadhaar-document'),
    path('<int:pk>/edit/', EmployeeUpdateView.as_view(), name='employee-update'),
    path('<int:pk>/delete/', EmployeeDeleteView.as_view(), name='employee-delete'),
]
