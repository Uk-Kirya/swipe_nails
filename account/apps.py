from django.apps import AppConfig


class AccountConfig(AppConfig):
    name = 'account'
    verbose_name = 'Аккаунты'
    verbose_name_plural = 'Аккаунты'

    def ready(self):
        import swipe_nails.signals
