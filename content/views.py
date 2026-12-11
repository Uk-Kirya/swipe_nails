from django.db.models.functions import Lower
from django.http import HttpRequest, JsonResponse
from django.db.models import Q, Prefetch
from django.shortcuts import render, get_object_or_404
from django.views import View

from catalog.models import Category, Product, Video
from content.models import Page, Contact, Vacancy, Review, Benefit, AboutHome, Slider
from faq.models import CategoryFaq, QuestionFaq
from instructions.models import InstructionCard, QuestionInstruction, ExpertAdvice


class HomePage(View):
    def get(self, request):
        context = {
            "benefits": Benefit.objects.all(),
            "about": AboutHome.objects.first(),
            "categories": Category.objects.all().order_by("order"),
            "slider": Slider.objects.all().order_by("order"),
            "popular": Product.objects.filter(popular=True).all(),
            "new": Product.objects.filter(new=True).all(),
            "combo": Product.objects.filter(type='combo').all(),
            "videos": Video.objects.all(),
        }
        return render(request, 'home.html', context=context)


class PageView(View):
    def get(self, request, **kwargs):
        page = get_object_or_404(Page, slug=kwargs.get('slug'))

        context = {
            'page': page
        }

        if page.type == 'faq':
            faq_categories = CategoryFaq.objects.all().order_by('order').prefetch_related(
                Prefetch('questions', queryset=QuestionFaq.objects.all().order_by('order'))
            )
            context['faq_categories'] = faq_categories

        if page.type == 'contacts':
            context['contacts'] = Contact.objects.all().order_by('order')

        if page.type == 'career':
            context['vacancies'] = Vacancy.objects.all().order_by('order')

        if page.type == 'reviews':
            context['reviews'] = Review.objects.all().order_by('published_at')

        if page.type == 'instructions':
            context['cards'] = InstructionCard.objects.all().order_by('order')
            context['questions'] = QuestionInstruction.objects.all().order_by('order')
            context['advices'] = ExpertAdvice.objects.all().order_by('order')

        return render(request, 'page.html', context=context)


class ApplicationView(View):
    pass


class ArticlePage(View):
    pass


class SearchView(View):
    def get(self, request, **kwargs):
        query = request.GET.get('query', '').strip()

        products = Product.objects.none()

        if query:
            SEARCH_FIELDS = [
                'title',
                'text_1',
                'text_2',
                'text_3',
                'text_4',
                'text_5',
            ]

            q = Q()

            for field in SEARCH_FIELDS:
                q |= Q(**{f'{field}__icontains': query})

            products = (
                Product.objects
                .annotate(
                    search_title=Lower('title'),
                    search_text_1=Lower('text_1'),
                    search_text_2=Lower('text_2'),
                    search_text_3=Lower('text_3'),
                    search_text_4=Lower('text_4'),
                    search_text_5=Lower('text_5'),
                )
                .filter(q, in_stock=True)
                .order_by('order')
                .distinct()
            )

        context = {
            'query': query,
            'products': products,
        }

        return render(request, 'search.html', context=context)


def agreed_to_policy(request: HttpRequest) -> JsonResponse:
    if request.method == "POST":
        request.session['agreed_to_policy'] = True
        return JsonResponse({'status': 'ok'})
    else:
        return JsonResponse({'status': 'error'}, status=400)


import requests
from django.http import HttpResponse

def check_server_ip(request):
    try:
        response = requests.get('https://api.ipify.org', timeout=5)
        response.raise_for_status()
        return HttpResponse(f"IP сервера: {response.text}")
    except requests.RequestException as e:
        return HttpResponse(f"Ошибка определения IP: {e}", status=500)