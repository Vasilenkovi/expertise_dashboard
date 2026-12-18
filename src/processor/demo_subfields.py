import json
import random
from collections import defaultdict
from pathlib import Path

from django.db import transaction
from django.db.models import Prefetch

from .models import AuthorExpertise, Domain, Work, WorkDomain
from .synthetic import SyntheticGrader, _load_profile_builder, normalize_expertise


@transaction.atomic
def populate_subfields(year, seed=42):
    """Добавляет демонстрационный уровень 3 для существующего снимка целиком."""
    if WorkDomain.objects.filter(work__is_synthetic=True, domain__level=3).exists():
        return
    tree = json.loads(Path(__file__).with_name("fos_subfields.json").read_text(encoding="utf-8-sig"))
    children = defaultdict(list)
    for parent, nodes in tree.items():
        if not Domain.objects.filter(pk=parent).exists():
            continue
        for code, label in nodes:
            Domain.objects.get_or_create(code=code, defaults={"label":label, "label_en":label, "level":3, "parent_id":parent})
            children[parent].append(code)
    profiles = {}
    Profile, Config = _load_profile_builder()
    config = Config(current_year=year, top_n=6)
    generator = random.Random(seed)
    links = []
    works = Work.objects.filter(is_synthetic=True).order_by("id").prefetch_related(
        Prefetch("domains", queryset=WorkDomain.objects.filter(domain__level=2)), "authorships__author")
    for work in works.iterator(chunk_size=300):
        grades = []
        for link in work.domains.all():
            if not children[link.domain_id]:
                continue
            code = generator.choice(children[link.domain_id])
            links.append(WorkDomain(work_id=work.pk, domain_id=code, rank=link.rank, share=link.share))
            grades.append(dict(domain=code, term_share=link.share, term_depth_sum=link.share*generator.uniform(2,9),
                               tool_depth_sum=link.share*generator.uniform(0,3)))
        team = [a.author for a in work.authorships.all()]
        for author in team:
            if not author.is_synthetic or not grades:
                continue
            if author.pk not in profiles:
                profile = Profile(author.name, None, author.email)
                profile.orcid = author.orcid
                profiles[author.pk] = profile
            profiles[author.pk].upload_paper(dict(scores=[{"domain":g["domain"], "score":g["term_share"]} for g in grades],
                grades=grades, coauthors=[a.orcid for a in team if a.pk != author.pk], year=work.year, fwci=work.fwci))
    WorkDomain.objects.bulk_create(links, batch_size=1000)
    rows = []
    for author_id, profile in profiles.items():
        for code, grade in profile.calculate_expertise(SyntheticGrader(), config).items():
            fields = vars(grade).copy()
            fields.pop("domain")
            rows.append(AuthorExpertise(author_id=author_id, domain_id=code, **fields))
    normalize_expertise(rows, [config.k1, config.k2, config.k3, config.k4])
    AuthorExpertise.objects.bulk_create(rows, batch_size=1000)
