from django.apps import AppConfig


class VisualConfig(AppConfig):
    """Django App Visual: страницы дашборда; данные берёт только из processor.services."""
    name = "visual"
    verbose_name = "Visual: страницы дашборда"
