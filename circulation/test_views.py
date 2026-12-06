from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.roles import LIBRARIAN, MEMBER
from books.models import Book, BookCopy
from .models import CheckoutRequest, Fine, Loan
from .services import borrow_book, return_book


class DeskTests(TestCase):
    def setUp(self):
        call_command("sync_library_roles")
        User = get_user_model()
        self.user = User.objects.create_user("reader")
        self.user.groups.add(Group.objects.get(name=MEMBER))
        self.other_user = User.objects.create_user("other_reader")
        self.other_user.groups.add(Group.objects.get(name=MEMBER))
        self.staff = User.objects.create_user("staff", is_staff=True)
        self.staff.groups.add(Group.objects.get(name=LIBRARIAN))
        self.admin = User.objects.create_superuser("manager")
        self.inactive = User.objects.create_user("inactive_user", is_active=False, is_staff=True)
        self.inactive.groups.add(Group.objects.get(name=LIBRARIAN))
        self.inactive.groups.add(Group.objects.get(name=MEMBER))
        self.book = Book.objects.create(title="Kitap")
        self.copy = BookCopy.objects.create(book=self.book, inventory_code="TEST-1")

    def test_request_checkout_and_return_at_staff_desk(self):
        self.client.force_login(self.user)
        url = reverse("circulation:request", args=[self.book.pk])
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(CheckoutRequest.objects.filter(status="PENDING").count(), 1)
        self.assertEqual(self.book.available_copy_count, 1)
        self.client.force_login(self.staff)
        form = {"username": self.user.username, "inventory_code": self.copy.inventory_code}
        self.assertRedirects(self.client.post(reverse("circulation:issue"), form), reverse("circulation:desk"))
        loan = Loan.objects.get()
        self.assertEqual(CheckoutRequest.objects.get().loan_id, loan.pk)
        self.assertEqual(self.book.available_copy_count, 0)
        self.assertContains(self.client.get(reverse("circulation:desk"), {"q": self.user.username}), self.copy.inventory_code)
        self.client.post(reverse("circulation:return", args=[loan.pk]))
        self.assertEqual(self.book.available_copy_count, 1)

    def test_desk_with_unpaid_fine_renders_and_records_payment(self):
        loan = borrow_book(member_id=self.user.pk, copy_id=self.copy.pk)
        loan.due_date = timezone.localdate() - timedelta(days=3)
        loan.save(update_fields=["due_date"])
        return_book(loan_id=loan.pk)
        fine = Fine.objects.get(loan=loan)

        self.client.force_login(self.staff)
        desk_response = self.client.get(reverse("circulation:desk"))
        self.assertEqual(desk_response.status_code, 200)
        pay_url = reverse("circulation:pay", args=[fine.pk])
        self.assertContains(desk_response, pay_url)
        self.assertRedirects(self.client.post(pay_url), reverse("circulation:desk"))
        fine.refresh_from_db()
        self.assertIsNotNone(fine.paid_at)
        self.assertEqual(fine.paid_by_id, self.staff.pk)

    def test_quick_copy_field_reads_the_copy_parameter(self):
        # `request.GET.copy` resolved to QueryDict.copy() in the template.
        self.client.force_login(self.staff)
        desk = reverse("circulation:desk")
        page = self.client.get(desk)
        self.assertNotContains(page, "QueryDict")
        self.assertContains(page, '<input type="text" name="copy" value="" placeholder="Örn: KITAP-001">', html=True)
        page = self.client.get(desk, {"q": self.user.username})
        self.assertNotContains(page, "QueryDict")
        self.assertNotContains(page, "demirbaş koduna ait kopya bulunamadı")
        self.assertContains(page, f"?member={self.user.username}&amp;copy=&amp;q={self.user.username}")
        page = self.client.get(desk, {"copy": self.copy.inventory_code})
        self.assertContains(page, f'value="{self.copy.inventory_code}"')
        self.assertEqual(page.context["selected_copy"], self.copy)
        page = self.client.get(desk, {"copy": "YOK-999"})
        self.assertContains(page, '"YOK-999" demirbaş koduna ait kopya bulunamadı')

    def test_cannot_request_already_borrowed_title_until_returned(self):
        BookCopy.objects.create(book=self.book, inventory_code="TEST-2")
        loan = borrow_book(member_id=self.user.pk, copy_id=self.copy.pk)

        self.client.force_login(self.user)
        req_url = reverse("circulation:request", args=[self.book.pk])
        response = self.client.post(req_url, follow=True)
        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertFalse(CheckoutRequest.objects.filter(member=self.user, book=self.book, status="PENDING").exists())
        self.assertContains(response, "ödünç listenizde")

        return_book(loan_id=loan.pk)
        self.assertRedirects(self.client.post(req_url), reverse("accounts:profile"))
        self.assertTrue(CheckoutRequest.objects.filter(member=self.user, book=self.book, status="PENDING").exists())

    def test_profile_displays_loan_specific_tariff(self):
        loan = borrow_book(member_id=self.user.pk, copy_id=self.copy.pk)
        loan.due_date = timezone.localdate() - timedelta(days=2)
        loan.daily_rate = Decimal("7.50")
        loan.fine_cap = Decimal("150.00")
        loan.save(update_fields=["due_date", "daily_rate", "fine_cap"])

        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "7,50 TL")
        self.assertContains(response, "150,00 TL")

    def test_write_endpoints_role_matrix_and_unchanged_state(self):
        b2 = Book.objects.create(title="Kitap 2")
        c2 = BookCopy.objects.create(book=b2, inventory_code="C-2")
        b3 = Book.objects.create(title="Kitap 3")
        c3 = BookCopy.objects.create(book=b3, inventory_code="C-3")
        active_loan = borrow_book(member_id=self.user.pk, copy_id=self.copy.pk)
        late_loan = borrow_book(member_id=self.other_user.pk, copy_id=c2.pk)
        late_loan.due_date = timezone.localdate() - timedelta(days=2)
        late_loan.save(update_fields=["due_date"])
        return_book(loan_id=late_loan.pk)
        fine = Fine.objects.get(loan=late_loan)
        pending_req = CheckoutRequest.objects.create(member=self.user, book=b2, status="PENDING")

        endpoints = [
            ("issue", reverse("circulation:issue"), {"username": self.user.username, "inventory_code": c3.inventory_code}),
            ("return", reverse("circulation:return", args=[active_loan.pk]), {}),
            ("renew", reverse("circulation:renew", args=[active_loan.pk]), {}),
            ("member-renew", reverse("circulation:member-renew", args=[active_loan.pk]), {}),
            ("pay", reverse("circulation:pay", args=[fine.pk]), {}),
            ("request", reverse("circulation:request", args=[b3.pk]), {}),
            ("cancel", reverse("circulation:cancel", args=[pending_req.pk]), {}),
        ]

        for actor in [None, self.inactive]:
            self.client.logout()
            if actor is not None:
                self.client.force_login(actor)
            for _, url, data in endpoints:
                res = self.client.post(url, data)
                self.assertEqual(res.status_code, 302)
                self.assertIn(reverse("accounts:login"), res["Location"])
            self.assertEqual(Loan.objects.filter(returned_at__isnull=True).count(), 1)
            active_loan.refresh_from_db()
            self.assertEqual(active_loan.renewal_count, 0)
            fine.refresh_from_db()
            self.assertIsNone(fine.paid_at)
            pending_req.refresh_from_db()
            self.assertEqual(pending_req.status, "PENDING")

        self.client.force_login(self.user)
        for name in ["issue", "return", "renew", "pay"]:
            url = dict((n, u) for n, u, _ in endpoints)[name]
            data = dict((n, d) for n, _, d in endpoints)[name]
            self.assertEqual(self.client.post(url, data).status_code, 403)
        self.assertEqual(Loan.objects.filter(returned_at__isnull=True).count(), 1)
        fine.refresh_from_db()
        self.assertIsNone(fine.paid_at)
        self.assertRedirects(self.client.post(reverse("circulation:request", args=[b3.pk])), reverse("accounts:profile"))
        self.assertRedirects(self.client.post(reverse("circulation:cancel", args=[pending_req.pk])), reverse("accounts:profile"))
        self.assertRedirects(self.client.post(reverse("circulation:member-renew", args=[active_loan.pk])), reverse("accounts:profile"))

        for idx, actor in enumerate([self.staff, self.admin], start=4):
            bx = Book.objects.create(title=f"Kitap {idx}")
            cx = BookCopy.objects.create(book=bx, inventory_code=f"C-{idx}")
            fx_loan = borrow_book(member_id=self.user.pk, copy_id=cx.pk)
            fx_loan.due_date = timezone.localdate() - timedelta(days=1)
            fx_loan.save(update_fields=["due_date"])
            return_book(loan_id=fx_loan.pk)
            fx = Fine.objects.get(loan=fx_loan)
            by = Book.objects.create(title=f"Kitap {idx}b")
            cy = BookCopy.objects.create(book=by, inventory_code=f"C-{idx}b")

            self.client.force_login(actor)
            self.assertEqual(self.client.post(reverse("circulation:request", args=[by.pk])).status_code, 403)
            self.assertEqual(self.client.post(reverse("circulation:member-renew", args=[active_loan.pk])).status_code, 404)
            self.assertEqual(self.client.post(reverse("circulation:cancel", args=[pending_req.pk])).status_code, 404)
            self.assertRedirects(self.client.post(reverse("circulation:pay", args=[fx.pk])), reverse("circulation:desk"))
            self.assertRedirects(
                self.client.post(reverse("circulation:issue"), {"username": self.user.username, "inventory_code": cy.inventory_code}),
                reverse("circulation:desk"),
            )
            new_loan = Loan.objects.get(copy=cy, returned_at__isnull=True)
            self.assertRedirects(self.client.post(reverse("circulation:renew", args=[new_loan.pk])), reverse("circulation:desk"))
            self.assertRedirects(self.client.post(reverse("circulation:return", args=[new_loan.pk])), reverse("circulation:desk"))

    def test_cross_member_cancel_and_renew_rejected(self):
        other_book = Book.objects.create(title="Ba?ka Kitap")
        loan = borrow_book(member_id=self.user.pk, copy_id=self.copy.pk)
        req = CheckoutRequest.objects.create(member=self.user, book=other_book, status="PENDING")
        original_due = loan.due_date

        self.client.force_login(self.other_user)
        self.assertEqual(self.client.post(reverse("circulation:cancel", args=[req.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("circulation:member-renew", args=[loan.pk])).status_code, 404)
        req.refresh_from_db()
        loan.refresh_from_db()
        self.assertEqual(req.status, "PENDING")
        self.assertEqual(loan.renewal_count, 0)
        self.assertEqual(loan.due_date, original_due)

    def test_csrf_and_invalid_metadata(self):
        b2 = Book.objects.create(title="CSRF Kitab?")
        c2 = BookCopy.objects.create(book=b2, inventory_code="CSRF-COPY")
        loan = borrow_book(member_id=self.user.pk, copy_id=self.copy.pk)
        loan.due_date = timezone.localdate() - timedelta(days=1)
        loan.save(update_fields=["due_date"])
        return_book(loan_id=loan.pk)
        fine = Fine.objects.get(loan=loan)
        active_loan = borrow_book(member_id=self.other_user.pk, copy_id=c2.pk)
        req = CheckoutRequest.objects.create(member=self.other_user, book=self.book, status="PENDING")

        staff_client = Client(enforce_csrf_checks=True)
        staff_client.force_login(self.staff)
        for url, data in [
            (reverse("circulation:issue"), {"username": self.other_user.username, "inventory_code": self.copy.inventory_code}),
            (reverse("circulation:return", args=[active_loan.pk]), {}),
            (reverse("circulation:renew", args=[active_loan.pk]), {}),
            (reverse("circulation:pay", args=[fine.pk]), {}),
        ]:
            self.assertEqual(staff_client.post(url, data).status_code, 403)

        member_client = Client(enforce_csrf_checks=True)
        member_client.force_login(self.other_user)
        for url in [
            reverse("circulation:member-renew", args=[active_loan.pk]),
            reverse("circulation:request", args=[self.book.pk]),
            reverse("circulation:cancel", args=[req.pk]),
        ]:
            self.assertEqual(member_client.post(url, {}).status_code, 403)

        active_loan.refresh_from_db()
        self.assertIsNone(active_loan.returned_at)
        self.assertEqual(active_loan.renewal_count, 0)
        fine.refresh_from_db()
        self.assertIsNone(fine.paid_at)
        req.refresh_from_db()
        self.assertEqual(req.status, "PENDING")

        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.post(reverse("circulation:issue"), {"username": "invalid", "inventory_code": "missing"}).status_code,
            400,
        )
        self.assertEqual(Loan.objects.filter(returned_at__isnull=True).count(), 1)
