from django.urls import path

from .views import (
    HomePage,
    PageView,
    ApplicationView,
    ArticlePage,
    check_server_ip,
    SearchView,
    agreed_to_policy
)

app_name = 'content'

urlpatterns = [
    path('', HomePage.as_view(), name='home'),
    path('get-ip/', check_server_ip, name='get_ip'),
    path('agreed-to-policy', agreed_to_policy, name='agreed_to_policy'),
    path('search/', SearchView.as_view(), name='search'),
    path('send-email/', ApplicationView.as_view(), name='application'),
    path('<slug:slug>/', PageView.as_view(), name='page'),
    path('issledovaniya/<slug:slug>/', ArticlePage.as_view(), name='article_detail'),
]
