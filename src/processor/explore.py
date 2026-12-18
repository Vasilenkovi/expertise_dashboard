from collections import Counter, defaultdict
from itertools import groupby

from django.db.models import Count
from django.shortcuts import get_object_or_404

from .models import Author, AuthorExpertise, Authorship, Domain, WorkDomain
from .services import _neighbours


def directions():
    return Domain.objects.filter(level__in=[2, 3]).order_by("code")


def selected_domain(code):
    return get_object_or_404(directions(), pk=code) if code else None


def ranking(domain):
    return AuthorExpertise.objects.filter(domain=domain, n_papers__gt=0).select_related("author").order_by("-score", "author__name", "author_id")


def detail(domain):
    works = WorkDomain.objects.filter(domain=domain).values("work_id")
    related = (WorkDomain.objects.filter(work_id__in=works, domain__level=domain.level)
               .exclude(domain=domain).values("domain_id", "domain__label")
               .annotate(n=Count("work_id")).order_by("-n", "domain_id"))
    members = Authorship.objects.filter(work_id__in=works).order_by("work_id", "author_id").values_list("work_id", "author_id")
    teams = Counter()
    for _, rows in groupby(members, key=lambda row: row[0]):
        team = tuple(author for _, author in rows)
        if len(team) > 1:
            teams[team] += 1
    top = teams.most_common(10)
    names = Author.objects.in_bulk({member for team, _ in top for member in team})
    experts = list(ranking(domain)[:15])
    return {
        "years": list(WorkDomain.objects.filter(domain=domain).values("work__year").annotate(n=Count("work_id")).order_by("work__year")),
        "related": related[:12], "experts": experts,
        "chart": [{"label": e.author.name, "parts": [v * 0.25 for v in (e.p_t, e.p_ex, e.p_fwci, e.p_team)]} for e in experts],
        "teams": [(tuple(names[i] for i in team), n) for team, n in top],
    }


def collective(author_id, kind):
    author = get_object_or_404(Author.objects.select_related("main_domain"), pk=author_id)
    graph = _neighbours(author, n=50)
    # Include actual collaborators even if they fell below the stored similarity cutoff.
    coauthors = (Authorship.objects.filter(work_id__in=author.authorships.values("work_id"))
                 .exclude(author=author).values("author_id").annotate(n=Count("work_id"))
                 .order_by("-n", "author_id"))
    joint = {row["author_id"]: row["n"] for row in coauthors}
    similar = {node["id"]: node for node in graph["nodes"][1:]}
    ids = list(joint) if kind != "potential" else []
    if kind != "actual":
        ids.extend(key for key in similar if key not in joint)
    people = Author.objects.select_related("main_domain").in_bulk(ids)
    members = [(people[key], joint.get(key, 0), similar.get(key, {}).get("similarity")) for key in ids]
    return author, members
