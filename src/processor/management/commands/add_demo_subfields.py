from django.core.management.base import BaseCommand
from processor.demo_subfields import populate_subfields


class Command(BaseCommand):
    help = "Дополнить существующую синтетическую выборку демонстрационными данными FOS 3"

    def add_arguments(self, parser):
        parser.add_argument("--year", type=int, default=2026)
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, **options):
        populate_subfields(options["year"], options["seed"])
