from django.urls import path

from .views import (
    AdvanceCreateView,
    AdvanceDeleteView,
    AdvanceListView,
    AdvanceUpdateView,
    ExpenseCreateView,
    ExpenseDeleteView,
    ExpenseListView,
    UniformIssueDeleteView,
    UniformIssueListView,
    UniformLedgerSaveView,
)

urlpatterns = [
    path('advances/', AdvanceListView.as_view(), name='advance-list'),
    path('advances/new/', AdvanceCreateView.as_view(), name='advance-create'),
    path('advances/<int:pk>/edit/', AdvanceUpdateView.as_view(), name='advance-edit'),
    path('advances/<int:pk>/delete/', AdvanceDeleteView.as_view(), name='advance-delete'),
    path('expenses/', ExpenseListView.as_view(), name='expense-list'),
    path('expenses/new/', ExpenseCreateView.as_view(), name='expense-create'),
    path('expenses/<int:pk>/delete/', ExpenseDeleteView.as_view(), name='expense-delete'),
    path('uniforms/', UniformIssueListView.as_view(), name='uniform-list'),
    path('uniforms/<int:pk>/delete/', UniformIssueDeleteView.as_view(), name='uniform-delete'),
    path('uniforms/save-ledger/', UniformLedgerSaveView.as_view(), name='uniform-ledger-save'),
]
