from django.apps import AppConfig


class ProcessorConfig(AppConfig):
    """Django App Processor: модель данных, загрузка (Profile Builder / синтетика), агрегаты."""
    name = "processor"
    verbose_name = "Processor: данные профилей"
