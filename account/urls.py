from django.contrib.auth.views import PasswordResetDoneView
from django.urls import path

from .views import (
    AccountView,
    LoginView,
    RegisterView,
    ResetPass,
    LogoutView,
    ConfirmPass,
    OrdersView
)

app_name = 'account'

urlpatterns = [
    path('', AccountView.as_view(), name='account'),
    path('login/', LoginView.as_view(), name='login'),
    path('register/', RegisterView.as_view(), name='register'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('orders/', OrdersView.as_view(), name='orders'),
    path('auth/password_reset/', ResetPass.as_view(), name='password_reset'),
    path('auth/password_reset/done/', PasswordResetDoneView.as_view(template_name='account/password-reset-done.html'), name='password_reset_done'),
    path('auth/reset/<uidb64>/<token>/', ConfirmPass.as_view(), name='password_reset_confirm')
]
