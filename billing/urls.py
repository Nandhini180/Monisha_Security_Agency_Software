from django.urls import path

from .views import (
    InvoiceCreateView,
    InvoiceDeleteView,
    InvoiceDetailView,
    InvoiceListView,
    InvoicePrintView,
    InvoiceReceiptUpdateView,
    InvoiceUpdateView,
    OutstandingListView,
)

urlpatterns = [
    path('', InvoiceListView.as_view(), name='invoice-list'),
    path('outstanding/', OutstandingListView.as_view(), name='outstanding-list'),
    path('new/', InvoiceCreateView.as_view(), name='invoice-create'),
    path('<int:pk>/', InvoiceDetailView.as_view(), name='invoice-detail'),
    path('<int:pk>/edit/', InvoiceUpdateView.as_view(), name='invoice-edit'),
    path('<int:pk>/delete/', InvoiceDeleteView.as_view(), name='invoice-delete'),
    path('<int:pk>/receipt/', InvoiceReceiptUpdateView.as_view(), name='invoice-receipt-update'),
    path('<int:pk>/print/', InvoicePrintView.as_view(), name='invoice-print'),
]
