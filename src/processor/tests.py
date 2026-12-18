from collections import Counter

from django.test import TestCase

from . import services
from .models import Author, AuthorExpertise, AuthorSimilarity, Authorship, Work, WorkDomain
from .synthetic import _orcid, generate


class SyntheticDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        generate(n_authors=80, n_works=400, seed=7, log=lambda m: None)

    def test_sizes_and_links(self):
        self.assertEqual(Author.objects.count(), 80)
        self.assertEqual(Work.objects.count(), 400)
        self.assertFalse(Work.objects.filter(authorships__isnull=True).exists())
        # у каждой работы доли направлений в сумме 1, ранг 1 — наибольшая доля
        for w in Work.objects.prefetch_related("domains")[:50]:
            shares = [d.share for d in w.domains.all()]
            self.assertAlmostEqual(sum(shares), 1, places=2)
            self.assertEqual(shares[0], max(shares))
            self.assertEqual(w.is_interdisciplinary, max(shares) <= 0.5)

    def test_author_aggregates_match_authorships(self):
        for a in Author.objects.all()[:20]:
            self.assertEqual(a.n_works, Authorship.objects.filter(author=a).count())

    def test_expertise_from_profile_builder(self):
        self.assertTrue(AuthorExpertise.objects.exists())
        for e in AuthorExpertise.objects.all()[:100]:
            self.assertTrue(0 <= e.score_norm <= 1)
            # E_f = 0.25 * (P_t + P_ex + P_FWCI + P_team) — формула Profile.py с k по умолчанию
            self.assertAlmostEqual(e.score, 0.25 * (e.p_t + e.p_ex + e.p_fwci + e.p_team), places=6)
        per_author = Counter(AuthorExpertise.objects.values_list("author_id", flat=True))
        self.assertLessEqual(max(per_author.values()), 6)          # top_n = 6 (радар)

    def test_similarity_flags_coauthors(self):
        link = AuthorSimilarity.objects.filter(is_coauthor=True).first()
        self.assertIsNotNone(link)
        joint = Work.objects.filter(authorships__author=link.author).filter(authorships__author=link.other).count()
        self.assertEqual(joint, link.n_joint_works)

    def test_orcid_checksum(self):
        import random
        orcid = _orcid(random.Random(1)).replace("-", "")
        total = 0
        for ch in orcid[:-1]:
            total = (total + int(ch)) * 2
        check = (12 - total % 11) % 11
        self.assertEqual(orcid[-1], "X" if check == 10 else str(check))
        self.assertTrue(orcid.startswith("0009"))

    def test_regeneration_replaces_synthetic_data(self):
        generate(n_authors=30, n_works=100, seed=8, log=lambda m: None)
        self.assertEqual(Author.objects.count(), 30)
        self.assertEqual(WorkDomain.objects.filter(work__isnull=True).count(), 0)

    def test_flush_refuses_real_data(self):
        Author.objects.create(name="Реальный автор", is_synthetic=False)
        with self.assertRaises(RuntimeError):
            generate(n_authors=10, n_works=20, seed=9, log=lambda m: None)


class ServicesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        generate(n_authors=60, n_works=300, seed=3, log=lambda m: None)

    def test_overview_totals(self):
        d = services.overview()
        self.assertEqual(d["kpi"]["works"], 300)
        roots = [v for v, p in zip(d["treemap"]["values"], d["treemap"]["parents"]) if p == ""]
        self.assertEqual(sum(roots), 300)                          # каждая работа — в одном направлении
        self.assertEqual(sum(sum(s["values"]) for s in d["dynamics"]["series"]), 300)
        self.assertTrue(0 <= d["lorenz"]["gini"] < 1)

    def test_overview_filters(self):
        d = services.overview(year_from=2020, year_to=2022, work_type="article")
        self.assertEqual(d["kpi"]["works"], Work.objects.filter(year__range=(2020, 2022), work_type="article").count())

    def test_profile(self):
        a = Author.objects.order_by("-n_works").first()
        d = services.author_profile(a.id)
        self.assertEqual(len(d["works"]), a.n_works)
        self.assertLessEqual(len(d["radar"]), 6)
        self.assertEqual(sum(sum(s["values"]) for s in d["activity"]["series"]), a.n_works)
        self.assertTrue(d["neighbours"]["nodes"][0]["ego"])

    def test_profile_missing(self):
        with self.assertRaises(services.AuthorNotFound):
            services.author_profile(10 ** 9)
