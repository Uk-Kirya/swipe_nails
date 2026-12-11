from django.shortcuts import render, get_object_or_404
from django.views import View

from catalog.models import Category, Style, Color, Product
from content.models import Benefit

from django.template.loader import render_to_string
from django.http import JsonResponse


class CatalogView(View):
    def get(self, request):

        context = {
            "categories": Category.objects.all().order_by('order'),
            "styles": Style.objects.all().order_by('order'),
        }

        return render(request, template_name='catalog.html', context=context)


class CategoryView(View):
    def get(self, request, **kwargs):
        category = get_object_or_404(
            Category,
            slug=kwargs.get('slug')
        )

        products = category.products.all().order_by('order')

        color_id = request.GET.get('color')

        if color_id:
            products = products.filter(color_id=color_id)

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            html = render_to_string(
                'includes/product_list.html',
                {'products': products},
                request=request
            )

            return JsonResponse({'html': html})

        context = {
            'category': category,
            'colors': Color.objects.all().order_by('title'),
            'products': products,
        }

        return render(
            request,
            'category.html',
            context
        )


class StyleView(View):
    def get(self, request, **kwargs):
        style = get_object_or_404(
            Style,
            slug=kwargs.get('slug')
        )

        products = style.products.all().order_by('order')

        color_id = request.GET.get('color')

        if color_id:
            products = products.filter(color_id=color_id)

        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            html = render_to_string(
                'includes/product_list.html',
                {'products': products},
                request=request
            )

            return JsonResponse({'html': html})

        context = {
            'style': style,
            'colors': Color.objects.all().order_by('title'),
            'products': products,
        }

        return render(request, 'style.html', context)


class ProductView(View):
    def get(self, request, **kwargs):
        product = get_object_or_404(Product, slug=kwargs.get('slug'))

        context = {
            "product": product,
            "benefits": Benefit.objects.all(),
            "products": Product.objects.exclude(slug=product.slug).order_by('order')[:8],
        }

        return render(request, template_name='product.html', context=context)
