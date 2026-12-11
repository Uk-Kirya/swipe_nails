from smtplib import SMTPRecipientsRefused

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.mail import EmailMultiAlternatives, send_mail
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render, redirect
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.views import View

from catalog.models import Category, Product
from django.conf import settings

from shop.models import Order, OrderItem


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
        }

        return render(request, 'cart/make-order.html', context=context)


class OrderView(View):
    def post(self, request: HttpRequest) -> HttpResponse:
        cart = request.session.get('cart', {})
        cart = {int(product_id): quantity for product_id, quantity in cart.items()}

        products = Product.objects.filter(id__in=cart)

        for product in products:
            product.quantity = cart.get(product.id, 0)

        total_price = sum(product.price * product.quantity for product in products)

        if not cart:
            return redirect('shop:cart')

        order = Order.objects.create(
            name=request.POST.get('name'),
            phone=request.POST.get('phone'),
            email=request.POST.get('email'),
            delivery=request.POST.get('delivery'),
            address=request.POST.get('address'),
            payment=request.POST.get('payment'),
            total_sum=total_price,
            status='in_process',
            user=request.user.profile,
        )

        for product_id, quantity in cart.items():
            product = Product.objects.get(id=product_id)
            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price=product.price,
            )

        request.session['cart'] = {}

        order_data = {
            'order_id': order.id,
            'name': order.name,
            'phone': order.phone,
            'email': order.email,
            'delivery': order.delivery,
            'address': order.address,
            'payment': order.payment,
            'total_price': str(total_price),
        }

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


class DeleteAllCart(View):
    def get(self, request: HttpRequest) -> HttpResponse:
        cart = request.session.pop('cart', {})
        return render(request, 'cart/cart.html')
