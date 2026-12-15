from django.contrib import admin

from shop.models import OrderItem, Order, Document


class OrderItem(admin.TabularInline):
    model = OrderItem
    extra = 1


class DocumentItem(admin.TabularInline):
    model = Document
    extra = 1


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = 'get_title', 'date', 'total_sum', 'payment', 'user', 'status', 'payment_status'
    list_display_links = 'get_title',
    inlines = [
        OrderItem,
        DocumentItem
    ]

    list_filter = [
        'date',
        'status',
        'payment',
        'payment_status',
        'delivery'
    ]

    list_per_page = 50

    search_fields = [
        'get_username',
        'get_title'
    ]

    readonly_fields = [
        'user',
        'payment_status',
    ]

    def get_title(self, obj):
        return f'Заказ #{obj.pk}'

    get_title.short_description = 'Заказ'


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = 'title', 'order', 'created_at'
    list_display_links = 'title', 'order'
