import os

from django.contrib.auth.models import User
from django.db import models

from account.models import Profile


def path_to_documents__root(instance, filename):
    return os.path.join('documents', filename)


class Order(models.Model):
    class PaymentStatus(models.TextChoices):
        PENDING = 'pending', 'Ожидает оплаты'
        PAID = 'paid', 'Оплачен'
        FAILED = 'failed', 'Оплата не прошла'

    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'

    STATUS = [
        ('in_process', 'В процессе'),
        ('done', 'Выполнен'),
        ('canceled', 'Отменен'),
    ]

    name = models.CharField(max_length=500, blank=False, null=False, verbose_name='Имя')
    phone = models.CharField(max_length=500, blank=False, null=False, verbose_name='Телефон')
    email = models.CharField(max_length=500, blank=False, null=False, verbose_name='Почта')
    delivery = models.CharField(max_length=500, blank=False, null=False, verbose_name='Вид доставки')
    address = models.TextField(blank=True, verbose_name='Адрес доставки')
    payment = models.CharField(max_length=500, blank=False, null=False, verbose_name='Тип оплаты')
    total_sum = models.DecimalField(max_digits=8, decimal_places=2, verbose_name='Общая сумма заказа')
    date = models.DateTimeField(auto_now_add=True, blank=False, null=False, verbose_name='Дата заказа')
    status = models.CharField(max_length=500, blank=False, null=False, choices=STATUS, verbose_name='Статус заказа')
    user = models.ForeignKey(Profile, blank=True, on_delete=models.CASCADE, verbose_name='Покупатель')
    payment_status = models.CharField(max_length=10, blank=True, default='', choices=PaymentStatus.choices,
                                      verbose_name='Статус онлайн-оплаты')
    smartcore_order_id = models.UUIDField(unique=True, null=True, editable=False)
    smartcore_form_url = models.URLField(max_length=2048, blank=True, editable=False)

    def __str__(self):
        return f'Заказ #{self.id} от {self.name} на сумму {self.total_sum}'


class OrderItem(models.Model):
    class Meta:
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'

    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey('catalog.Product', on_delete=models.CASCADE, verbose_name='Продукт')
    quantity = models.PositiveIntegerField(default=1, verbose_name='Количество')
    price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Стоимость')

    def __str__(self):
        return f"{self.product.title} x {self.quantity}"


class Document(models.Model):
    class Meta:
        verbose_name = 'Документ'
        verbose_name_plural = 'Документы'

    order = models.ForeignKey(Order, related_name='documents', on_delete=models.CASCADE, verbose_name='Заказ')
    title = models.CharField(max_length=500, blank=False, verbose_name='Название файла')
    link = models.CharField(max_length=500, blank=True, verbose_name='Ссылка на документ')
    file = models.FileField(upload_to=path_to_documents__root, blank=True, verbose_name='Файл')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата публикации')

    def __str__(self):
        return f'Файл {self.title} ({self.order})'
