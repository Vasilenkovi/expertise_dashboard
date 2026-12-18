from django.core.management.base import BaseCommand

from processor.synthetic import generate
from processor.demo_subfields import populate_subfields


class Command(BaseCommand):
    help = "Заполнить базу синтетическими данными (по умолчанию 1000 авторов, 6000 работ). Прежняя синтетика удаляется."

    def add_arguments(self, parser):
        parser.add_argument("--authors", type=int, default=1000)
        parser.add_argument("--works", type=int, default=6000)
        parser.add_argument("--seed", type=int, default=42)
        parser.add_argument("--year", type=int, default=2026, help="текущий год для P_ex")

    def handle(self, *args, **opts):
        stats = generate(n_authors=opts["authors"], n_works=opts["works"], seed=opts["seed"],
                         current_year=opts["year"], log=lambda m: self.stdout.write(m))
        populate_subfields(opts['year'], opts['seed'])
        self.stdout.write(self.style.SUCCESS(f"Готово: {stats}"))
