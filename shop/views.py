import logging
from uuid import UUID, uuid4

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import signing
from django.core.mail import EmailMultiAlternatives, send_mail
from django.db import IntegrityError, transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.utils.html import strip_tags
from django.views import View
from django.views.decorators.cache import never_cache

from catalog.models import Product
from shop import smartcore
from shop.models import Order, OrderItem


logger = logging.getLogger(__name__)


def order_details(order):
    return {
        'order_id': order.pk,
        'name': order.name,
        'phone': order.phone,
        'email': order.email,
        'delivery': order.delivery,
        'address': order.address,
        'payment': order.payment,
        'total_price': str(order.total_sum),
    }


def redirect_to_payment(order):
    if order.payment_status == Order.PaymentStatus.PENDING and order.smartcore_form_url:
        return redirect(order.smartcore_form_url)
    return redirect('shop:online_order_success', order_id=order.pk)


class CartView(View):
    def get(self, request: HttpRequest) -> HttpResponse:
        cart = request.session.get('cart', {})
        cart = {int(product_id): quantity for product_id, quantity in cart.items()}

        product_ids = cart.keys()

        products = Product.objects.filter(id__in=product_ids)

        for product in products:
            product.quantity = cart.get(product.id, 0)

        total_price = sum(product.price * product.quantity for product in products)

        context = {
            'products': products,
            'total_price': total_price,
        }

        return render(request, 'cart/cart.html', context=context)


class AddCartView(View):
    def post(self, request: HttpRequest) -> HttpResponse:
        cart = request.session.get('cart', {})

        product_id = request.POST.get('product_id', '')
        next_url = request.POST.get('next_url', '/')

        product_id = int(product_id)

        cart = {int(key): value for key, value in cart.items()}

        if product_id in cart:
            cart[product_id] += 1
        else:
            cart[product_id] = 1

        request.session['cart'] = cart

        return redirect(next_url)


class RemoveCartView(View):
    def post(self, request: HttpRequest) -> HttpResponse:
        cart = request.session.get('cart', {})

        product_id = request.POST.get('product_id', '')
        next_url = request.POST.get('next_url', '/')

        product_id = int(product_id)

        cart = {int(key): value for key, value in cart.items()}

        if product_id in cart:
            del cart[product_id]

        request.session['cart'] = cart

        return redirect(next_url)


class DecreaseCartView(View):
    def post(self, request: HttpRequest) -> HttpResponse:
        cart = request.session.get('cart', {})

        product_id = request.POST.get('product_id', '')
        next_url = request.POST.get('next_url', '/')

        product_id = int(product_id)

        cart = {int(key): value for key, value in cart.items()}

        if product_id in cart:
            if cart[product_id] > 1:
                cart[product_id] -= 1
            else:
                del cart[product_id]

        request.session['cart'] = cart

        return redirect(next_url)


class MakeOrderView(LoginRequiredMixin, View):
    def get(self, request: HttpRequest) -> HttpResponse:
        cart = request.session.get('cart', {})
        cart = {int(product_id): quantity for product_id, quantity in cart.items()}

        products = Product.objects.filter(id__in=cart)

        for product in products:
            product.quantity = cart.get(product.id, 0)

        total_price = sum(product.price * product.quantity for product in products)

        context = {
            'products': products,
            'total_price': total_price,
            'smartcore_checkout': signing.dumps(uuid4().hex, salt=f'shop.checkout.{request.user.pk}'),
        }

        return render(request, 'cart/make-order.html', context=context)


class OrderView(LoginRequiredMixin, View):
    def post(self, request: HttpRequest) -> HttpResponse:
        payment = request.POST.get('payment')
        checkout_id = None
        if payment == smartcore.CARD_PAYMENT:
            token = request.POST.get('smartcore_checkout', '')
            try:
                checkout_id = UUID(signing.loads(token, salt=f'shop.checkout.{request.user.pk}'))
            except (signing.BadSignature, ValueError):
                messages.error(request, 'Обновите страницу оформления и повторите оплату.')
                return redirect('shop:make_order')

            existing = Order.objects.filter(smartcore_order_id=checkout_id, user__user=request.user).first()
            if existing:
                return redirect_to_payment(existing)
            if not smartcore.configured():
                messages.error(request, 'Оплата картой сейчас недоступна.')
                return redirect('shop:make_order')

        cart = request.session.get('cart', {})
        cart = {int(product_id): quantity for product_id, quantity in cart.items()}
        if not cart:
            return redirect('shop:cart')

        products = list(Product.objects.filter(id__in=cart))
        if len(products) != len(cart):
            return redirect('shop:cart')

        for product in products:
            product.quantity = cart[product.id]

        total_price = sum(product.price * product.quantity for product in products)
        if checkout_id and total_price <= 0:
            messages.error(request, 'Сумма заказа должна быть больше нуля для оплаты картой.')
            return redirect('shop:make_order')

        order = Order(
            name=request.POST.get('name'),
            phone=request.POST.get('phone'),
            email=request.POST.get('email'),
            delivery=request.POST.get('delivery'),
            address=request.POST.get('address'),
            payment=payment,
            total_sum=total_price,
            status='in_process',
            user=request.user.profile,
            smartcore_order_id=checkout_id,
            payment_status=Order.PaymentStatus.PENDING if checkout_id else '',
        )

        try:
            with transaction.atomic():
                order.save(force_insert=True)
                OrderItem.objects.bulk_create([
                    OrderItem(order=order, product=product, quantity=product.quantity, price=product.price)
                    for product in products
                ])
        except IntegrityError:
            if checkout_id:
                existing = Order.objects.filter(smartcore_order_id=checkout_id, user__user=request.user).first()
                if existing:
                    return redirect_to_payment(existing)
            raise

        if checkout_id:
            try:
                form_url = smartcore.create_payment(order)
            except smartcore.SmartCoreError as error:
                logger.warning('SmartCore payment form for order %s: %s', order.pk, error)
            else:
                order.smartcore_form_url = form_url
                order.save(update_fields=['smartcore_form_url'])
                order.refresh_from_db(fields=['payment_status'])

        if not checkout_id or order.smartcore_form_url:
            request.session['cart'] = {}

        order_data = order_details(order)
        request.session['order_data'] = order_data

        subject = 'Ваш заказ оформлен'
        from_email = settings.EMAIL_HOST_USER
        to_email = order.email

        html_content = render_to_string('emails/order_email.html', {
            'order_data': order_data,
            'products': products,
        })

        text_content = strip_tags(html_content)

        msg = EmailMultiAlternatives(subject, text_content, from_email, [to_email])
        msg.attach_alternative(html_content, "text/html")

        try:
            msg.send()
        except:
            pass

        context = {
            **order_data,
            'products': products,
        }

        html_message = render_to_string('emails/new_order_to_admin.html', context=context)
        plain_message = strip_tags(html_message)
        try:
            send_mail(
                'Новый заказ с сайта',
                plain_message,
                settings.EMAIL_HOST_USER,
                [settings.ADMIN_EMAIL],
                html_message=html_message,
            )
        except:
            pass

        if checkout_id:
            return redirect_to_payment(order)
        return redirect('shop:order_success')


class OrderSuccessView(View):
    def get(self, request: HttpRequest) -> HttpResponse:
        order_data = request.session.get('order_data', {})

        if order_data is None:
            return redirect('catalog:home')

        context = {
            'order_data': order_data,
        }

        return render(request, 'cart/order-success.html', context=context)


@method_decorator(never_cache, name='dispatch')
class OnlineOrderSuccessView(LoginRequiredMixin, View):
    def get_order(self, request: HttpRequest, order_id: int) -> Order:
        return get_object_or_404(
            Order, pk=order_id, user__user=request.user, smartcore_order_id__isnull=False,
        )

    def get(self, request: HttpRequest, order_id: int) -> HttpResponse:
        order = self.get_order(request, order_id)
        return render(request, 'cart/order-success.html', {
            'order_data': order_details(order),
            'online_order': order,
        })

    def post(self, request: HttpRequest, order_id: int) -> HttpResponse:
        order = self.get_order(request, order_id)
        if order.payment_status == Order.PaymentStatus.PENDING:
            try:
                status = smartcore.check_payment_status(order)
            except smartcore.SmartCoreError as error:
                logger.warning('SmartCore payment status for order %s: %s', order.pk, error)
                messages.error(request, 'Не удалось проверить статус. Попробуйте ещё раз.', extra_tags='payment-check')
            else:
                if status in (0, 1):
                    messages.info(request, 'Статус проверен. Оплата пока не подтверждена.', extra_tags='payment-check')
        return redirect(reverse('shop:online_order_success', args=[order.pk]) + '#payment-status')


class DeleteAllCart(View):
    def get(self, request: HttpRequest) -> HttpResponse:
        cart = request.session.pop('cart', {})
        return render(request, 'cart/cart.html')
