from django.urls import path

from .views import ClientCreateView, ClientDeleteView, ClientListView, ClientUpdateView, SiteHubView

urlpatterns = [
    path('clients/', ClientListView.as_view(), name='client-list'),
    path('clients/new/', ClientCreateView.as_view(), name='client-create'),
    path('clients/<int:pk>/edit/', ClientUpdateView.as_view(), name='client-edit'),
    path('clients/<int:pk>/delete/', ClientDeleteView.as_view(), name='client-delete'),
    path('sites/', SiteHubView.as_view(), name='site-list'),
]
