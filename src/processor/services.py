"""Агрегаты для страниц дашборда (интерфейс Processor -> Visual на диаграмме развёртывания).

Возвращают простые словари и списки, готовые к JSON: Visual только отображает их.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from django.db.models import Avg, Count, Prefetch, Q

from .models import Author, AuthorExpertise, AuthorSimilarity, Domain, Work, WorkDomain
from .taxonomy import FOS_L1, area_of, domain_color


def _filtered_works(year_from=None, year_to=None, work_type=None):
    qs = Work.objects.all()
    if year_from:
        qs = qs.filter(year__gte=year_from)
    if year_to:
        qs = qs.filter(year__lte=year_to)
    if work_type:
        qs = qs.filter(work_type=work_type)
    return qs


def overview(year_from=None, year_to=None, work_type=None) -> dict:
    """Страница «Обзор организации»: KPI, treemap, динамика, объём × качество, концентрация."""
    works = _filtered_works(year_from, year_to, work_type)
    work_ids = works.values("id")
    labels = dict(Domain.objects.values_list("code", "label"))

    # основное направление работы — WorkDomain с rank=1
    primary = WorkDomain.objects.filter(work__in=work_ids, rank=1, domain__level=2)
    # работы и FWCI — без соединения с авторствами (иначе строки размножаются по числу авторов)
    per_dir = {r["domain_id"]: r for r in primary.values("domain_id").annotate(n=Count("work_id"),
                                                                               fwci=Avg("work__fwci"))}
    for r in primary.values("domain_id").annotate(authors=Count("work__authorships__author", distinct=True)):
        per_dir[r["domain_id"]]["authors"] = r["authors"]
    n_authors = Author.objects.filter(authorships__work__in=work_ids).distinct().count()
    kpi = {
        "works": works.count(),
        "authors": n_authors,
        "directions": len(per_dir),
        "mean_fwci": round(works.aggregate(v=Avg("fwci"))["v"] or 0, 2),
        "interdisciplinary_share": round(100 * works.filter(is_interdisciplinary=True).count()
                                         / max(works.count(), 1), 1),
    }

    # treemap: уровень 1 -> уровень 2
    tm = {"ids": [], "labels": [], "parents": [], "values": [], "colors": [], "codes": []}
    for a, (label, _, color) in FOS_L1.items():
        total = sum(r["n"] for c, r in per_dir.items() if area_of(c) == a)
        if not total:
            continue
        tm["ids"].append(a), tm["labels"].append(label), tm["parents"].append("")
        tm["values"].append(total), tm["colors"].append(color), tm["codes"].append(a)
    for c, r in sorted(per_dir.items()):
        tm["ids"].append(c), tm["labels"].append(labels[c]), tm["parents"].append(area_of(c))
        tm["values"].append(r["n"]), tm["colors"].append(domain_color(c)), tm["codes"].append(c)

    # динамика по укрупнённым областям
    by_year_area = Counter()
    for year, code in primary.values_list("work__year", "domain_id"):
        by_year_area[(year, area_of(code))] += 1
    years = sorted({y for y, _ in by_year_area})
    dynamics = {"years": years, "series": [
        {"name": FOS_L1[a][0], "color": FOS_L1[a][2], "values": [by_year_area[(y, a)] for y in years]}
        for a in FOS_L1 if any(by_year_area[(y, a)] for y in years)]}

    bubbles = [{"code": c, "label": labels[c], "works": r["n"], "fwci": round(r["fwci"] or 0, 2),
                "authors": r["authors"], "color": domain_color(c)} for c, r in sorted(per_dir.items())]

    # концентрация публикаций среди авторов (кривая Лоренца)
    counts = sorted(Author.objects.filter(authorships__work__in=work_ids)
                    .annotate(n=Count("authorships", filter=Q(authorships__work__in=work_ids)))
                    .values_list("n", flat=True))
    lorenz = _lorenz(counts)

    top_authors = list(Author.objects.filter(authorships__work__in=work_ids)
                       .annotate(n=Count("authorships", filter=Q(authorships__work__in=work_ids)))
                       .order_by("-n", "name")[:10]
                       .values("id", "name", "n", "mean_fwci", "main_domain__label"))
    bounds = Work.objects.order_by("year").values_list("year", flat=True)
    return {"kpi": kpi, "treemap": tm, "dynamics": dynamics, "bubbles": bubbles, "lorenz": lorenz,
            "top_authors": top_authors,
            "year_bounds": [bounds.first(), Work.objects.order_by("-year").values_list("year", flat=True).first()],
            "work_types": Work.Type.choices}


def _lorenz(counts: list[int], points: int = 50) -> dict:
    if not counts:
        return {"x": [0, 1], "y": [0, 1], "gini": 0}
    total, n = sum(counts), len(counts)
    cum, acc = [0.0], 0
    for c in counts:
        acc += c
        cum.append(acc / total)
    step = max(1, n // points)
    idx = list(range(0, n + 1, step)) + ([n] if n % step else [])
    gini = 1 - sum((cum[i] + cum[i - 1]) / n for i in range(1, n + 1))
    return {"x": [round(i / n, 4) for i in idx], "y": [round(cum[i], 4) for i in idx], "gini": round(gini, 2)}


def search_authors(query: str, limit: int = 20) -> list[dict]:
    qs = Author.objects.filter(Q(name__icontains=query) | Q(orcid__icontains=query)) if query else Author.objects
    return list(qs.order_by("-n_works")[:limit].values("id", "name", "orcid", "n_works", "main_domain__label"))


class AuthorNotFound(LookupError):
    pass


def author_profile(author_id: int) -> dict:
    """Страница «Профиль сотрудника»."""
    try:
        author = Author.objects.select_related("main_domain").get(pk=author_id)
    except Author.DoesNotExist as exc:
        raise AuthorNotFound(author_id) from exc
    labels = dict(Domain.objects.values_list("code", "label"))
    works = list(Work.objects.filter(authorships__author=author)
                 .prefetch_related(Prefetch("domains", queryset=WorkDomain.objects.filter(domain__level=2)), "authorships__author").order_by("-year", "title"))

    # публикационная активность: работы по годам с разбивкой по основному направлению + FWCI
    by_year_dir, fwci_by_year = Counter(), defaultdict(list)
    for w in works:
        main = next((d.domain_id for d in w.domains.all() if d.rank == 1), None)
        by_year_dir[(w.year, main)] += 1
        if w.fwci is not None:
            fwci_by_year[w.year].append(w.fwci)
    years = list(range(min((w.year for w in works), default=0), max((w.year for w in works), default=-1) + 1))
    dirs = [d for d, _ in Counter(d for (_, d) in by_year_dir.elements()).most_common()]
    activity = {
        "years": years,
        "series": [{"code": d, "name": f"{d} {labels.get(d, '')}", "color": domain_color(d),
                    "values": [by_year_dir[(y, d)] for y in years]} for d in dirs[:6]],
        "fwci": [round(sum(fwci_by_year[y]) / len(fwci_by_year[y]), 2) if fwci_by_year[y] else None for y in years],
    }
    if len(dirs) > 6:
        activity["series"].append({"code": "other", "name": "другие", "color": "#BBBBBB",
                                   "values": [sum(by_year_dir[(y, d)] for d in dirs[6:]) for y in years]})

    # темы: доли domain_scores; междисциплинарность: пары направлений в одной работе
    scores = list(author.domain_scores.select_related("domain")[:8])
    total = sum(s.score for s in author.domain_scores.all()) or 1
    topics = [{"code": s.domain_id, "label": s.domain.label, "share": round(100 * s.score / total, 1),
               "color": domain_color(s.domain_id)} for s in scores]
    pairs = Counter()
    n_inter = 0
    for w in works:
        doms = [d.domain_id for d in w.domains.all() if d.share >= 0.15]
        if w.is_interdisciplinary:
            n_inter += 1
        for a, b in _pairs(doms):
            pairs[(a, b)] += 1
    pair_rows = [{"a": a, "b": b, "label": f"{labels[a]} + {labels[b]}", "n": n,
                  "color_a": domain_color(a), "color_b": domain_color(b)} for (a, b), n in pairs.most_common(6)]

    # радар компетенций: 6 направлений, E_f нормированный; медиана по организации
    exp = list(author.expertise.filter(domain__level=2).select_related("domain").order_by("-score_norm")[:6])
    medians = _median_by_domain([e.domain_id for e in exp])
    radar = [{"code": e.domain_id, "label": e.domain.label, "value": round(e.score_norm, 3),
              "median": medians.get(e.domain_id, 0), "p_t": round(e.p_t, 2), "p_ex": round(e.p_ex, 2),
              "p_fwci": round(e.p_fwci, 2), "p_team": round(e.p_team, 2), "n_papers": e.n_papers,
              "color": domain_color(e.domain_id)} for e in exp]

    neighbours = _neighbours(author)
    return {
        "author": {"id": author.id, "name": author.name, "orcid": author.orcid, "affiliation": author.affiliation,
                   "first_year": author.first_year, "last_year": author.last_year, "n_works": author.n_works,
                   "mean_fwci": author.mean_fwci, "main_domain": author.main_domain.label if author.main_domain else "",
                   "n_coauthors": len({a.author_id for w in works for a in w.authorships.all()} - {author.id}),
                   "is_synthetic": author.is_synthetic},
        "activity": activity,
        "topics": topics,
        "pairs": pair_rows,
        "interdisciplinary": {"n": n_inter, "share": round(100 * n_inter / max(len(works), 1), 1)},
        "radar": radar,
        "neighbours": neighbours,
        "works": [{"id": w.id, "year": w.year, "title": w.title, "venue": w.venue, "type": w.get_work_type_display(),
                   "fwci": w.fwci, "doi": w.doi,
                   "domains": [{"code": d.domain_id, "label": labels[d.domain_id], "share": round(100 * d.share),
                                "color": domain_color(d.domain_id)} for d in w.domains.all()],
                   "coauthors": [{"id": a.author_id, "name": a.author.name} for a in w.authorships.all()
                                 if a.author_id != author.id]} for w in works],
    }


def _pairs(items):
    items = sorted(set(items))
    return [(a, b) for i, a in enumerate(items) for b in items[i + 1:]]


def _median_by_domain(codes) -> dict:
    out = {}
    for code in codes:
        vals = sorted(AuthorExpertise.objects.filter(domain_id=code).values_list("score_norm", flat=True))
        if vals:
            m = len(vals) // 2
            out[code] = round(vals[m] if len(vals) % 2 else (vals[m - 1] + vals[m]) / 2, 3)
    return out


def _neighbours(author, n: int = 10) -> dict:
    """Эго-граф: автор в центре, близкие авторы по кругу (ближе к центру — выше близость)."""
    links = list(AuthorSimilarity.objects.filter(author=author).select_related("other", "other__main_domain")[:n])
    nodes = [{"id": author.id, "name": author.name, "x": 0.0, "y": 0.0, "ego": True,
              "color": domain_color(author.main_domain_id) if author.main_domain_id else "#999999",
              "domain": author.main_domain.label if author.main_domain else "", "n_works": author.n_works}]
    edges = []
    for i, link in enumerate(links):          # links уже по убыванию близости
        angle = 2 * math.pi * i / max(len(links), 1) + 0.3
        r = 0.45 + 0.5 * i / max(len(links) - 1, 1)   # ранг близости: ближайший — ближе к центру
        o = link.other
        nodes.append({"id": o.id, "name": o.name, "x": round(r * math.cos(angle), 4), "y": round(r * math.sin(angle), 4),
                      "ego": False, "color": domain_color(o.main_domain_id) if o.main_domain_id else "#999999",
                      "domain": o.main_domain.label if o.main_domain else "", "n_works": o.n_works,
                      "similarity": link.similarity, "is_coauthor": link.is_coauthor, "n_joint": link.n_joint_works})
        edges.append({"source": 0, "target": i + 1, "similarity": link.similarity, "is_coauthor": link.is_coauthor})
    return {"nodes": nodes, "edges": edges}
