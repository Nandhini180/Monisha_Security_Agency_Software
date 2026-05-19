from django.urls import path

from .views import AttendanceSheetView

urlpatterns = [
    path('', AttendanceSheetView.as_view(), name='attendance-list'),
]
