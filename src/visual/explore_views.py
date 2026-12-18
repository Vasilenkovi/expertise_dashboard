from django.shortcuts import render
from processor import explore
from processor.services import search_authors


def domain(request):
    selected = explore.selected_domain(request.GET.get("domain"))
    data = explore.detail(selected) if selected else {}
    return render(request, "visual/domain.html", dict(options=explore.directions(), selected=selected, **data))


def reviewers(request):
    selected = explore.selected_domain(request.GET.get("domain"))
    return render(request, "visual/reviewers.html", {
        "options": explore.directions(), "selected": selected,
        "experts": explore.ranking(selected)[:50] if selected else [],
    })


def teams(request):
    query = request.GET.get("q", "").strip()
    kind = request.GET.get("kind", "all")
    author_id = request.GET.get("author", "")
    author, members = explore.collective(author_id, kind) if author_id.isdecimal() and len(author_id)<19 else (None, [])
    graph = [{"name": a.name, "id": a.pk, "joint": n, "similarity": score} for a, n, score in members[:40]]
    return render(request, "visual/teams.html", {
        "author": author, "members": members, "graph": graph, "kind": kind, "term": query,
        "candidates": search_authors(query) if not author else [],
    })
