"""Страницы дашборда. Данные — только из processor.services (Visual не обращается к моделям)."""
from django.http import Http404
from django.shortcuts import render

from processor import services


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def overview(request):
    """«Обзор организации» (главная): KPI, treemap, динамика, объём × качество, концентрация."""
    year_from, year_to = _int(request.GET.get("from")), _int(request.GET.get("to"))
    work_type = request.GET.get("type") or None
    data = services.overview(year_from, year_to, work_type)
    return render(request, "visual/overview.html", {
        "data": data, "filters": {"from": year_from, "to": year_to, "type": work_type or ""},
        "years": list(range(data["year_bounds"][0] or 2000, (data["year_bounds"][1] or 2000) + 1)),
    })


def author_search(request):
    query = request.GET.get("q", "").strip()
    return render(request, "visual/author_search.html",
                  {"query": query, "results": services.search_authors(query, limit=50)})


def author_profile(request, author_id):
    """«Профиль сотрудника»: шапка, активность, темы, радар компетенций, близкие авторы, работы."""
    try:
        data = services.author_profile(author_id)
    except services.AuthorNotFound:
        raise Http404("Автор не найден")
    return render(request, "visual/profile.html", {"data": data})
