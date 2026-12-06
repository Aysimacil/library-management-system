from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from .services import RecommendationUnavailable


class GeminiSmokeTests(TestCase):
    @override_settings(LLM_API_KEY="")
    @patch("recommendations.management.commands.smoke_gemini.ai_recommend")
    def test_missing_key_skips_without_request(self, provider):
        output = StringIO()
        call_command("smoke_gemini", live=True, stdout=output)
        self.assertIn("SKIPPED", output.getvalue())
        provider.assert_not_called()

    @override_settings(LLM_API_KEY="unit-test-secret")
    @patch("recommendations.management.commands.smoke_gemini.ai_recommend")
    def test_key_alone_is_not_opt_in(self, provider):
        output = StringIO()
        call_command("smoke_gemini", stdout=output)
        self.assertIn("SKIPPED", output.getvalue())
        provider.assert_not_called()

    @override_settings(LLM_API_KEY="unit-test-secret")
    @patch("recommendations.management.commands.smoke_gemini.ai_recommend")
    def test_opt_in_uses_active_account_and_rejects_empty_or_failed_result(self, provider):
        user = get_user_model().objects.create_user("smoke")
        provider.return_value = []
        with self.assertRaises(CommandError):
            call_command("smoke_gemini", live=True, user_id=user.pk)
        provider.side_effect = RecommendationUnavailable("sensitive provider detail")
        with self.assertRaisesMessage(CommandError, "Live check failed"):
            call_command("smoke_gemini", live=True, user_id=user.pk)
        provider.side_effect = None
        provider.return_value = [(object(), "result")]
        output = StringIO()
        call_command("smoke_gemini", live=True, user_id=user.pk, stdout=output)
        self.assertIn("LIVE VERIFIED", output.getvalue())
        self.assertNotIn("unit-test-secret", output.getvalue())


TEST_KEY = "unit-test-only-key-0123456789"


@override_settings(LLM_PROVIDER="gemini", LLM_MODEL="test-model", LLM_API_KEY=TEST_KEY)
class EvaluationCommandTests(TestCase):
    def test_without_live_no_call(self):
        output = StringIO()
        with patch("recommendations.services.fetch_suggestions") as provider:
            call_command("evaluate_recommendations", user_id=1, output="unused.json", stdout=output)
        self.assertIn("SKIPPED", output.getvalue())
        provider.assert_not_called()

    def test_records_rank_errors_and_out_of_catalog_ids(self):
        import json
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from books.models import Book

        call_command("seed_llm_catalog", stdout=StringIO())
        user = get_user_model().objects.create_user("evaluator")

        def fake(candidates, preferences=None):
            ids = [row["id"] for row in candidates]
            if len(fake.calls) == 1:
                fake.calls.append(1)
                raise RecommendationUnavailable("timeout")
            fake.calls.append(1)
            return [{"id": 999999, "summary": "uydurma"}] + [{"id": pk, "summary": "Konuya uygun."} for pk in ids[:3]]
        fake.calls = []

        with TemporaryDirectory() as directory, patch("recommendations.services.fetch_suggestions", side_effect=fake), \
                patch("recommendations.services.reserve_call"):
            target = Path(directory) / "eval.json"
            output = StringIO()
            call_command("evaluate_recommendations", live=True, user_id=user.pk, output=str(target), delay=0, stdout=output)
            data = json.loads(target.read_text(encoding="utf-8"))
        records = data["records"]
        self.assertEqual(len(records), 11)
        self.assertEqual(records[1]["error"], "timeout")
        self.assertEqual(records[0]["rank"], 1)
        self.assertEqual(records[0]["out_of_catalog_ids"], 1)
        self.assertNotIn("uydurma", json.dumps([r["results"] for r in records], ensure_ascii=False))
        control = records[-1]
        self.assertEqual(control["no"], "K")
        poem = Book.objects.get(title="Rüzgârın Dili")
        self.assertFalse(poem.description)
        self.assertTrue(all(row["reason"] == "" for row in control["results"] if row["title"] == poem.title))
        self.assertEqual(data["summary"]["errors"], 1)
        self.assertNotIn(TEST_KEY, output.getvalue() + json.dumps(data))
