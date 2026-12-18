"""Синтетические данные для дашборда: авторы ТПУ, работы, направления, экспертиза, близость.

Структура правдоподобна, значения — нет: авторы объединены в исследовательские группы с
основным и смежным направлением, работы пишутся внутри групп (иногда с участником другой
группы), часть работ междисциплинарна. Имена и ORCID вымышленные (is_synthetic=True).

Экспертиза считается Profile.calculate_expertise из profile_builder (тот же код, что будет
у Profile Builder), с синтетическим taxonomyGrader: доли терминов — доли направлений работы,
глубины терминов и инструментов — случайные.
"""
from __future__ import annotations

import math
import random
import sys
from bisect import bisect_left as _bisect_left
from bisect import bisect_right as _bisect_right
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from django.conf import settings
from django.db import transaction

from .models import (Author, AuthorDomainScore, AuthorExpertise, AuthorSimilarity, Authorship, Domain, Work,
                     WorkDomain)
from .taxonomy import FOS_L1, FOS_L2, area_of

# частота направлений у групп — технический вуз: инженерия, физика, химия
DOMAIN_WEIGHTS = {
    "2.05": 14, "2.04": 11, "2.03": 10, "2.02": 9, "1.03": 9, "1.04": 7, "2.07": 5, "2.10": 5, "1.05": 5,
    "1.02": 5, "1.01": 2, "2.06": 2, "3.02": 2, "5.03": 2, "5.02": 2, "2.01": 2, "1.06": 1, "3.01": 1,
    "6.02": 1, "5.04": 1, "2.09": 1, "3.04": 1, "6.01": 1,
}
SCHOOLS = {
    "1": "Исследовательская школа физики высокоэнергетических процессов",
    "2": "Инженерная школа новых производственных технологий",
    "3": "Исследовательская школа химических и биомедицинских технологий",
    "4": "Инженерная школа природных ресурсов",
    "5": "Школа инженерного предпринимательства",
    "6": "Школа базовой инженерной подготовки",
}
SURNAMES = ["Иванов", "Петров", "Сидоров", "Кузнецов", "Смирнов", "Попов", "Волков", "Соколов", "Лебедев",
            "Козлов", "Новиков", "Морозов", "Егоров", "Павлов", "Семёнов", "Голубев", "Виноградов", "Богданов",
            "Воробьёв", "Фёдоров", "Михайлов", "Беляев", "Тарасов", "Белов", "Комаров", "Орлов", "Киселёв",
            "Макаров", "Андреев", "Ковалёв", "Ильин", "Гусев", "Титов", "Кузьмин", "Кудрявцев", "Баранов",
            "Куликов", "Алексеев", "Степанов", "Яковлев", "Сорокин", "Сергеев", "Романов", "Захаров", "Борисов",
            "Королёв", "Герасимов", "Пономарёв", "Григорьев", "Лазарев", "Медведев", "Ершов", "Никитин",
            "Соболев", "Рябов", "Поляков", "Цветков", "Данилов", "Жуков", "Фролов", "Журавлёв", "Николаев"]
INITIALS = "АБВГДЕИКЛМНОПРСТЮЯ"
METHODS = {
    "1": ["Моделирование", "Спектроскопия", "Численный анализ", "Исследование", "Измерение", "Расчёт"],
    "2": ["Разработка", "Оптимизация", "Синтез", "Испытания", "Моделирование", "Технология получения"],
    "3": ["Оценка", "Диагностика", "Клиническое исследование", "Анализ эффективности"],
    "4": ["Оценка", "Мониторинг", "Повышение урожайности"],
    "5": ["Анализ", "Оценка", "Методика", "Исследование"],
    "6": ["Анализ", "Интерпретация", "Исследование"],
}
OBJECTS = {
    "1": ["плазменных процессов", "тонких плёнок", "квантовых систем", "катализаторов", "геологических структур",
          "нейросетевых моделей"],
    "2": ["износостойких покрытий", "композиционных материалов", "энергетических установок", "систем управления",
          "аддитивного производства", "теплообменного оборудования", "наноструктурированных порошков"],
    "3": ["биосовместимых имплантов", "методов визуализации", "радиофармпрепаратов"],
    "4": ["почвенного покрова", "агроэкосистем"],
    "5": ["инженерного образования", "инновационных проектов", "региональной экономики"],
    "6": ["научного дискурса", "технических текстов"],
}
VENUES = {
    "1": ["Physical Review B", "Journal of Physics: Conference Series", "Известия вузов. Физика"],
    "2": ["Materials Science and Engineering A", "Известия ТПУ. Инжиниринг георесурсов", "Energy",
          "IOP Conference Series: Materials Science and Engineering"],
    "3": ["Biomaterials", "Сибирский журнал клинической и экспериментальной медицины"],
    "4": ["Agronomy", "Вестник Томского ГУ"],
    "5": ["Higher Education in Russia", "Journal of Physics: Conference Series"],
    "6": ["Язык и культура", "Вопросы филологии"],
}


@dataclass
class Group:
    main: str
    secondary: str
    p_inter: float
    members: list


@dataclass
class Grade:
    """Оценка статьи по направлению в формате taxonomyGrader (контракт в Profile.py)."""
    domain: str
    term_share: float
    term_depth_sum: float
    tool_depth_sum: float


class SyntheticGrader:
    def grade(self, paper):
        return [Grade(**g) for g in paper["grades"]]


def _orcid(rng: random.Random) -> str:
    """Вымышленный ORCID с корректной контрольной цифрой (ISO 7064 11,2)."""
    digits = [0, 0, 0, 9] + [rng.randint(0, 9) for _ in range(11)]  # префикс 0009 — заведомо синтетика
    total = 0
    for d in digits:
        total = (total + d) * 2
    check = (12 - total % 11) % 11
    s = "".join(map(str, digits)) + ("X" if check == 10 else str(check))
    return f"{s[0:4]}-{s[4:8]}-{s[8:12]}-{s[12:16]}"


def _weighted(rng, items, weights):
    return rng.choices(items, weights=weights, k=1)[0]


def _load_profile_builder():
    src = str(settings.PROFILE_BUILDER_SRC)
    if src not in sys.path:
        sys.path.insert(0, src)
    from researcher_profile.Profile import ExpertiseConfig, Profile  # noqa: E402
    return Profile, ExpertiseConfig


def normalize_expertise(rows, k):
    """score_norm: взвешенное среднее перцентилей компонент P_t, P_ex, P_FWCI, P_team среди авторов
    организации в том же направлении (0..1; 0,5 — медиана). Компоненты Profile.py имеют разные
    шкалы (суммы глубин, число статей × команд), а у максимума есть выбросы — перцентили к ним
    устойчивы и читаются как «выше, чем у X% авторов ТПУ в этом направлении»."""
    by_domain = defaultdict(list)
    for e in rows:
        by_domain[e.domain_id].append(e)
    for items in by_domain.values():
        pct = {id(e): [0.0] * 4 for e in items}
        for j, attr in enumerate(("p_t", "p_ex", "p_fwci", "p_team")):
            values = sorted(getattr(e, attr) for e in items)
            n = len(values)
            for e in items:
                v = getattr(e, attr)
                below = _bisect_left(values, v)
                equal = _bisect_right(values, v) - below
                pct[id(e)][j] = (below + 0.5 * equal) / n          # перцентиль со средним рангом
        for e in items:
            e.score_norm = round(sum(kj * p for kj, p in zip(k, pct[id(e)])) / sum(k), 4)


def flush_synthetic():
    if Author.objects.filter(is_synthetic=False).exists() or Work.objects.filter(is_synthetic=False).exists():
        raise RuntimeError("В базе есть несинтетические данные — очистка отменена")
    for model in (AuthorSimilarity, AuthorExpertise, AuthorDomainScore, WorkDomain, Authorship, Work, Author):
        model.objects.all().delete()


def ensure_taxonomy():
    for code, (label, label_en, _) in FOS_L1.items():
        Domain.objects.update_or_create(code=code, defaults=dict(label=label, label_en=label_en, level=1, parent=None))
    for code, (label, label_en) in FOS_L2.items():
        Domain.objects.update_or_create(code=code, defaults=dict(label=label, label_en=label_en, level=2,
                                                                 parent_id=area_of(code)))


@transaction.atomic
def generate(n_authors=1000, n_works=6000, seed=42, current_year=2026, top_n=6, log=print):
    """top_n=6 — экспертиза по 6 направлениям (радар профиля с 6 осями)."""
    rng = random.Random(seed)
    flush_synthetic()
    ensure_taxonomy()
    codes = list(DOMAIN_WEIGHTS)
    weights = list(DOMAIN_WEIGHTS.values())

    # ---------------------------------------------------------------- группы и авторы
    n_groups = max(2, n_authors // 8)
    groups = []
    for _ in range(n_groups):
        main = _weighted(rng, codes, weights)
        same_area = [c for c in codes if area_of(c) == area_of(main) and c != main]
        pool = same_area if (same_area and rng.random() < 0.65) else [c for c in codes if c != main]
        secondary = _weighted(rng, pool, [DOMAIN_WEIGHTS[c] for c in pool])
        groups.append(Group(main, secondary, rng.uniform(0.1, 0.55), []))

    authors, author_meta = [], []
    used_orcids = set()
    for i in range(n_authors):
        g = rng.randrange(n_groups)
        start = rng.choice(range(1996, current_year - 1))
        end = current_year if rng.random() > 0.12 else rng.randint(min(start + 3, current_year), current_year)
        orcid = _orcid(rng)
        while orcid in used_orcids:
            orcid = _orcid(rng)
        used_orcids.add(orcid)
        name = f"{rng.choice(SURNAMES)} {rng.choice(INITIALS)}. {rng.choice(INITIALS)}."
        authors.append(Author(orcid=orcid, name=name, is_synthetic=True,
                              affiliation=f"ТПУ, {SCHOOLS[area_of(groups[g].main)]}",
                              email=f"author{i + 1}@example.org"))
        author_meta.append({"group": g, "start": start, "end": end, "productivity": rng.paretovariate(1.7)})
        groups[g].members.append(i)
        if rng.random() < 0.1:                      # часть авторов работает в двух группах
            second = groups[rng.randrange(n_groups)]
            if i not in second.members:
                second.members.append(i)
    Author.objects.bulk_create(authors)
    authors = list(Author.objects.filter(is_synthetic=True).order_by("id"))
    log(f"авторов: {len(authors)}, групп: {n_groups}")

    # ---------------------------------------------------------------- работы
    years = list(range(2005, current_year + 1))
    year_w = [0.3 + 2.5 / (1 + math.exp(-(y - 2013) / 2.0)) - (0.6 if y == current_year else 0) for y in years]
    group_w = [sum(author_meta[m]["productivity"] for m in g.members) or 0.01 for g in groups]
    works, work_authors, work_domains, papers_by_author = [], [], [], defaultdict(list)
    for w in range(n_works):
        gi = _weighted(rng, range(n_groups), group_w)
        group = groups[gi]
        year = _weighted(rng, years, year_w)
        # уникальные участники: размер команды не может превысить их число (иначе цикл ниже не завершится)
        active = sorted({m for m in group.members if author_meta[m]["start"] <= year <= author_meta[m]["end"]})
        if not active:
            active = sorted(set(group.members)) or [rng.randrange(n_authors)]
        k = min(len(active), 1 + min(int(rng.expovariate(0.55)), 6))
        team = []
        while len(team) < k:
            cand = _weighted(rng, active, [author_meta[m]["productivity"] for m in active])
            if cand not in team:
                team.append(cand)
        if rng.random() < 0.25:                      # участник другой группы
            other = rng.randrange(n_authors)
            if other not in team:
                team.append(other)
        # направления работы (term_share); междисциплинарная — ни одно не больше 50%
        if rng.random() < group.p_inter:
            third = _weighted(rng, codes, weights)
            shares = {group.main: rng.uniform(0.35, 0.5), group.secondary: rng.uniform(0.25, 0.45)}
            if third not in shares:
                shares[third] = rng.uniform(0.05, 0.25)
        else:
            shares = {group.main: rng.uniform(0.75, 1.0)}
            if rng.random() < 0.6:
                shares[group.secondary] = rng.uniform(0.05, 0.25)
        total = sum(shares.values())
        shares = {d: s / total for d, s in sorted(shares.items(), key=lambda kv: -kv[1])}
        l1 = area_of(group.main)
        fwci = round(min(rng.lognormvariate(-0.35 + (0.15 if l1 == "1" else 0), 0.85), 25), 2)
        age = current_year - year
        works.append(Work(
            title=f"{rng.choice(METHODS[l1])} {rng.choice(OBJECTS[l1])}: {FOS_L2[group.main][0].lower()}",
            abstract=("Синтетическая аннотация. В работе рассматриваются "
                      f"{rng.choice(OBJECTS[l1])} в контексте направления «{FOS_L2[group.main][0]}»."),
            year=year, venue=rng.choice(VENUES[l1]), doi=f"10.0000/synthetic.{seed}.{w + 1}",
            work_type=_weighted(rng, ["article", "conference", "review", "book_chapter"], [64, 30, 3, 3]),
            fwci=fwci, cited_by_count=int(round(fwci * min(age, 12) * rng.uniform(0.8, 2.2))),
            is_interdisciplinary=max(shares.values()) <= 0.5, is_synthetic=True,
        ))
        work_authors.append(team)
        work_domains.append(shares)
    Work.objects.bulk_create(works, batch_size=2000)
    works = list(Work.objects.filter(is_synthetic=True).order_by("id"))

    Authorship.objects.bulk_create([
        Authorship(work=wk, author=authors[a], position=p, is_corresponding=(p == 0))
        for wk, team in zip(works, work_authors) for p, a in enumerate(team)
    ], batch_size=5000)
    WorkDomain.objects.bulk_create([
        WorkDomain(work=wk, domain_id=d, share=round(s, 4), rank=r + 1)
        for wk, shares in zip(works, work_domains) for r, (d, s) in enumerate(shares.items())
    ], batch_size=5000)
    log(f"работ: {len(works)}, авторств: {sum(len(t) for t in work_authors)}")

    # ---------------------------------------------------------------- профили (Profile.py)
    Profile, ExpertiseConfig = _load_profile_builder()
    config = ExpertiseConfig(current_year=current_year, top_n=top_n)
    grader = SyntheticGrader()
    for wk, team, shares in zip(works, work_authors, work_domains):
        grades = [dict(domain=d, term_share=s, term_depth_sum=round(s * rng.uniform(2, 9), 3),
                       tool_depth_sum=round(s * rng.uniform(0, 3), 3)) for d, s in shares.items()]
        for a in team:
            papers_by_author[a].append({
                "scores": [{"domain": d, "score": s} for d, s in shares.items()],
                "coauthors": [authors[o].orcid for o in team if o != a],
                "year": wk.year, "fwci": wk.fwci, "grades": grades,
            })

    domain_scores, expertise_rows = [], []
    for i, author in enumerate(authors):
        papers = papers_by_author.get(i, [])
        profile = Profile(author.name, None, author.email)
        profile.orcid = author.orcid
        for paper in papers:
            profile.upload_paper(paper)
        author.n_works = len(papers)
        author.first_year = profile.first_publication_year
        author.last_year = profile.last_publication_year
        fw = [p["fwci"] for p in papers if p["fwci"] is not None]
        author.mean_fwci = round(sum(fw) / len(fw), 3) if fw else None
        top = profile.get_top_domains(1)
        author.main_domain_id = top[0][0] if top else None
        for d, s in profile.domain_scores.items():
            domain_scores.append(AuthorDomainScore(author=author, domain_id=d, score=round(s, 4)))
        if papers:
            for d, e in profile.calculate_expertise(grader, config).items():
                expertise_rows.append(AuthorExpertise(
                    author=author, domain_id=d, score=e.score, p_t=e.p_t, p_ex=e.p_ex, p_fwci=e.p_fwci,
                    p_team=e.p_team, n_papers=e.n_papers, n_papers_with_fwci=e.n_papers_with_fwci,
                    n_interdisciplinary_papers=e.n_interdisciplinary_papers, n_teams=e.n_teams))
    normalize_expertise(expertise_rows, [config.k1, config.k2, config.k3, config.k4])
    Author.objects.bulk_update(authors, ["n_works", "first_year", "last_year", "mean_fwci", "main_domain"],
                               batch_size=1000)
    AuthorDomainScore.objects.bulk_create(domain_scores, batch_size=5000)
    AuthorExpertise.objects.bulk_create(expertise_rows, batch_size=5000)
    log(f"оценок направлений: {len(domain_scores)}, экспертиз: {len(expertise_rows)}")

    # ---------------------------------------------------------------- близкие авторы
    joint = defaultdict(int)
    for team in work_authors:
        for a, b in combinations(sorted(set(team)), 2):
            joint[(a, b)] += 1
    vectors = {}
    for i in range(len(authors)):
        vec = defaultdict(float)
        for paper in papers_by_author.get(i, []):
            for s in paper["scores"]:
                vec[s["domain"]] += s["score"]
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if len(papers_by_author.get(i, [])) >= 2 and norm:
            vectors[i] = {d: v / norm for d, v in vec.items()}
    by_domain = defaultdict(list)
    for i, vec in vectors.items():
        for d in vec:
            by_domain[d].append(i)
    sims = []
    for i, vec in vectors.items():
        cands = {j for d in vec for j in by_domain[d] if j != i}
        scored = []
        for j in cands:
            other = vectors[j]
            s = sum(v * other.get(d, 0.0) for d, v in vec.items())
            n_joint = joint.get((min(i, j), max(i, j)), 0)
            scored.append((s + 0.02 * min(n_joint, 5), s, j, n_joint))
        for _, s, j, n_joint in sorted(scored, reverse=True)[:12]:
            sims.append(AuthorSimilarity(author=authors[i], other=authors[j], similarity=round(s, 4),
                                         is_coauthor=n_joint > 0, n_joint_works=n_joint))
    AuthorSimilarity.objects.bulk_create(sims, batch_size=5000)
    log(f"связей близости: {len(sims)}")
    return {"authors": len(authors), "works": len(works), "similarities": len(sims)}
