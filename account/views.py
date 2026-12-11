from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.contrib.auth.views import PasswordResetView, PasswordResetConfirmView
from django.core.mail import send_mail
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.views import View

from account.models import Profile
from shop.models import Order


class AccountView(LoginRequiredMixin, View):
    def get(self, request):
        return render(request, 'account/index.html')

    def post(self, request):
        photo = request.FILES.get('photo')
        name = request.POST.get('name')
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        location = request.POST.get('location')
        password = request.POST.get('password')

        if not email:
            messages.error(request, 'E-mail не может быть пустым!')
            return redirect('account:account')

        if '@' not in email or email.split('@')[0] == 'admin':
            messages.error(request, 'E-mail некорректный!')
            return redirect('account:account')

        exists = User.objects.filter(email=email).exclude(id=request.user.id).exists()
        if exists:
            messages.error(request, 'Пользователь с таким E-mail уже существует!')
            return redirect('account:account')

        if password:
            request.user.set_password(password)

        if photo:
            request.user.profile.photo = photo

        request.user.profile.name = name
        request.user.profile.phone = phone
        request.user.profile.email = email
        request.user.profile.location = location

        request.user.save()
        request.user.profile.save()

        update_session_auth_hash(request, request.user)

        messages.success(request, 'Данные успешно обновлены!')
        return redirect('account:account')


class LoginView(View):
    def get(self, request):
        return render(request, 'account/login.html')

    def post(self, request, *args, **kwargs):
        email = request.POST['email']
        password = request.POST['password']
        next_url = request.POST.get('next_url', 'account:account')

        try:
            user = User.objects.get(email=email)
        except:
            messages.error(request, 'Введенный логин не найден')
            return redirect(next_url)

        if not user.profile.is_active:
            messages.error(request, 'Пользователь недоступен!')
            return redirect(next_url)

        user = authenticate(request, username=user.username, password=password)

        if user is not None:
            login(request, user)
            next_url_2 = request.GET.get('next', next_url)
            return redirect(next_url_2)

        messages.error(request, 'Введенный пароль неверный')
        return redirect(next_url)


class RegisterView(View):
    def get(self, request):
        return render(request, 'account/register.html')

    def post(self, request):
        email = request.POST.get('email')
        password = request.POST.get('password')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'Пользователь с таким E-mail уже существует!')
            return redirect('account:register')

        if '@' not in email:
            messages.error(request, 'Введенный E-mail неверного формата!')
            return redirect('account:register')

        if email.split('@')[0] == 'admin':
            messages.error(request, 'Недопустимый E-mail для регистрации!')
            return redirect('account:register')

        try:
            username = email.split('@')[0]
            user = User.objects.create_user(username=username, email=email, password=password)
            Profile.objects.create(user=user)
        except:
            messages.error(request, 'Возникла ошибка при регистрации!')
            return redirect('account:register')

        context = {
            'email': email,
            'link': settings.CSRF_TRUSTED_ORIGINS[1],
        }
        html_message = render_to_string('emails/registration_success_email.html', context)
        plain_message = strip_tags(html_message)
        try:
            send_mail(
                'Успешная регистрация',
                plain_message,
                settings.EMAIL_HOST_USER,
                [email],
                html_message=html_message,
            )
        except:
            pass

        user = authenticate(
            username=username,
            password=password
        )

        if user is not None:
            login(request, user)
            return redirect('/account/')

        messages.error(request, 'Ошибка аутентификации')
        return redirect('account:register')


class ResetPass(PasswordResetView):
    template_name = 'account/reset.html'
    email_template_name = 'emails/password_reset_email.html'
    html_email_template_name = 'emails/password_reset_email.html'
    success_url = '/account/auth/password_reset/done/'

    def form_valid(self, form):
        email = form.cleaned_data['email']
        if not User.objects.filter(email=email).exists():
            messages.error(self.request, 'Пользователь с таким E-mail не существует!')
            return redirect('account:password_reset')
        return super().form_valid(form)


class ConfirmPass(PasswordResetConfirmView):
    template_name = 'account/password-confirm.html'
    success_url = '/account/'

    def form_valid(self, form):
        response = super().form_valid(form)

        if self.user:
            login(self.request, self.user)
            messages.success(self.request, "Пароль успешно изменён")

        return response

    def form_invalid(self, form):
        messages.error(self.request, "Пароли не совпадают!")
        return super().form_invalid(form)


class LogoutView(View):
    def get(self, request):
        cart = request.session.get('cart')

        logout(request)

        if cart:
            request.session['cart'] = cart

        return redirect('account:login')


class OrdersView(View):
    def get(self, request):
        context = {
            "orders": Order.objects.filter(user=request.user.profile)
        }
        return render(request, 'account/orders.html', context=context)


class DocumentsView(View):
    def get(self, request):
        context = {
            "documents": []
        }
        return render(request, 'account/documents.html', context=context)
