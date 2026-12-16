import hashlib
import hmac
from uuid import UUID

import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.http import HttpResponse
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from shop.models import Order


CARD_PAYMENT = 'Оплата картой'
CURRENCY = 'KZT'
API_URL = 'https://api-gateway.smartcore.pro'


class SmartCoreError(Exception):
    pass


def configured():
    return all((settings.SMARTCORE_MERCHANT_KEY, settings.SMARTCORE_SECRET, settings.SMARTCORE_ACCOUNT))


def amount_in_minor_units(order):
    return int(order.total_sum * 100)


def request_api(path, payload, timeout):
    try:
        response = requests.post(
            API_URL + path,
            json=payload,
            auth=(settings.SMARTCORE_MERCHANT_KEY, settings.SMARTCORE_SECRET),
            timeout=timeout,
            allow_redirects=False,
        )
        response.raise_for_status()
        result = response.json()
    except requests.HTTPError as error:
        raise SmartCoreError(f'HTTP {error.response.status_code}') from error
    except (requests.RequestException, ValueError) as error:
        raise SmartCoreError(type(error).__name__) from error

    if not isinstance(result, dict):
        raise SmartCoreError('API returned an invalid response')
    return result


def create_payment(order):
    origin = f'https://{settings.DOMAIN}'
    return_url = origin + reverse('shop:online_order_success', args=[order.pk])
    payload = {
        'account': settings.SMARTCORE_ACCOUNT,
        'amount': amount_in_minor_units(order),
        'currency': CURRENCY,
        'order_id': str(order.smartcore_order_id),
        'purpose': f'Swipe Nails #{order.pk}',
        'success_url': return_url,
        'fail_url': return_url,
        'callback_url': origin + reverse('shop:smartcore_callback'),
    }
    result = request_api('/initPayment', payload, timeout=(3, 10))
    if result.get('status') not in (0, 1):
        raise SmartCoreError('API did not create a payment form')

    form_url = result.get('form_url')
    try:
        URLValidator(schemes=['https'])(form_url)
    except ValidationError as error:
        raise SmartCoreError('API returned an invalid payment form URL') from error
    return form_url


def apply_payment_status(order, status):
    orders = Order.objects.filter(pk=order.pk, total_sum=order.total_sum)
    if status == 2:
        orders.exclude(payment_status=Order.PaymentStatus.PAID).update(payment_status=Order.PaymentStatus.PAID)
    elif status == -1:
        orders.filter(payment_status=Order.PaymentStatus.PENDING).update(payment_status=Order.PaymentStatus.FAILED)


def check_payment_status(order):
    if not (settings.SMARTCORE_MERCHANT_KEY and settings.SMARTCORE_SECRET):
        raise SmartCoreError('API credentials are unavailable')

    order_id = str(order.smartcore_order_id)
    result = request_api('/check', {'order_id': order_id}, timeout=(3, 5))
    status = result.get('status')
    if (
        result.get('err')
        or result.get('order_id') != order_id
        or result.get('type') not in (None, 'Payment')
        or result.get('currency') not in (None, CURRENCY)
        or type(status) is not int
        or status not in (-1, 0, 1, 2)
    ):
        raise SmartCoreError('API returned an invalid payment status')

    if status in (-1, 2):
        amount = result.get('amount')
        if type(amount) is not int or amount != amount_in_minor_units(order):
            raise SmartCoreError('API returned a mismatched payment amount')
        apply_payment_status(order, status)
    return status


@csrf_exempt
@require_POST
def callback(request):
    if not settings.SMARTCORE_SECRET:
        return HttpResponse(status=503)
    if request.content_type != 'application/x-www-form-urlencoded':
        return HttpResponse(status=415)
    if any(len(values) != 1 for _, values in request.POST.lists()):
        return HttpResponse(status=400)

    params = request.POST.dict()
    signature = params.pop('sign', '')
    values = '|'.join(params[key] for key in sorted(params))
    expected = hmac.new(settings.SMARTCORE_SECRET.encode(), values.encode(), hashlib.sha256).hexdigest()
    if not constant_time_compare(signature, expected):
        return HttpResponse(status=403)

    if params.get('type', 'Payment') != 'Payment':
        return HttpResponse()

    status = params.get('status')
    try:
        order_id = UUID(params.get('orderId', ''))
    except ValueError:
        return HttpResponse(status=400)

    if status not in ('-1', '0', '1', '2') or params.get('currency', CURRENCY) != CURRENCY:
        return HttpResponse(status=400)

    order = Order.objects.filter(smartcore_order_id=order_id).first()
    if order is None:
        return HttpResponse(status=404)
    if params.get('amount') != str(amount_in_minor_units(order)):
        return HttpResponse(status=400)

    apply_payment_status(order, int(status))
    return HttpResponse()
