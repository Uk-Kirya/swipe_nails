import os
import uuid

from django.contrib.auth.models import User
from django.db import models

from .validators import validate_image_format


def user_directory_path_ava(instance, filename):
    ext = filename.split('.')[-1]
    filename = f"{uuid.uuid4()}.{ext}"
    return os.path.join('user', instance.user.username, filename)


class Profile(models.Model):
    class Meta:
        verbose_name = "Профиль"
        verbose_name_plural = "Профили"

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=100, blank=True, verbose_name='Имя')
    phone = models.CharField(max_length=100, blank=True, verbose_name='Телефон')
    photo = models.FileField(upload_to=user_directory_path_ava, blank=True, null=True, verbose_name='Фото профиля', validators=[validate_image_format])
    location = models.CharField(max_length=100, blank=True, verbose_name='Адрес')
    is_active = models.BooleanField(default=True, verbose_name='Активный')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата регистрации')

    def save(self, *args, **kwargs):
        # Проверяем, есть ли уже загруженное фото
        if self.photo:
            try:
                # Получаем текущий объект из базы данных
                current_profile = Profile.objects.get(pk=self.pk)
                # Проверяем, отличается ли новое фото от старого
                if current_profile.photo != self.photo:
                    # Удаляем старое фото
                    if current_profile.photo:
                        if os.path.isfile(current_profile.photo.path):
                            os.remove(current_profile.photo.path)
                else:
                    # Если фото не изменилось, не обрабатываем его
                    super().save(*args, **kwargs)
                    return
            except Profile.DoesNotExist:
                # Если объект не существует, ничего не делаем
                pass

        super().save(*args, **kwargs)

    def __str__(self):
        return self.name or self.user.username
