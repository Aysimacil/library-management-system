import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from books.models import Book, BookCopy
from .models import UsageWindow
from .services import CATALOG, AI, RecommendationUnavailable, ai_recommend, candidate_books, recommend, reserve_call


TEST_KEY = "unit-test-only-key-0123456789"


def gemini_reply(rows, finish="STOP"):
    return json.dumps({"candidates": [{"finishReason": finish, "content": {"parts": [{"text": json.dumps(rows)}]}}]}).encode()


@override_settings(LLM_PROVIDER="gemini", LLM_MODEL="test-model", LLM_API_KEY=TEST_KEY)
class RecommendationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("private_reader")
        self.book = Book.objects.create(title="Gökyüzü", description="Yıldızlar ve astronomi")
        BookCopy.objects.create(book=self.book, inventory_code="K-1")

    @patch("recommendations.services.http.client.HTTPSConnection")
    def test_only_catalog_payload_and_existing_candidates(self, connection):
        excluded = Book.objects.create(title="Yemek")
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"candidates": [{"content": {"parts": [
            {"text": json.dumps([{"id": excluded.pk, "summary": "uydurma"},
                                 {"id": self.book.pk, "summary": "Astronomi"}])}
        ]}}]}).encode()
        self.client.force_login(self.user)
        page = self.client.post(reverse("recommendations:index"), {"query": "astronomi gizli-tercih"})
        self.assertContains(page, "Gökyüzü")
        self.assertContains(page, "Yapay zekâ önerisi")
        self.assertNotContains(page, "uydurma")
        connection.assert_called_once_with("generativelanguage.googleapis.com", timeout=10)
        sent = connection.return_value.request.call_args.args[2]
        self.assertNotIn(self.user.username, sent)
        self.assertNotIn("gizli-tercih", sent)
        config = json.loads(sent)["generationConfig"]
        self.assertEqual(config["responseSchema"]["items"]["required"], ["id", "summary"])
        self.assertEqual(config["responseSchema"]["maxItems"], 3)

    @patch("recommendations.services.fetch_suggestions")
    def test_contact_and_length_rejected_before_external_call(self, provider):
        for term in ("okur@example.org", "0500 000 00 00", "x" * 501):
            with self.assertRaises(ValidationError):
                recommend(self.user, term)
        provider.assert_not_called()

    @patch("recommendations.services.http.client.HTTPSConnection")
    def test_missing_or_malformed_key_falls_back_without_request(self, conn):
        self.client.force_login(self.user)
        for key in ("", "\x16", "short-key"):
            with self.subTest(key=key), override_settings(LLM_API_KEY=key):
                page = self.client.post(reverse("recommendations:index"), {"query": "astronomi"})
                self.assertContains(page, "Gökyüzü")
                self.assertContains(page, "Katalog eşleşmesi")
                self.assertContains(page, "yapılandırılmamış")
                self.assertNotContains(page, '<span class="tag">Yapay zekâ önerisi</span>', html=False)
        conn.assert_not_called()
        self.assertFalse(UsageWindow.objects.exists())
        self.assertEqual(self.client.get(reverse("books:list")).status_code, 200)

    @patch("recommendations.services.http.client.HTTPSConnection")
    def test_each_provider_failure_has_its_own_reason_and_falls_back(self, conn):
        response = conn.return_value.getresponse.return_value
        cases = [
            ("timeout", None, None, TimeoutError(TEST_KEY)),
            ("unavailable", None, None, ConnectionResetError(TEST_KEY)),
            ("key", 400, {"error": {"status": "INVALID_ARGUMENT", "details": [{"reason": "API_KEY_INVALID"}]}}, None),
            ("key", 403, {"error": {"status": "PERMISSION_DENIED"}}, None),
            ("quota", 429, {"error": {"status": "RESOURCE_EXHAUSTED"}}, None),
            ("config", 404, {"error": {"status": "NOT_FOUND"}}, None),
            ("unavailable", 503, {"error": {"status": "UNAVAILABLE"}}, None),
            ("bad_response", 200, {}, None),
            ("bad_response", 200, b"not json", None),
        ]
        for reason, status, body, error in cases:
            with self.subTest(reason=reason, status=status):
                UsageWindow.objects.all().delete()
                conn.return_value.request.side_effect = error
                response.status = status
                response.read.return_value = body if isinstance(body, bytes) else json.dumps(body).encode()
                with self.assertRaises(RecommendationUnavailable) as raised:
                    ai_recommend(self.user, "astronomi")
                self.assertEqual(raised.exception.reason, reason)
                self.assertNotIn(TEST_KEY, str(raised.exception))
                with self.assertLogs("library.recommendations", "WARNING") as logs:
                    result = recommend(self.user, "astronomi")
                self.assertEqual((result.source, result.reason), (CATALOG, reason))
                self.assertEqual([book for book, _ in result.items], [self.book])
                self.assertIn("katalog aramasıyla", result.notice)
                self.assertEqual(logs.records[0].reason, reason)
                self.assertNotIn(TEST_KEY, "".join(logs.output))

    @patch("recommendations.services.http.client.HTTPSConnection")
    def test_cut_or_unusable_answers_are_bad_responses(self, conn):
        response = conn.return_value.getresponse.return_value
        response.status = 200
        for body in (gemini_reply([{"id": self.book.pk, "summary": "Ya"}], finish="MAX_TOKENS"),
                     gemini_reply([{"id": 999999, "summary": "uydurma"}]),
                     gemini_reply({"id": self.book.pk})):
            with self.subTest(body=body[:60]):
                UsageWindow.objects.all().delete()
                response.read.return_value = body
                result = recommend(self.user, "astronomi")
                self.assertEqual((result.source, result.reason), (CATALOG, "bad_response"))

    @patch("recommendations.services.fetch_suggestions")
    def test_local_quota_falls_back_to_catalog(self, provider):
        UsageWindow.objects.create(scope="all", window=timezone.localdate().isoformat(), used=100)
        result = recommend(self.user, "astronomi")
        self.assertEqual((result.source, result.reason), (CATALOG, "local_quota"))
        provider.assert_not_called()

    @patch("recommendations.services.fetch_suggestions")
    def test_fallback_keeps_local_ranking_and_shows_at_most_three(self, provider):
        provider.side_effect = RecommendationUnavailable("timeout")
        for i in range(4):
            Book.objects.create(title=f"Astronomi {i}")
        result = recommend(self.user, "astronomi")
        self.assertEqual([b.title for b, _ in result.items], ["Astronomi 0", "Astronomi 1", "Astronomi 2"])
        self.client.force_login(self.user)
        page = self.client.post(reverse("recommendations:index"), {"query": "astronomi"})
        self.assertContains(page, "Katalog eşleşmesi")
        self.assertContains(page, "zamanında yanıt vermedi")
        self.assertNotContains(page, "Neden uygun")

    def test_minute_day_and_global_quota(self):
        for _ in range(5):
            reserve_call(self.user.pk)
        with self.assertRaises(RecommendationUnavailable):
            reserve_call(self.user.pk)
        self.assertEqual(UsageWindow.objects.get(scope="all").used, 5)
        UsageWindow.objects.filter(scope__endswith=":day").update(used=20)
        UsageWindow.objects.filter(scope__endswith=":minute").update(used=0)
        with self.assertRaises(RecommendationUnavailable):
            reserve_call(self.user.pk)
        UsageWindow.objects.filter(scope="all").update(used=100, window=timezone.localdate().isoformat())
        with self.assertRaises(RecommendationUnavailable):
            reserve_call(self.user.pk)

    def test_anonymous_user_redirected(self):
        self.assertEqual(self.client.get(reverse("recommendations:index")).status_code, 302)

    @patch("recommendations.services.fetch_suggestions")
    def test_safe_topics_and_preferences_guide_provider(self, provider):
        from books.models import Category
        topic = Category.objects.create(name="Astronomi")
        self.book.categories.add(topic)
        provider.return_value = [{"id": self.book.pk, "summary": "Yıldızları tanımak için uygun."}]
        results = recommend(self.user, "Bana ASTRONOMİ hakkında bir kitap öner gizliözelbilgi",
                            category=topic, available_only=True, reading_level="introductory")
        self.assertEqual(results.source, AI)
        self.assertEqual(results.items[0][0].pk, self.book.pk)
        preferences = provider.call_args.kwargs["preferences"]
        self.assertEqual(preferences["reading_level"], "introductory")
        self.assertIn("Astronomi", preferences["catalog_topics"])
        self.assertNotIn("gizliözelbilgi", json.dumps(provider.call_args.args))
        self.assertNotIn("gizliözelbilgi", json.dumps(preferences))
        self.assertEqual(preferences["category"], topic.name)

    def test_ranking_exclusions_and_stock_happen_before_provider(self):
        from books.models import Category
        target = Book.objects.create(title="Astronomi rehberi")
        excluded = Category.objects.create(name="Ders kitabı")
        target.categories.add(excluded)
        candidates, _ = candidate_books("astronomi")
        self.assertEqual(candidates[0].pk, target.pk)
        candidates, _ = candidate_books("astronomi", excluded_category=excluded, available_only=True)
        self.assertEqual([b.pk for b in candidates], [self.book.pk])

    @patch("recommendations.services.fetch_suggestions")
    def test_unknown_query_and_invalid_filter_do_not_spend_quota(self, provider):
        self.assertEqual(recommend(self.user, "olmayanbirbaşlık").items, [])
        self.assertFalse(UsageWindow.objects.exists())
        provider.assert_not_called()
        self.client.force_login(self.user)
        page = self.client.post(reverse("recommendations:index"), {"query": "astronomi", "category": "999999"})
        self.assertTrue(page.context["form"].errors)

    def test_included_category_does_not_hide_other_categories_from_scoring(self):
        # #15/#20: one book in two categories, filtered by one, searched by the other.
        from books.models import Category
        science, city = Category.objects.create(name="Bilim"), Category.objects.create(name="Şehir Kültürü")
        book = Book.objects.create(title="İzmir Öyküleri")
        book.categories.add(science, city)
        self.assertIn(book, candidate_books("bilim")[0])
        self.assertEqual(candidate_books("bilim", category=city)[0], [book])
        self.assertEqual(candidate_books("şehir", category=science)[0], [book])

    def test_turkish_suffixes_match_the_same_books(self):
        from recommendations.services import query_terms
        robot = Book.objects.create(title="Son Robotun Günlüğü", description="Uyanan robot bilinci sorgular.")
        cats = Book.objects.create(title="Denizci Kedi", description="Gemideki kedinin maceraları.")
        for query in ("robot", "robotlar", "Robotlarla ilgili", "ROBOTLARIN"):
            self.assertEqual(candidate_books(query)[0], [robot], query)
        self.assertEqual(candidate_books("kediler")[0], candidate_books("kedi")[0])
        self.assertIn(cats, candidate_books("kediler")[0])
        # Short words are not cut below four letters, and stopwords stay out after stemming.
        self.assertEqual(query_terms("kedi ağ kitapları"), ["kedi", "ağ"])
        self.assertEqual(query_terms("tarihi romanlar"), ["tarih", "roman"])

    @patch("recommendations.services.fetch_suggestions")
    def test_catalog_topics_include_inflected_catalog_words(self, provider):
        Book.objects.create(title="Son Robotun Günlüğü", description="Uyanan robot bilinci sorgular.")
        provider.return_value = []
        with self.assertRaises(RecommendationUnavailable):
            ai_recommend(self.user, "robotlar")
        topics = provider.call_args.kwargs["preferences"]["catalog_topics"]
        self.assertIn("Robotun", topics)
        self.assertIn("robot", topics)

    @patch("recommendations.services.fetch_suggestions")
    def test_gemini_picks_are_shown_in_local_ranking_order(self, provider):
        best = Book.objects.create(title="Astronomi Atlası", description="Astronomi")
        provider.return_value = [{"id": self.book.pk, "summary": "İkinci"}, {"id": best.pk, "summary": "Birinci"}]
        result = recommend(self.user, "astronomi")
        self.assertEqual(result.source, AI)
        self.assertEqual([book.pk for book, _ in result.items], [best.pk, self.book.pk])
        self.assertEqual([text for _, text in result.items], ["Birinci", "İkinci"])
