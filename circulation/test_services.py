from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from decimal import Decimal
from queue import Queue
from threading import Barrier
from time import monotonic, sleep
from unittest import skipUnless
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, close_old_connections, connection, connections, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.roles import MEMBER
from books.models import Book, BookCopy
from .models import CheckoutRequest, DEFAULT_DAILY_FINE_RATE, DEFAULT_FINE_CAP, Fine, Loan
from .services import borrow_book, calculate_fine, open_day, pay_fine, renew_loan, return_book

ISTANBUL = ZoneInfo("Europe/Istanbul")


def member(name):
    user = get_user_model().objects.create_user(username=name)
    user.groups.add(Group.objects.get_or_create(name=MEMBER)[0])
    return user


class LoanTests(TestCase):
    def setUp(self):
        self.member = member("okur")
        books = [Book.objects.create(title=f"Örnek kitap {i + 1}") for i in range(4)]
        self.book = books[0]
        self.copies = [BookCopy.objects.create(book=book, inventory_code=str(i)) for i, book in enumerate(books)]

    def issue(self, index=0):
        return borrow_book(member_id=self.member.pk, copy_id=self.copies[index].pk)

    def test_stock_and_repeated_return(self):
        other_copy = BookCopy.objects.create(book=self.book, inventory_code="SECOND-EXAMPLE")
        self.assertEqual(self.book.available_copy_count, 2)
        with patch("django.utils.timezone.now", return_value=datetime(2026, 10, 19, 10, 0, tzinfo=ISTANBUL)):
            loan = self.issue()
            with self.assertRaisesMessage(ValidationError, "Bu kopya zaten ödünçte."):
                self.issue()
        self.assertEqual(self.book.available_copy_count, 1)
        self.assertEqual(loan.due_date, date(2026, 11, 2))
        with patch("django.utils.timezone.now", return_value=datetime(2026, 10, 25, 10, 0, tzinfo=ISTANBUL)):
            before = return_book(loan_id=loan.pk)
            after = return_book(loan_id=loan.pk)
            self.assertEqual(before.returned_at, after.returned_at)
            self.assertEqual(self.book.available_copy_count, 2)
            reissued = borrow_book(member_id=self.member.pk, copy_id=other_copy.pk)
        self.assertEqual(self.book.available_copy_count, 1)
        self.assertEqual(self.member.loans.get(returned_at__isnull=True).pk, reissued.pk)
        self.assertFalse(Fine.objects.exists())

    @override_settings(LIBRARY_CLOSED_DATES=["2026-11-09", "2026-11-10"])
    def test_calendar_istanbul_midnight_and_renewal(self):
        with patch("django.utils.timezone.now", return_value=datetime(2026, 10, 19, 23, 30, tzinfo=ISTANBUL)):
            loan = self.issue()
        self.assertEqual(loan.due_date, date(2026, 11, 2))

        with patch("django.utils.timezone.now", return_value=datetime(2026, 10, 20, 0, 30, tzinfo=ISTANBUL)):
            midnight_loan = self.issue(1)
        self.assertEqual(midnight_loan.due_date, date(2026, 11, 3))

        self.assertEqual(open_day(date(2026, 11, 7)), date(2026, 11, 11))

        with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 2, 23, 45, tzinfo=ISTANBUL)):
            renewed = renew_loan(loan_id=loan.pk)
        self.assertEqual(renewed.previous_due_date, date(2026, 11, 2))
        self.assertEqual(renewed.due_date, date(2026, 11, 11))

        with self.assertRaises(ValidationError):
            renew_loan(loan_id=loan.pk)

    def test_limit_and_missing_copy(self):
        for index in range(3):
            self.issue(index)
        with self.assertRaises(ValidationError):
            self.issue(3)
        with self.assertRaises(BookCopy.DoesNotExist):
            borrow_book(member_id=self.member.pk, copy_id=999999)

    def test_fine_boundaries_total_cap_renewal_blocks_and_repeated_payment(self):
        with patch("django.utils.timezone.now", return_value=datetime(2026, 10, 19, 10, 0, tzinfo=ISTANBUL)):
            loan = self.issue()
            other_loan = self.issue(1)
        self.assertEqual(loan.due_date, date(2026, 11, 2))

        for check_date, expected in [
            (date(2026, 11, 2), Decimal("0.00")),
            (date(2026, 11, 3), Decimal("5.00")),
            (date(2026, 11, 5), Decimal("15.00")),
            (date(2026, 11, 21), Decimal("95.00")),
            (date(2026, 11, 22), Decimal("100.00")),
            (date(2026, 11, 27), Decimal("100.00")),
        ]:
            self.assertEqual(calculate_fine(loan, check_date), expected)

        with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 4, 12, 0, tzinfo=ISTANBUL)):
            with self.assertRaises(ValidationError):
                self.issue(2)
            with self.assertRaises(ValidationError):
                renew_loan(loan_id=loan.pk)
            return_book(loan_id=loan.pk)
            return_book(loan_id=loan.pk)

        fine = Fine.objects.get(loan=loan)
        self.assertEqual(fine.amount, Decimal("10.00"))

        with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 1, 12, 0, tzinfo=ISTANBUL)):
            with self.assertRaises(ValidationError):
                renew_loan(loan_id=other_loan.pk)
            return_book(loan_id=other_loan.pk)

        staff_one = get_user_model().objects.create_superuser(username="supervisor_1")
        staff_two = get_user_model().objects.create_superuser(username="supervisor_2")
        with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 5, 9, 0, tzinfo=ISTANBUL)):
            paid = pay_fine(fine_id=fine.pk, actor=staff_one)
        with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 5, 10, 0, tzinfo=ISTANBUL)):
            repeated = pay_fine(fine_id=fine.pk, actor=staff_two)
        self.assertEqual(repeated.paid_at, paid.paid_at)
        self.assertEqual(repeated.paid_by_id, staff_one.pk)

        with patch("django.utils.timezone.now", return_value=datetime(2026, 10, 19, 10, 0, tzinfo=ISTANBUL)):
            loans = [self.issue(0), self.issue(1), self.issue(2)]
        with patch("django.utils.timezone.now", return_value=datetime(2026, 11, 27, 12, 0, tzinfo=ISTANBUL)):
            for item in loans:
                return_book(loan_id=item.pk)
        unpaid_total = sum(Fine.objects.filter(loan__member=self.member, paid_at__isnull=True).values_list("amount", flat=True))
        self.assertEqual(unpaid_total, Decimal("300.00"))

    def test_existing_loan_preserves_tariff_if_policy_changes(self):
        loan = self.issue()
        self.assertEqual((loan.daily_rate, loan.fine_cap), (DEFAULT_DAILY_FINE_RATE, DEFAULT_FINE_CAP))
        with patch("circulation.models.DEFAULT_DAILY_FINE_RATE", Decimal("12.00")), patch("circulation.models.DEFAULT_FINE_CAP", Decimal("250.00")):
            loan.refresh_from_db()
            self.assertEqual(loan.daily_rate, Decimal("5.00"))
            self.assertEqual(loan.fine_cap, Decimal("100.00"))
            self.assertEqual(calculate_fine(loan, loan.due_date + timedelta(days=25)), Decimal("100.00"))

    def test_rollback_if_copy_write_fails(self):
        with patch.object(BookCopy, "save", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.issue()
        self.assertEqual(Loan.objects.count(), 0)
        self.assertEqual(self.book.available_copy_count, 1)

    def test_history_protected_after_return(self):
        loan = self.issue()
        return_book(loan_id=loan.pk)
        copy = self.copies[0]
        with self.assertRaises(ProtectedError):
            copy.delete()
        other = Book.objects.create(title="Ba?ka")
        with self.assertRaises(IntegrityError), transaction.atomic():
            BookCopy.objects.filter(pk=copy.pk).update(book=other)
        self.assertIn("book", site._registry[BookCopy].get_readonly_fields(None, copy))

    def test_inactive_or_non_member_cannot_borrow(self):
        inactive_member = member("pasif-okur")
        inactive_member.is_active = False
        inactive_member.save(update_fields=["is_active"])
        with self.assertRaises(ValidationError):
            borrow_book(member_id=inactive_member.pk, copy_id=self.copies[0].pk)
        non_member = get_user_model().objects.create_user(username="rolsuz-kullanici")
        with self.assertRaises(ValidationError):
            borrow_book(member_id=non_member.pk, copy_id=self.copies[0].pk)

    def test_unauthorized_user_cannot_pay_fine_and_returned_loan_cannot_renew(self):
        loan = self.issue()
        loan.due_date = timezone.localdate() - timedelta(days=3)
        loan.save(update_fields=["due_date"])
        return_book(loan_id=loan.pk)
        with self.assertRaises(ValidationError):
            renew_loan(loan_id=loan.pk)
        fine = Fine.objects.get(loan=loan)
        with self.assertRaises(PermissionDenied):
            pay_fine(fine_id=fine.pk, actor=self.member)


@skipUnless(connection.vendor == "postgresql", "Requires PostgreSQL row-level locks")
class ConcurrentLoanTests(TransactionTestCase):
    def setUp(self):
        self.book = Book.objects.create(title="E?zamanl? katalog")
        self.copy = BookCopy.objects.create(book=self.book, inventory_code="TEST-1")
        self.a = member("okur-a")
        self.b = member("okur-b")

    def race(self, jobs):
        barrier = Barrier(len(jobs), timeout=10)

        def attempt(job):
            close_old_connections()
            try:
                barrier.wait()
                job()
                return "ok"
            except ValidationError:
                return "denied"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            return list(pool.map(attempt, jobs))

    def test_double_issue(self):
        results = self.race([
            lambda: borrow_book(member_id=self.a.pk, copy_id=self.copy.pk),
            lambda: borrow_book(member_id=self.b.pk, copy_id=self.copy.pk),
        ])
        self.assertCountEqual(results, ["ok", "denied"])
        self.assertEqual(Loan.objects.filter(returned_at__isnull=True).count(), 1)
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, BookCopy.Status.ON_LOAN)

    def test_same_member_cannot_borrow_two_copies_of_one_book(self):
        second_copy = BookCopy.objects.create(book=self.book, inventory_code="TEST-2")
        request = CheckoutRequest.objects.create(member=self.a, book=self.book)
        self.assertEqual(self.book.available_copy_count, 2)
        second_backend = Queue()

        def attempt_second_issue():
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_backend_pid()")
                    second_backend.put(cursor.fetchone()[0])
                borrow_book(member_id=self.a.pk, copy_id=second_copy.pk)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                loan = borrow_book(member_id=self.a.pk, copy_id=self.copy.pk)
                pending = pool.submit(attempt_second_issue)
                pid = second_backend.get(timeout=10)
                # Commit the first loan only after the second transaction is blocked.
                deadline = monotonic() + 10
                with connection.cursor() as cursor:
                    while monotonic() < deadline:
                        cursor.execute("SELECT pg_backend_pid() = ANY(pg_blocking_pids(%s))", [pid])
                        if cursor.fetchone()[0]:
                            break
                        sleep(0.01)
                    else:
                        self.fail("The second checkout did not wait for the first transaction.")
            with self.assertRaisesMessage(ValidationError, "Üyenin bu kitap için aktif bir ödüncü var."):
                pending.result(timeout=10)

        self.assertEqual(Loan.objects.filter(member=self.a, copy__book=self.book, returned_at__isnull=True).count(), 1)
        self.assertEqual(Loan.objects.count(), 1)
        self.assertEqual(self.book.available_copy_count, 1)
        second_copy.refresh_from_db()
        self.assertEqual(second_copy.status, BookCopy.Status.AVAILABLE)
        self.assertEqual(loan.copy.status, BookCopy.Status.ON_LOAN)
        request.refresh_from_db()
        self.assertEqual((request.status, request.loan_id), (CheckoutRequest.Status.FULFILLED, loan.pk))

    def test_member_limit_across_different_books(self):
        copies = [self.copy]
        for i in range(3):
            book = Book.objects.create(title=f"Eşzamanlı limit kitabı {i + 1}")
            copies.append(BookCopy.objects.create(book=book, inventory_code=f"LIMIT-{i + 1}"))
        for copy in copies[:2]:
            borrow_book(member_id=self.a.pk, copy_id=copy.pk)
        results = self.race([lambda c=c: borrow_book(member_id=self.a.pk, copy_id=c.pk) for c in copies[2:]])
        self.assertCountEqual(results, ["ok", "denied"])
        self.assertEqual(Loan.objects.filter(member=self.a, returned_at=None).count(), 3)

    def test_stale_admin_shelf_update_and_issue(self):
        class ShelfForm:
            changed_data = ["shelf_location"]

        self.copy.shelf_location = "R-7"

        def save_metadata():
            with transaction.atomic():
                site._registry[BookCopy].save_model(None, self.copy, ShelfForm(), True)

        self.assertEqual(self.race([
            save_metadata,
            lambda: borrow_book(member_id=self.a.pk, copy_id=self.copy.pk),
        ]), ["ok", "ok"])
        self.copy.refresh_from_db()
        self.assertEqual((self.copy.status, self.copy.shelf_location), (BookCopy.Status.ON_LOAN, "R-7"))
