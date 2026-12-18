from django.urls import path

from . import views, explore_views

app_name = "visual"
urlpatterns = [
    path("domains/", explore_views.domain, name="domain"),
    path("reviewers/", explore_views.reviewers, name="reviewers"),
    path("teams/", explore_views.teams, name="teams"),
    path("", views.overview, name="overview"),
    path("authors/", views.author_search, name="author_search"),
    path("authors/<int:author_id>/", views.author_profile, name="author_profile"),
]
