"""Модель данных дашборда (Postgres). Заполняется Profile Builder'ом; до его подключения —
генератором синтетических данных (manage.py generate_synthetic).

Поля профиля повторяют profile_builder/src/researcher_profile/Profile.py:
  Author ↔ Profile (orcid, affiliation, first/last_publication_year),
  AuthorDomainScore ↔ Profile.domain_scores,
  AuthorExpertise ↔ DomainExpertise (E_f и компоненты P_t, P_ex, P_FWCI, P_team),
  AuthorSimilarity — близкие авторы (реальные и потенциальные соавторы); позже — Neo4j.
"""
from django.db import models


class Domain(models.Model):
    """Узел таксономии OECD FOS: уровень 1 (код «2») или 2 (код «2.05»)."""
    code = models.CharField(primary_key=True, max_length=16)
    label = models.CharField(max_length=200)
    label_en = models.CharField(max_length=200, blank=True)
    level = models.PositiveSmallIntegerField()
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="children")

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} {self.label}"


class Author(models.Model):
    orcid = models.CharField(max_length=19, unique=True, null=True, blank=True)
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    affiliation = models.CharField(max_length=300, blank=True)
    first_year = models.PositiveSmallIntegerField(null=True, blank=True)
    last_year = models.PositiveSmallIntegerField(null=True, blank=True)
    n_works = models.PositiveIntegerField(default=0)
    mean_fwci = models.FloatField(null=True, blank=True)
    main_domain = models.ForeignKey(Domain, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    is_synthetic = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Work(models.Model):
    class Type(models.TextChoices):
        ARTICLE = "article", "Статья"
        CONFERENCE = "conference", "Доклад"
        REVIEW = "review", "Обзор"
        BOOK_CHAPTER = "book_chapter", "Глава книги"

    title = models.CharField(max_length=500)
    abstract = models.TextField(blank=True)
    year = models.PositiveSmallIntegerField(db_index=True)
    venue = models.CharField(max_length=300, blank=True)
    doi = models.CharField(max_length=200, blank=True)
    work_type = models.CharField(max_length=20, choices=Type.choices, default=Type.ARTICLE, db_index=True)
    fwci = models.FloatField(null=True, blank=True)
    cited_by_count = models.PositiveIntegerField(default=0)
    is_interdisciplinary = models.BooleanField(default=False)
    is_synthetic = models.BooleanField(default=False)

    class Meta:
        ordering = ["-year", "title"]

    def __str__(self):
        return self.title


class Authorship(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="authorships")
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="authorships")
    position = models.PositiveSmallIntegerField(default=0)
    is_tpu = models.BooleanField(default=True)
    is_corresponding = models.BooleanField(default=False)

    class Meta:
        unique_together = [("work", "author")]
        ordering = ["position"]


class WorkDomain(models.Model):
    """Оценка работы по направлению (уровень 2): доля терминов (term_share), ранг."""
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="domains")
    domain = models.ForeignKey(Domain, on_delete=models.CASCADE, related_name="work_links")
    share = models.FloatField()
    rank = models.PositiveSmallIntegerField(default=1)

    class Meta:
        unique_together = [("work", "domain")]
        ordering = ["rank"]


class AuthorDomainScore(models.Model):
    """Profile.domain_scores: суммарный вес направления по всем работам автора."""
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="domain_scores")
    domain = models.ForeignKey(Domain, on_delete=models.CASCADE, related_name="+")
    score = models.FloatField()

    class Meta:
        unique_together = [("author", "domain")]
        ordering = ["-score"]


class AuthorExpertise(models.Model):
    """DomainExpertise из Profile.calculate_expertise для top-n направлений автора.

    score — E_f как в Profile.py (без нормировки); score_norm — взвешенное среднее перцентилей
    компонент среди авторов организации в этом направлении (0..1, 0,5 — медиана) для радара.
    """
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="expertise")
    domain = models.ForeignKey(Domain, on_delete=models.CASCADE, related_name="expertise")
    score = models.FloatField()
    score_norm = models.FloatField(default=0)
    p_t = models.FloatField()
    p_ex = models.FloatField()
    p_fwci = models.FloatField()
    p_team = models.FloatField()
    n_papers = models.PositiveIntegerField(default=0)
    n_papers_with_fwci = models.PositiveIntegerField(default=0)
    n_interdisciplinary_papers = models.PositiveIntegerField(default=0)
    n_teams = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("author", "domain")]
        ordering = ["-score_norm"]


class AuthorSimilarity(models.Model):
    """Тематическая близость профилей (косинус domain_scores) и факт соавторства."""
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="similar")
    other = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="+")
    similarity = models.FloatField()
    is_coauthor = models.BooleanField(default=False)
    n_joint_works = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = [("author", "other")]
        ordering = ["-similarity"]
