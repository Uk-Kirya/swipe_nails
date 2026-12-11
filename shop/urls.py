from django.urls import path

from .views import (
    CartView,
    AddCartView,
    RemoveCartView,
    DecreaseCartView,
    DeleteAllCart,
    MakeOrderView,
    OrderView,
    OrderSuccessView
)

app_name = 'shop'

urlpatterns = [
    path('cart/', CartView.as_view(), name='cart'),
    path('add-to-cart/', AddCartView.as_view(), name='add_cart'),
    path('remove-from-cart/', RemoveCartView.as_view(), name='remove_cart'),
    path('count-from-cart/', DecreaseCartView.as_view(), name='count_cart'),
    path('make-order/', MakeOrderView.as_view(), name='make_order'),
    path('order/', OrderView.as_view(), name='order'),
    path('order-success/', OrderSuccessView.as_view(), name='order_success'),
    path('dc/', DeleteAllCart.as_view(), name='dc'),
]