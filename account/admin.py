from django.contrib import admin
from django.utils.html import format_html

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = [
        "get_image",
        "name",
        "is_active",
        "created_at"
    ]

    list_filter = [
        'is_active',
        'created_at',
    ]

    list_per_page = 50

    search_fields = [
        'name',
    ]

    # readonly_fields = [
    #     'user'
    # ]

    def get_image(self, obj):
        if obj.photo:
            return format_html('<img src="{}" width="100">', obj.photo.url)
        else:
            return "Фото не загружено"

    get_image.short_description = 'Фотография'

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)

        # скрываем user при редактировании
        if obj and 'user' in fields:
            fields.remove('user')

        return fields
