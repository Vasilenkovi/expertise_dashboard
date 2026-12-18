from django.test import TestCase
from django.urls import reverse

from processor.models import Author
from processor.synthetic import generate


class PagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        generate(n_authors=40, n_works=200, seed=5, log=lambda m: None)

    def test_overview(self):
        r = self.client.get(reverse("visual:overview"), {"from": 2015, "type": "article"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Обзор организации")
        self.assertContains(r, 'id="overview-data"')

    def test_profile_and_search(self):
        a = Author.objects.order_by("-n_works").first()
        r = self.client.get(reverse("visual:author_profile", args=[a.id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, a.name)
        self.assertContains(r, "Радар компетенций")
        r = self.client.get(reverse("visual:author_search"), {"q": a.name.split()[0]})
        self.assertContains(r, reverse("visual:author_profile", args=[a.id]))

    def test_profile_404(self):
        self.assertEqual(self.client.get(reverse("visual:author_profile", args=[10 ** 9])).status_code, 404)

    def test_map_with_both_taxonomy_levels(self):
        from processor.demo_subfields import populate_subfields
        from processor.models import AuthorExpertise, WorkDomain
        populate_subfields(2026)
        for level in (2, 3):
            expert = AuthorExpertise.objects.filter(domain__level=level, n_papers__gt=0).order_by("-score").first()
            self.assertIsNotNone(expert)
            domain = expert.domain
            detail = self.client.get(reverse("visual:domain"), {"domain": domain.pk})
            self.assertContains(detail, domain.label)
            self.assertEqual(sum(row["n"] for row in detail.context["years"]), WorkDomain.objects.filter(domain=domain).count())
            self.assertContains(detail, reverse("visual:teams"))
            reviewers = self.client.get(reverse("visual:reviewers"), {"domain": domain.pk})
            self.assertEqual(reviewers.context["experts"][0].score, expert.score)
        self.assertEqual(self.client.get(reverse("visual:domain"), {"domain":"invalid"}).status_code, 404)
        self.assertEqual(self.client.get(reverse("visual:overview")).context["data"]["kpi"]["works"], 200)

    def test_team_filters(self):
        author = Author.objects.order_by("-n_works").first()
        for kind in ("actual", "potential"):
            response = self.client.get(reverse("visual:teams"), {"author":author.pk, "kind":kind})
            self.assertContains(response, author.name)
            for other, n, score in response.context["members"]:
                self.assertNotEqual(other.pk, author.pk)
                self.assertEqual(n > 0, kind == "actual")
