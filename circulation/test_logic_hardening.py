from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.roles import LIBRARIAN, MEMBER
from books.models import Book, BookCopy, Category
from .models import CheckoutRequest, Fine, Loan
from .services import borrow_book, calculate_fine, pay_fine, renew_loan, return_book

ISTANBUL = ZoneInfo("Europe/Istanbul")


class CirculationLogicHardeningTests(TestCase):
    def setUp(self):
        call_command("sync_library_roles")
        User = get_user_model()
        self.member = User.objects.create_user("okur_a")
        self.member.groups.add(Group.objects.get(name=MEMBER))
        self.other = User.objects.create_user("okur_b")
        self.other.groups.add(Group.objects.get(name=MEMBER))
        self.staff = User.objects.create_user("gorevli_a", is_staff=True)
        self.staff.groups.add(Group.objects.get(name=LIBRARIAN))

        self.books = [Book.objects.create(title=f"Kitap {i}") for i in range(1, 5)]
        self.copies = [
            BookCopy.objects.create(book=book, inventory_code=f"DEMO-{i:02d}")
            for i, book in enumerate(self.books, start=1)
        ]

    def test_member_return_notification_flow_and_desk_visibility(self):
        loan = borrow_book(member_id=self.member.pk, copy_id=self.copies[0].pk)

        # Another member cannot trigger return notification for someone else's loan.
        self.client.force_login(self.other)
        res = self.client.post(reverse("circulation:request-return", args=[loan.pk]))
        self.assertEqual(res.status_code, 404)

        # Owner notifies desk of return.
        self.client.force_login(self.member)
        res = self.client.post(reverse("circulation:request-return", args=[loan.pk]), follow=True)
        self.assertRedirects(res, reverse("accounts:profile"))
        loan.refresh_from_db()
        self.assertIsNotNone(loan.return_requested_at)
        self.assertContains(res, "İade bildirildi")

        # Librarian sees the return notification on desk.
        self.client.force_login(self.staff)
        desk = self.client.get(reverse("circulation:desk"))
        self.assertEqual(desk.context["return_requests_count"], 1)
        self.assertContains(desk, "İade bildirildi")

    @override_settings(LIBRARY_CLOSED_DATES=["2026-11-02"])
    def test_calculate_fine_protects_closed_due_date(self):
        with patch("django.utils.timezone.now", return_value=datetime(2026, 10, 19, 10, 0, tzinfo=ISTANBUL)):
            loan = borrow_book(member_id=self.member.pk, copy_id=self.copies[0].pk)
        # Force a due_date that later became a closed holiday.
        loan.due_date = date(2026, 11, 2)
        loan.save(update_fields=["due_date"])
        # Since 2026-11-02 is closed, 2026-11-03 is the first open day (0 fine).
        self.assertEqual(calculate_fine(loan, date(2026, 11, 3)), Decimal("0.00"))
        self.assertEqual(calculate_fine(loan, date(2026, 11, 4)), Decimal("5.00"))

    def test_pending_request_cap_enforced_including_active_loans(self):
        self.client.force_login(self.member)
        for book in self.books[:3]:
            self.client.post(reverse("circulation:request", args=[book.pk]))
        self.assertEqual(CheckoutRequest.objects.filter(member=self.member, status="PENDING").count(), 3)

        # 4th distinct book is rejected because active + pending == 3.
        res = self.client.post(reverse("circulation:request", args=[self.books[3].pk]), follow=True)
        self.assertContains(res, "en fazla 3")
        self.assertEqual(CheckoutRequest.objects.filter(member=self.member, status="PENDING").count(), 3)

        # Re-posting an already-pending book stays idempotent (no error, still 3).
        res_dup = self.client.post(reverse("circulation:request", args=[self.books[0].pk]), follow=True)
        self.assertNotContains(res_dup, "en fazla 3")
        self.assertEqual(CheckoutRequest.objects.filter(member=self.member, status="PENDING").count(), 3)

    def test_renewal_blocked_when_other_member_waiting_and_no_available_copy(self):
        loan = borrow_book(member_id=self.member.pk, copy_id=self.copies[0].pk)
        CheckoutRequest.objects.create(member=self.other, book=self.books[0], status=CheckoutRequest.Status.PENDING)

        with self.assertRaisesMessage(ValidationError, "bekleyen başka bir üye"):
            renew_loan(loan_id=loan.pk)

        # Once a second copy becomes available, renewal succeeds.
        BookCopy.objects.create(book=self.books[0], inventory_code="DEMO-01-B")
        renewed = renew_loan(loan_id=loan.pk)
        self.assertEqual(renewed.renewal_count, 1)

    def test_staff_cannot_self_approve_own_fine_payment(self):
        self.staff.groups.add(Group.objects.get(name=MEMBER))
        loan = borrow_book(member_id=self.staff.pk, copy_id=self.copies[0].pk)
        loan.due_date = timezone.localdate() - timedelta(days=2)
        loan.save(update_fields=["due_date"])
        return_book(loan_id=loan.pk)
        fine = Fine.objects.get(loan=loan)

        with self.assertRaisesMessage(ValidationError, "Kendi cezanız"):
            pay_fine(fine_id=fine.pk, actor=self.staff)
        fine.refresh_from_db()
        self.assertIsNone(fine.paid_at)

    def test_case_insensitive_inventory_code_lookup_and_checkout(self):
        self.client.force_login(self.staff)
        desk = self.client.get(reverse("circulation:desk"), {"copy": "demo-01"})
        self.assertEqual(desk.context["selected_copy"], self.copies[0])

        res = self.client.post(
            reverse("circulation:issue"),
            {"username": self.member.username, "inventory_code": "  demo-01  "},
        )
        self.assertRedirects(res, reverse("circulation:desk"))
        self.assertTrue(Loan.objects.filter(member=self.member, copy=self.copies[0], returned_at__isnull=True).exists())

    def test_related_books_deduplicated_across_shared_categories(self):
        c1 = Category.objects.create(name="Bilim")
        c2 = Category.objects.create(name="Astronomi")
        b1, b2 = self.books[0], self.books[1]
        b1.categories.add(c1, c2)
        b2.categories.add(c1, c2)

        res = self.client.get(reverse("books:detail", args=[b1.pk]))
        related_pks = [b.pk for b in res.context["related_books"]]
        self.assertEqual(related_pks, [b2.pk])

    def test_overdue_loan_hides_broken_renew_button_on_desk_and_shows_estimated_fine_on_profile(self):
        loan = borrow_book(member_id=self.member.pk, copy_id=self.copies[0].pk)
        loan.due_date = timezone.localdate() - timedelta(days=3)
        loan.save(update_fields=["due_date"])

        self.client.force_login(self.staff)
        desk = self.client.get(reverse("circulation:desk"), {"copy": self.copies[0].inventory_code})
        self.assertNotContains(desk, reverse("circulation:renew", args=[loan.pk]))

        self.client.force_login(self.member)
        profile = self.client.get(reverse("accounts:profile"))
        self.assertEqual(profile.context["estimated_debt"], Decimal("15.00"))
        self.assertContains(profile, "15,00 TL tahmini gecikme")

        # Book detail page hides request button while account is blocked.
        detail = self.client.get(reverse("books:detail", args=[self.books[1].pk]))
        self.assertNotContains(detail, reverse("circulation:request", args=[self.books[1].pk]))
        self.assertContains(detail, "yeni ödünç talebi oluşturulamaz")
