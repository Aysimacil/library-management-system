from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from circulation.models import Loan

from .models import Author, Book, BookCopy, Category


class CatalogIntegrityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = Author.objects.create(name="Deneme Yazarı")
        cls.category = Category.objects.create(name="Deneme Kategorisi")
        cls.book = Book.objects.create(title="Deneme Kitabı")
        cls.book.authors.add(cls.author)
        cls.book.categories.add(cls.category)
        cls.other_book = Book.objects.create(title="Diğer Deneme Kitabı")
        cls.copy = BookCopy.objects.create(book=cls.book, inventory_code="INTEGRITY-01")
        cls.member = get_user_model().objects.create_user("catalog-policy-member")
        cls.admin = get_user_model().objects.create_superuser("catalog-policy-admin")
        cls.staff = get_user_model().objects.create_user("catalog-policy-staff", is_staff=True)

    def loan(self, returned=False):
        now = timezone.now()
        if not returned:
            BookCopy.objects.filter(pk=self.copy.pk).update(status=BookCopy.Status.ON_LOAN)
        return Loan.objects.create(
            member=self.member, copy=self.copy, issued_at=now,
            due_date=timezone.localdate(now), returned_at=now if returned else None,
        )

    def test_copy_without_history_can_change_inventory_in_admin(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("admin:books_bookcopy_change", args=[self.copy.pk]), {
            "book": self.book.pk, "inventory_code": "INTEGRITY-NEW", "shelf_location": "B-01",
        })
        self.assertEqual(response.status_code, 302)
        self.copy.refresh_from_db()
        self.assertEqual((self.copy.inventory_code, self.copy.shelf_location), ("INTEGRITY-NEW", "B-01"))

    def test_active_loan_blocks_inventory_change_via_save(self):
        loan = self.loan()
        self.copy.inventory_code = "INTEGRITY-NEW"
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.copy.save(update_fields=["inventory_code"])
        self.copy.refresh_from_db()
        loan.refresh_from_db()
        self.assertEqual((self.copy.inventory_code, self.copy.status, loan.copy_id), ("INTEGRITY-01", "ON_LOAN", self.copy.pk))
        self.assertIsNone(loan.returned_at)

    def test_returned_loan_blocks_update_and_direct_sql_but_allows_same_code(self):
        loan = self.loan(returned=True)
        copies = BookCopy.objects.filter(pk=self.copy.pk)
        for changes in ({"inventory_code": "INTEGRITY-NEW"}, {"book": self.other_book}):
            with self.subTest(changes=changes), self.assertRaises(IntegrityError), transaction.atomic():
                copies.update(**changes, shelf_location="Unexpected")
        with self.assertRaises(IntegrityError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("UPDATE books_bookcopy SET inventory_code = %s WHERE id = %s", ["INTEGRITY-SQL", self.copy.pk])
        self.assertEqual(copies.update(inventory_code=self.copy.inventory_code, shelf_location="A-10"), 1)
        self.copy.refresh_from_db()
        loan.refresh_from_db()
        self.assertEqual((self.copy.book_id, self.copy.inventory_code, self.copy.shelf_location), (self.book.pk, "INTEGRITY-01", "A-10"))
        self.assertEqual(loan.copy_id, self.copy.pk)
        self.assertIsNotNone(loan.returned_at)

    def test_admin_ignores_identity_fields_for_returned_copy(self):
        self.loan(returned=True)
        self.client.force_login(self.admin)
        url = reverse("admin:books_bookcopy_change", args=[self.copy.pk])
        form = self.client.get(url).context["adminform"].form
        self.assertNotIn("inventory_code", form.fields)
        self.assertNotIn("book", form.fields)
        response = self.client.post(url, {"inventory_code": "INTEGRITY-NEW", "book": self.other_book.pk, "shelf_location": "B-01"})
        self.assertEqual(response.status_code, 302)
        self.copy.refresh_from_db()
        self.assertEqual((self.copy.book_id, self.copy.inventory_code, self.copy.shelf_location), (self.book.pk, "INTEGRITY-01", "B-01"))

    def test_linked_taxonomy_objects_block_instance_and_bulk_delete(self):
        for relation, entry in ((self.book.authors, self.author), (self.book.categories, self.category)):
            with self.subTest(model=type(entry).__name__):
                with self.assertRaises(ProtectedError):
                    entry.delete()
                with self.assertRaises(ProtectedError):
                    type(entry).objects.filter(pk=entry.pk).delete()
                self.assertEqual(list(relation.all()), [entry])

    def test_taxonomy_delete_forms_show_protection_and_unauthorized_posts_are_rejected(self):
        for entry, relation in ((self.author, self.book.authors), (self.category, self.book.categories)):
            model = entry._meta.model_name
            url = reverse(f"admin:books_{model}_delete", args=[entry.pk])
            self.client.force_login(self.staff)
            self.assertEqual(self.client.post(url, {"post": "yes"}).status_code, 403)
            self.client.force_login(self.admin)
            response = self.client.post(url, {"post": "yes"})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["protected"])
            self.assertEqual(list(relation.all()), [entry])
            response = self.client.post(reverse(f"admin:books_{model}_changelist"), {
                "action": "delete_selected", "post": "yes", "_selected_action": [entry.pk],
            })
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["protected"])
            self.assertEqual(list(relation.all()), [entry])

    def test_book_edit_requires_author_and_unlinked_taxonomy_can_be_deleted(self):
        self.client.force_login(self.admin)
        edit = reverse("admin:books_book_change", args=[self.book.pk])
        response = self.client.post(edit, {"title": self.book.title})
        self.assertIn("authors", response.context["adminform"].form.errors)
        self.assertEqual(list(self.book.authors.all()), [self.author])
        replacement = Author.objects.create(name="Yeni Deneme Yazarı")
        response = self.client.post(edit, {"title": self.book.title, "authors": [replacement.pk]})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(list(self.book.authors.all()), [replacement])
        self.assertFalse(self.book.categories.exists())
        for entry in (self.author, self.category):
            model = entry._meta.model_name
            response = self.client.post(reverse(f"admin:books_{model}_delete", args=[entry.pk]), {"post": "yes"})
            self.assertEqual(response.status_code, 302)
            self.assertFalse(type(entry).objects.filter(pk=entry.pk).exists())
