"""Uçtan uca dolaşım akışları (#19).

Her adım bir kullanıcının izleyeceği yoldan, gerçek giriş ve form gönderimleriyle ilerler.
Tarih `timezone.now` ile sabitlenir; her zaman sıçramasında oturum yeniden açılır.
"""
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.roles import LIBRARIAN, MEMBER
from books.models import Book, BookCopy
from .models import CheckoutRequest, Fine, Loan

ISTANBUL = ZoneInfo("Europe/Istanbul")
PASSWORD = "Kutuphane-Deneme-2026!"


@contextmanager
def on(day):
    with patch("django.utils.timezone.now", return_value=datetime.combine(day, datetime.min.time(), ISTANBUL) + timedelta(hours=10)):
        yield


@override_settings(LIBRARY_CLOSED_DATES=[])
class CirculationJourneyTests(TestCase):
    def setUp(self):
        call_command("sync_library_roles")
        self.staff = get_user_model().objects.create_user("gorevli", password=PASSWORD, is_staff=True)
        self.staff.groups.add(Group.objects.get(name=LIBRARIAN))
        self.book = Book.objects.create(title="Uçtan Uca Kitabı", description="Deneme")
        self.copy = BookCopy.objects.create(book=self.book, inventory_code="E2E-1")
        self.member_client, self.staff_client = Client(), Client()

    def login(self, client, username):
        client.logout()
        response = client.post(reverse("accounts:login"), {"username": username, "password": PASSWORD})
        self.assertEqual(response.status_code, 302, f"{username} giriş yapamadı")

    def sign_up(self, username):
        response = self.member_client.post(reverse("accounts:signup"), {
            "username": username, "password1": PASSWORD, "password2": PASSWORD,
        })
        self.assertRedirects(response, reverse("accounts:profile"))
        member = get_user_model().objects.get(username=username)
        self.assertTrue(member.groups.filter(name=MEMBER).exists())
        return member

    def request_and_issue(self, member):
        detail = self.member_client.get(reverse("books:detail", args=[self.book.pk]))
        self.assertContains(detail, reverse("circulation:request", args=[self.book.pk]))
        self.assertRedirects(self.member_client.post(reverse("circulation:request", args=[self.book.pk])),
                             reverse("accounts:profile"))
        self.assertContains(self.member_client.get(reverse("accounts:profile")), self.book.title)

        self.login(self.staff_client, self.staff.username)
        desk = self.staff_client.get(reverse("circulation:desk"))
        self.assertContains(desk, member.username)
        self.assertEqual(desk.context["overview"]["pending"], 1)
        response = self.staff_client.post(reverse("circulation:issue"),
                                          {"username": member.username, "inventory_code": self.copy.inventory_code})
        self.assertRedirects(response, reverse("circulation:desk"))
        loan = Loan.objects.get(member=member)
        self.assertEqual(CheckoutRequest.objects.get(member=member).status, CheckoutRequest.Status.FULFILLED)
        self.copy.refresh_from_db()
        self.assertEqual(self.copy.status, BookCopy.Status.ON_LOAN)
        return loan

    def test_signup_request_issue_renew_return(self):
        with on(date(2026, 10, 19)):  # Pazartesi
            member = self.sign_up("yeni_okur")
            loan = self.request_and_issue(member)
            self.assertEqual(loan.due_date, date(2026, 11, 2))
            self.assertEqual(self.book.available_copy_count, 0)

        with on(date(2026, 10, 30)):
            self.login(self.member_client, member.username)
            profile = self.member_client.get(reverse("accounts:profile"))
            renew_url = reverse("circulation:member-renew", args=[loan.pk])
            self.assertContains(profile, renew_url)
            self.assertRedirects(self.member_client.post(renew_url), reverse("accounts:profile"))
            loan.refresh_from_db()
            self.assertEqual((loan.due_date, loan.renewal_count), (date(2026, 11, 9), 1))
            # İkinci uzatma reddedilir ve vade değişmez.
            self.member_client.post(renew_url)
            loan.refresh_from_db()
            self.assertEqual((loan.due_date, loan.renewal_count), (date(2026, 11, 9), 1))
            self.assertNotContains(self.member_client.get(reverse("accounts:profile")), renew_url)

        with on(date(2026, 11, 6)):
            self.login(self.staff_client, self.staff.username)
            self.assertRedirects(self.staff_client.post(reverse("circulation:return", args=[loan.pk])),
                                 reverse("circulation:desk"), fetch_redirect_response=False)
            loan.refresh_from_db()
            self.assertIsNotNone(loan.returned_at)
            self.assertEqual(self.book.available_copy_count, 1)
            self.assertFalse(Fine.objects.exists())
            self.login(self.member_client, member.username)
            profile = self.member_client.get(reverse("accounts:profile"))
            self.assertEqual(profile.context["active_count"], 0)
            self.assertEqual([old.pk for old in profile.context["history"]], [loan.pk])

    def test_overdue_fine_blocks_member_until_payment(self):
        with on(date(2026, 10, 19)):
            member = self.sign_up("geciken_okur")
            loan = self.request_and_issue(member)

        with on(date(2026, 11, 12)):  # vade 2 Kasım, 10 gün gecikme
            self.login(self.staff_client, self.staff.username)
            desk = self.staff_client.get(reverse("circulation:desk"), {"overdue": "1"})
            self.assertEqual([row.pk for row in desk.context["loans"]], [loan.pk])
            self.assertContains(desk, '<span class="tag overdue">Gecikmiş</span>', html=True)
            # #19 P2: kutu işaretli kalır ve hızlı demirbaş formu filtreyi taşır.
            self.assertContains(desk, '<input type="checkbox" name="overdue" value="1" checked>', html=True)
            self.assertContains(desk, '<input type="hidden" name="overdue" value="1">', html=True)

            self.login(self.member_client, member.username)
            profile = self.member_client.get(reverse("accounts:profile"))
            self.assertContains(profile, "50,00 TL")
            self.assertContains(profile, "Hesabında gecikmiş kitap bulunduğu için")
            self.assertNotContains(profile, "ceza (0 TL)")

            self.staff_client.post(reverse("circulation:return", args=[loan.pk]))
            fine = Fine.objects.get(loan=loan)
            self.assertEqual(fine.amount, Decimal("50.00"))

            # Ödenmemiş ceza varken yeni talep kabul edilmez.
            self.member_client.post(reverse("circulation:request", args=[self.book.pk]))
            self.assertFalse(CheckoutRequest.objects.filter(member=member, status="PENDING").exists())
            profile = self.member_client.get(reverse("accounts:profile"))
            self.assertEqual(profile.context["debt"], Decimal("50.00"))
            self.assertContains(profile, "Hesabında 50,00 TL ödenmemiş ceza bulunduğu için")

            desk = self.staff_client.get(reverse("circulation:desk"))
            pay_url = reverse("circulation:pay", args=[fine.pk])
            self.assertContains(desk, pay_url)
            self.assertRedirects(self.staff_client.post(pay_url), reverse("circulation:desk"))
            fine.refresh_from_db()
            self.assertEqual(fine.paid_by_id, self.staff.pk)

            self.assertEqual(self.member_client.get(reverse("accounts:profile")).context["debt"], 0)
            self.member_client.post(reverse("circulation:request", args=[self.book.pk]))
            self.assertTrue(CheckoutRequest.objects.filter(member=member, status="PENDING").exists())
