import hmac
import re
from decimal import Decimal
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

import requests
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from account.models import Profile
from catalog.models import Product
from shop.models import Order


MERCHANT_KEY = 'test-merchant'
MERCHANT_SECRET = 'test-secret'
ACCOUNT = 'test-account'
PAYMENT_URL = 'https://payment.smartcore.pro/test-form'
STORE_URL = 'https://swipe-nails.com'
ORDER_TOTAL_MINOR = 419800


@override_settings(
    SMARTCORE_MERCHANT_KEY=MERCHANT_KEY,
    SMARTCORE_SECRET=MERCHANT_SECRET,
    SMARTCORE_ACCOUNT=ACCOUNT,
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
)
class SmartCorePaymentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.buyer = User.objects.create_user(username='buyer', email='buyer@example.com')
        Profile.objects.create(user=cls.buyer, name='Покупатель')
        cls.product = Product.objects.create(
            title='Накладные ногти', cover_1='test.jpg', cover_2='test.jpg', price=2099,
        )

    def setUp(self):
        self.client.force_login(self.buyer)
        session = self.client.session
        session['cart'] = {str(self.product.pk): 2}
        session.save()
        self.gateway = self.enterContext(patch('shop.smartcore.requests.post'))
        self.gateway.return_value.json.return_value = {'status': 1, 'form_url': PAYMENT_URL}

    def checkout_details(self, method='Оплата картой'):
        response = self.client.get(reverse('shop:make_order'))
        self.assertEqual(response.status_code, 200)
        token = re.search(rb'name="smartcore_checkout"\s+value="([^"]+)"', response.content)
        self.assertIsNotNone(token)
        return {
            'name': 'Покупатель',
            'email': self.buyer.email,
            'phone': '+77012345678',
            'delivery': 'Доставка',
            'address': 'Алматы',
            'payment': method,
            'smartcore_checkout': token.group(1).decode(),
        }

    def start_online_payment(self):
        response = self.client.post(reverse('shop:order'), self.checkout_details())
        self.assertRedirects(response, PAYMENT_URL, fetch_redirect_response=False)
        return Order.objects.get()

    def send_callback(self, order, *, signature=None, **changes):
        fields = {
            'orderId': str(order.smartcore_order_id),
            'status': '2',
            'amount': str(ORDER_TOTAL_MINOR),
            'currency': 'KZT',
            'type': 'Payment',
            'message': 'Платёж + подтверждён',
            **changes,
        }
        message = '|'.join(fields[key] for key in sorted(fields))
        fields['sign'] = signature or hmac.new(
            MERCHANT_SECRET.encode(), message.encode(), 'sha256',
        ).hexdigest()
        return Client(enforce_csrf_checks=True).post(
            reverse('shop:smartcore_callback'),
            data=urlencode(fields),
            content_type='application/x-www-form-urlencoded',
        )

    def test_checkout_creates_one_payment_in_minor_units(self):
        details = self.checkout_details()
        response = self.client.post(reverse('shop:order'), details)
        self.assertRedirects(response, PAYMENT_URL, fetch_redirect_response=False)
        self.assertEqual(self.client.post(reverse('shop:order'), details).status_code, 302)

        order = Order.objects.get()
        self.assertEqual(order.payment_status, 'pending')
        self.assertEqual(order.smartcore_form_url, PAYMENT_URL)
        self.assertEqual(order.total_sum, Decimal('4198.00'))
        self.assertEqual(order.items.get().quantity, 2)
        self.gateway.assert_called_once()
        self.assertEqual(self.gateway.call_args.args[0], 'https://api-gateway.smartcore.pro/initPayment')
        self.assertEqual(self.gateway.call_args.kwargs['auth'], (MERCHANT_KEY, MERCHANT_SECRET))
        payload = self.gateway.call_args.kwargs['json']
        self.assertEqual(payload['account'], ACCOUNT)
        self.assertIs(type(payload['amount']), int)
        self.assertEqual(payload['amount'], ORDER_TOTAL_MINOR)
        self.assertEqual(payload['currency'], 'KZT')
        self.assertEqual(payload['order_id'], str(order.smartcore_order_id))
        self.assertEqual(payload['callback_url'], STORE_URL + reverse('shop:smartcore_callback'))
        self.assertTrue(payload['success_url'].startswith(STORE_URL + '/'))
        self.assertEqual(payload['success_url'], payload['fail_url'])

    def test_signed_webhook_is_required_and_must_match_the_amount(self):
        order = self.start_online_payment()
        for fields, expected in (
            ({'signature': '0' * 64}, 403),
            ({'amount': '1'}, 400),
            ({'currency': 'EUR'}, 400),
            ({'type': 'Refund'}, 200),
            ({'status': '1'}, 200),
        ):
            with self.subTest(fields=fields):
                self.assertEqual(self.send_callback(order, **fields).status_code, expected)
                order.refresh_from_db()
                self.assertEqual(order.payment_status, 'pending')

        self.assertEqual(self.send_callback(order).status_code, 200)
        self.assertEqual(self.send_callback(order).status_code, 200)
        self.assertEqual(self.send_callback(order, status='-1').status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'paid')
        self.assertEqual(order.status, 'in_process')

    def test_signed_failure_is_recorded_separately_from_fulfillment(self):
        order = self.start_online_payment()
        self.assertEqual(self.send_callback(order, status='-1').status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'failed')
        self.assertEqual(order.status, 'in_process')

    def test_buyer_return_checks_ownership_and_does_not_confirm_payment(self):
        order = self.start_online_payment()
        return_path = urlsplit(self.gateway.call_args.kwargs['json']['success_url']).path
        response = self.client.get(return_path)
        self.assertEqual(response.status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'pending')

        other = User.objects.create_user(username='other')
        Profile.objects.create(user=other)
        self.client.force_login(other)
        self.assertEqual(self.client.get(return_path).status_code, 404)

    def test_missing_merchant_configuration_preserves_the_cart(self):
        details = self.checkout_details()
        with override_settings(SMARTCORE_ACCOUNT=''):
            response = self.client.post(reverse('shop:order'), details, follow=True)
        self.assertContains(response, 'Оплата картой сейчас недоступна.')
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.client.session['cart'], {str(self.product.pk): 2})
        self.gateway.assert_not_called()

    def test_gateway_timeout_keeps_the_order_unpaid_and_preserves_the_cart(self):
        self.gateway.side_effect = requests.Timeout
        response = self.client.post(reverse('shop:order'), self.checkout_details())
        order = Order.objects.get()
        self.assertRedirects(response, reverse('shop:online_order_success', args=[order.pk]))
        self.assertEqual(order.payment_status, 'pending')
        self.assertEqual(order.smartcore_form_url, '')
        self.assertEqual(self.client.session['cart'], {str(self.product.pk): 2})

    def test_existing_offline_checkout_skips_gateway(self):
        details = self.checkout_details('Оплата наличными')
        with override_settings(SMARTCORE_ACCOUNT=''):
            response = self.client.post(reverse('shop:order'), details)
        self.assertRedirects(response, reverse('shop:order_success'))
        order = Order.objects.get()
        self.assertEqual(order.payment, 'Оплата наличными')
        self.assertEqual(order.status, 'in_process')
        self.assertIsNone(order.smartcore_order_id)
        self.gateway.assert_not_called()

    def test_refresh_confirms_payment_and_never_queries_it_again(self):
        order = self.start_online_payment()
        path = reverse('shop:online_order_success', args=[order.pk])
        self.gateway.reset_mock()

        pending_page = self.client.get(path)
        self.assertContains(pending_page, 'В процессе')
        self.assertContains(pending_page, 'Обновить статус платежа')
        self.assertContains(pending_page, f'<form method="post" action="{path}">')
        self.assertContains(pending_page, f'href="{PAYMENT_URL}">Перейти к оплате</a>')
        self.assertIn('no-store', pending_page.headers['Cache-Control'])
        self.gateway.assert_not_called()

        self.gateway.return_value.json.return_value = {
            'order_id': str(order.smartcore_order_id),
            'status': 2,
            'amount': ORDER_TOTAL_MINOR,
            'type': 'Payment',
            'currency': 'KZT',
        }
        response = self.client.post(path, follow=True)
        self.assertEqual(response.redirect_chain, [(path + '#payment-status', 302)])
        self.assertContains(response, 'Оплачен')
        self.assertNotContains(response, 'Обновить статус платежа')
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'paid')
        self.assertEqual(order.status, 'in_process')
        self.gateway.assert_called_once()
        self.assertEqual(self.gateway.call_args.args[0], 'https://api-gateway.smartcore.pro/check')
        self.assertEqual(self.gateway.call_args.kwargs['auth'], (MERCHANT_KEY, MERCHANT_SECRET))
        self.assertEqual(self.gateway.call_args.kwargs['json'], {'order_id': str(order.smartcore_order_id)})

        self.assertContains(self.client.get(path), 'Оплачен')
        self.assertEqual(self.client.post(path).headers['Location'], path + '#payment-status')
        self.gateway.assert_called_once()

    def test_refresh_keeps_pending_and_shows_a_transient_update(self):
        order = self.start_online_payment()
        path = reverse('shop:online_order_success', args=[order.pk])
        checked = 'Статус проверен. Оплата пока не подтверждена.'
        for status in (0, 1):
            with self.subTest(status=status):
                self.gateway.return_value.json.return_value = {
                    'order_id': str(order.smartcore_order_id),
                    'status': status,
                }
                response = self.client.post(path, follow=True)
                self.assertEqual(response.redirect_chain, [(path + '#payment-status', 302)])
                self.assertContains(response, checked)
                self.assertContains(response, 'В процессе')
                order.refresh_from_db()
                self.assertEqual(order.payment_status, 'pending')
                self.assertNotContains(self.client.get(path), checked)

    def test_refresh_rejects_mismatched_results_and_handles_timeout(self):
        order = self.start_online_payment()
        path = reverse('shop:online_order_success', args=[order.pk])
        error_message = 'Не удалось проверить статус. Попробуйте ещё раз.'
        for changes in (
            {'amount': ORDER_TOTAL_MINOR - 1},
            {'order_id': '00000000-0000-0000-0000-000000000000'},
            {'type': 'Refund'},
            {'currency': 'EUR'},
            {'err': 'transaction not found'},
        ):
            with self.subTest(changes=changes):
                self.gateway.return_value.json.return_value = {
                    'order_id': str(order.smartcore_order_id),
                    'amount': ORDER_TOTAL_MINOR,
                    'status': 2,
                    **changes,
                }
                response = self.client.post(path, follow=True)
                self.assertEqual(response.redirect_chain, [(path + '#payment-status', 302)])
                self.assertContains(response, error_message)
                order.refresh_from_db()
                self.assertEqual(order.payment_status, 'pending')

        self.gateway.side_effect = requests.Timeout
        response = self.client.post(path, follow=True)
        self.assertEqual(response.redirect_chain, [(path + '#payment-status', 302)])
        self.assertContains(response, error_message)
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'pending')
        self.assertNotContains(self.client.get(path), error_message)

    def test_refresh_records_a_verified_failed_payment(self):
        order = self.start_online_payment()
        path = reverse('shop:online_order_success', args=[order.pk])
        self.gateway.return_value.json.return_value = {
            'order_id': str(order.smartcore_order_id),
            'status': -1,
            'amount': ORDER_TOTAL_MINOR,
        }
        response = self.client.post(path, follow=True)
        self.assertEqual(response.redirect_chain, [(path + '#payment-status', 302)])
        self.assertContains(response, 'Оплата не прошла')
        self.assertNotContains(response, 'Обновить статус платежа')
        order.refresh_from_db()
        self.assertEqual(order.payment_status, 'failed')
        self.assertEqual(order.status, 'in_process')

    def test_refresh_rejects_missing_csrf_and_other_buyers(self):
        order = self.start_online_payment()
        path = reverse('shop:online_order_success', args=[order.pk])
        self.gateway.reset_mock()
        guarded_client = Client(enforce_csrf_checks=True)
        guarded_client.force_login(self.buyer)
        self.assertEqual(guarded_client.post(path).status_code, 403)
        self.gateway.assert_not_called()

        other = User.objects.create_user(username='other')
        Profile.objects.create(user=other)
        self.client.force_login(other)
        self.assertEqual(self.client.post(path).status_code, 404)
        self.gateway.assert_not_called()

        page = guarded_client.get(path)
        csrf = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', page.content)
        self.assertIsNotNone(csrf)
        self.gateway.return_value.json.return_value = {'order_id': str(order.smartcore_order_id), 'status': 1}
        response = guarded_client.post(path, {'csrfmiddlewaretoken': csrf.group(1).decode()})
        self.assertEqual(response.headers['Location'], path + '#payment-status')
        self.gateway.assert_called_once()
