from django.contrib import admin

from .models import Author, AuthorExpertise, Domain, Work


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    list_display = ("name", "orcid", "n_works", "mean_fwci", "main_domain", "is_synthetic")
    search_fields = ("name", "orcid")


@admin.register(Work)
class WorkAdmin(admin.ModelAdmin):
    list_display = ("title", "year", "work_type", "fwci", "is_interdisciplinary")
    list_filter = ("year", "work_type", "is_interdisciplinary")
    search_fields = ("title", "doi")


@admin.register(AuthorExpertise)
class AuthorExpertiseAdmin(admin.ModelAdmin):
    list_display = ("author", "domain", "score_norm", "p_t", "p_ex", "p_fwci", "p_team", "n_papers")
    list_filter = ("domain",)


admin.site.register(Domain)
