"""#18: Demo kataloğunda 10 Türkçe sorguyla canlı öneri kalitesi ölçümü.

Her sorgu gerçek ai_recommend() yolundan geçer (kota, şema, kimlik doğrulaması dahil).
Ham sağlayıcı yanıtı yalnız katalog dışı kimlikleri saymak için kaydedilir.
Çıktıda anahtar, kullanıcı adı veya serbest metin dışı kişisel veri bulunmaz.
"""
import difflib
import json
import time
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from recommendations import services

# Sorgular ve beklenen kitaplar #15'teki yerel değerlendirmeyle aynıdır; son satır kontrol sorgusudur.
QUERIES = [
    ("Astronomiye başlamak istiyorum", "Gece Göğüne Giriş"),
    ("Süpernova ve yıldız evrimi", "Yıldızların Ömrü"),
    ("Python öğrenmek istiyorum", "Python ile İlk Adım"),
    ("Veri yapıları ve algoritmalar", "Veri Yapıları Atölyesi"),
    ("Yapay zekâ öğrenmek istiyorum", "Makine Öğrenmesine Merhaba"),
    ("Şifreleme ve ağ güvenliği", "Güvenli Ağlar"),
    ("Tarih romanı okumak istiyorum", "Surların Ardında"),
    ("Polisiye cinayet romanı", "Saat Kulesi Cinayeti"),
    ("İklim değişikliği", "İklim Defteri"),
    ("Çocuklar için matematik", "Sayılar Ormanı"),
]
CONTROL = ("Şiir", "Rüzgârın Dili")  # açıklaması bilerek boş: gerekçe boş kalmalı


def copy_ratio(reason, description):
    if not reason or not description:
        return 0.0
    return round(difflib.SequenceMatcher(None, reason.casefold(), description.casefold()).ratio(), 2)


class Command(BaseCommand):
    help = "Canlı Gemini ile 10 sorguluk öneri değerlendirmesi (#18). --live olmadan çağrı yapmaz."

    def add_arguments(self, parser):
        parser.add_argument("--live", action="store_true", help="Gerçek sağlayıcı çağrılarına izin ver.")
        parser.add_argument("--user-id", type=int, required=True)
        parser.add_argument("--output", required=True, help="Sonuçların yazılacağı JSON dosyası.")
        parser.add_argument("--delay", type=float, default=13.0, help="Dakikalık 5 çağrı kotası için bekleme (sn).")

    def handle(self, *args, **options):
        if not options["live"]:
            self.stdout.write("SKIPPED: canlı değerlendirme için --live verin.")
            return
        try:
            services.check_configuration()
        except services.RecommendationUnavailable as exc:
            raise CommandError(f"Yapılandırma hatası (reason: {exc.reason}).") from None
        user = get_user_model().objects.filter(pk=options["user_id"], is_active=True).first()
        if user is None:
            raise CommandError("Etkin hesap bulunamadı.")

        raw_rows = []
        original = services.fetch_suggestions

        def recording(candidates, preferences=None):
            ids = [c["id"] for c in candidates]
            try:
                rows = original(candidates, preferences=preferences)
            except services.RecommendationUnavailable as exc:
                raw_rows.append((ids, [], exc.reason))
                raise
            raw_rows.append((ids, rows, None))
            return rows

        services.fetch_suggestions = recording
        records = []
        try:
            for index, (query, expected) in enumerate(QUERIES + [CONTROL], start=1):
                if index > 1:
                    time.sleep(options["delay"])
                raw_rows.clear()
                local, _ = services.candidate_books(query)
                record = {
                    "no": index if index <= len(QUERIES) else "K", "query": query, "expected": expected,
                    "local_candidates": [b.title for b in local],
                }
                start = time.monotonic()
                try:
                    results = services.ai_recommend(user, query)
                    record["error"] = None
                except services.RecommendationUnavailable as exc:
                    results, record["error"] = [], exc.reason
                record["seconds"] = round(time.monotonic() - start, 2)
                allowed, rows, provider_error = raw_rows[0] if raw_rows else ([], [], None)
                # None: sağlayıcı yanıtı alındı (boş liste olabilir); değer: yanıt bu türde reddedildi.
                record["provider_error"] = provider_error
                raw_ids = [r.get("id") for r in rows if isinstance(r, dict)]
                record["raw_ids"] = len(raw_ids)
                record["out_of_catalog_ids"] = sum(1 for pk in raw_ids if pk not in allowed)
                titles = [book.title for book, _ in results]
                record["rank"] = titles.index(expected) + 1 if expected in titles else None
                record["results"] = [{
                    "title": book.title, "reason": reason,
                    "has_description": bool(book.description),
                    "copy_ratio": copy_ratio(reason, book.description),
                } for book, reason in results]
                records.append(record)
                status = record["error"] or (f"sıra {record['rank']}" if record["rank"] else "beklenen yok")
                self.stdout.write(f"{record['no']:>2}. {query}: {status}, {record['seconds']} sn")
                for row in record["results"]:
                    self.stdout.write(f"    - {row['title']}: {row['reason'] or '(gerekçe yok)'}")
        finally:
            services.fetch_suggestions = original

        main = [r for r in records if r["no"] != "K"]
        summary = {
            "date": timezone.localtime().isoformat(timespec="seconds"), "model": settings.LLM_MODEL,
            "queries": len(main), "expected_first": sum(r["rank"] == 1 for r in main),
            "expected_in_results": sum(r["rank"] is not None for r in main),
            "errors": sum(r["error"] is not None for r in main),
            "out_of_catalog_ids": sum(r["out_of_catalog_ids"] for r in records),
        }
        path = Path(options["output"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"summary": summary, "records": records}, ensure_ascii=False, indent=2), encoding="utf-8")
        self.stdout.write(
            f"ÖZET: {summary['expected_first']}/{summary['queries']} ilk sırada, "
            f"{summary['expected_in_results']}/{summary['queries']} sonuçlarda, {summary['errors']} hata, "
            f"{summary['out_of_catalog_ids']} katalog dışı kimlik. Kayıt: {path}"
        )
