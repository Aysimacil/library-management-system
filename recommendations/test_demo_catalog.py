from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings

from books.management.commands.seed_llm_catalog import BOOKS
from books.models import Author, Book, BookCopy
from .services import CONTACT, candidate_books


class DemoCatalogTests(TestCase):
    def seed(self):
        call_command("seed_llm_catalog", stdout=StringIO())

    def test_repeated_run_keeps_staff_edits_and_adds_nothing(self):
        self.seed()
        first = Book.objects.get(title=BOOKS[0][0])
        first.title, first.description = "Personel başlığı", "Personel düzenlemesi"
        first.save()
        copy = BookCopy.objects.get(inventory_code="DEMO-LLM-02")
        copy.inventory_code = "RAF-002"
        copy.save()
        self.seed()
        self.assertEqual((Book.objects.count(), BookCopy.objects.count()), (len(BOOKS), len(BOOKS)))
        first.refresh_from_db()
        self.assertEqual((first.title, first.description), ("Personel başlığı", "Personel düzenlemesi"))
        self.assertTrue(BookCopy.objects.filter(inventory_code="RAF-002").exists())
        self.assertEqual(Author.objects.count(), len({row[1] for row in BOOKS}))

    def test_code_collision_rolls_back_everything(self):
        # Aynı başlık da olsa demo dışı kayıt demo sayılmaz.
        for title in ("Başka kitap", BOOKS[4][0]):
            with self.subTest(title=title):
                other = Book.objects.create(title=title)
                BookCopy.objects.create(book=other, inventory_code="DEMO-LLM-05")
                with self.assertRaises(CommandError):
                    self.seed()
                self.assertEqual(list(Book.objects.all()), [other])
                self.assertEqual(Author.objects.count(), 0)
                other.copies.all().delete()
                other.delete()

    def test_real_author_with_same_name_is_untouched(self):
        real = Author.objects.create(name=BOOKS[0][1], biography="Gerçek kişi")
        self.seed()
        real.refresh_from_db()
        self.assertEqual(real.biography, "Gerçek kişi")
        self.assertFalse(real.books.exists())
        demo = Book.objects.get(title=BOOKS[0][0]).authors.get()
        self.assertNotEqual(demo.pk, real.pk)
        self.assertEqual(demo.name, real.name)

    @override_settings(PRODUCTION=True)
    def test_production_is_refused(self):
        with self.assertRaises(CommandError):
            self.seed()
        self.assertFalse(Book.objects.exists())

    def test_topics_find_expected_candidates(self):
        self.seed()
        for query, title in [
            ("astronomi", "Gece Göğüne Giriş"), ("yapay zekâ", "Makine Öğrenmesine Merhaba"),
            ("polisiye", "Saat Kulesi Cinayeti"), ("tarih romanı", "Surların Ardında"),
            ("bilim", "İklim Defteri"), ("iklim", "İklim Defteri"),
        ]:
            with self.subTest(query=query):
                books, _ = candidate_books(query)
                self.assertIn(title, [book.title for book in books])
                self.assertLessEqual(len(books), 10)

    def test_no_row_is_dropped_by_the_contact_filter(self):
        for row in BOOKS:
            self.assertIsNone(CONTACT.search(str(row)), row[0])
