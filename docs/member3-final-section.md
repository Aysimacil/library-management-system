# CEN317 final raporu için Üye 3 bölümleri

Taslak tarihi: 7 Aralık 2026. Bu belge [Issue #16](https://github.com/Aysimacil/library-management-system/issues/16) kapsamında `accounts` ve `circulation` modüllerinin final raporu metinlerini, doğrulama kanıtlarını ve katkı paragrafını içerir.

Şablon: CEN317 Final Report. Bölüm 3 "Project Materials", Bölüm 4 "The Project".
Numaralar ara rapordaki sırayla verildi (Üye 1 = 3.1/4.1, Üye 2 = 3.2/4.2, Üye 3 = 3.3/4.3). Ortak rapor birleştirilirken şekil ve tablo numaraları sıralanmalıdır. Öğrenci numarası Word dosyasında eklenecektir.

---

### 3.3. Accounts, Role-Based Access Control, and Circulation Domain Rules (Ali Haydar Doğan)

The `accounts` and `circulation` applications manage user authentication, role-based authorization, member workspaces, and physical lending rules across the library system. Rather than scattering authorization checks and lending limits across templates, all state transitions are enforced on the server through dedicated service functions, database constraints, and Django permission groups.

#### 3.3.1. Authentication and Role-Based Access Control

Authentication uses Django's built-in session and password-hashing framework (`django.contrib.auth`) with CSRF protection enabled on all state-changing POST endpoints. A management command (`sync_library_roles`) provisions the standard library groups and maps model permissions so that access boundaries remain consistent across development, CI, and production environments:

- **Visitor (anonymous):** May browse the public catalog and log in (`/hesap/giris/`), but cannot submit checkout requests or access circulation endpoints.
- **Member (`reader`):** Manages personal loans and requests from the member profile (`/hesap/profil/`), submits checkout requests (`/islemler/talep/<pk>/`), cancels own pending requests (`/islemler/talep-iptal/<pk>/`), and performs a one-time self-renewal (`/islemler/kendi-oduncumu-uzat/<pk>/`) before the due date.
- **Librarian (`staff`):** Operates the circulation desk (`/islemler/`) to issue copies (`/islemler/teslim/`), process returns (`/islemler/iade/<pk>/`), apply staff renewals (`/islemler/uzat/<pk>/`), and record fine payments (`/islemler/odeme/<pk>/`).
- **Administrator:** Has full access to staff circulation operations, the management dashboard (`/hesap/yonetim/`), and Django Admin.

Object-level authorization checks prevent Insecure Direct Object Reference (IDOR) attempts: a member can renew or cancel only their own active loan or pending request, returning `404` when targeting another user's record.

#### 3.3.2. Circulation Data Model and Centralized Business Constants

The `circulation` schema is built around three relational models (`circulation/models.py`):

- **`CheckoutRequest`:** Tracks member requests (`PENDING`, `FULFILLED`, `CANCELLED`, `REJECTED`) linked to a `User` and a `Book` title.
- **`Loan`:** Records each physical lending transaction (`User`, `BookCopy`, `issued_at`, `due_at`, `renewed_count`, `returned_at`) together with the tariff snapshot (`daily_rate` and `fine_cap`) active at issue time.
- **`Fine`:** Stores finalized overdue penalties (`Loan`, `amount`, `paid_at`, `paid_by`), protected by a database check constraint (`fine_payment_complete`) requiring `paid_at` and `paid_by` to be populated together.

To prevent inconsistent numbers across services, views, and templates, core policy values are defined as named constants in `circulation/models.py`:

- Active loan limit per member: `MAX_ACTIVE_LOANS = 3`
- Initial loan duration: `LOAN_PERIOD_DAYS = 14`
- Renewal extension duration: `RENEWAL_PERIOD_DAYS = 7` (maximum one renewal per loan)
- Default overdue tariff: `DEFAULT_DAILY_FINE_RATE = Decimal("5.00")` TL/day, capped at `DEFAULT_FINE_CAP = Decimal("100.00")` TL per loan.

---

### 4.3. Circulation Workflow, Fine Enforcement, and Defect Resolution (Ali Haydar Doğan)

#### 4.3.1. Lending Lifecycle, Calendar Rules, and Concurrency Protection

All lending operations execute inside atomic database transactions (`circulation/services.py`):

1. **Request and Issue (`borrow_book`):** Before creating a `Loan`, the service verifies that the member account is active, holds fewer than `MAX_ACTIVE_LOANS` (3) open loans, has no overdue books or unpaid fines, and does not already hold an active loan or pending request for the same book title. Under PostgreSQL, row-level locks (`select_for_update`) serialize concurrent issue attempts on the member and physical copy rows so stock cannot drop below zero or double-issue a copy.
2. **Due-Date Shifting (`Europe/Istanbul`):** Due dates are evaluated in the `Europe/Istanbul` time zone. If a calculated due date falls on a weekend or configured closed day, it automatically shifts forward to the next open business day.
3. **Renewal (`renew_loan`):** A loan can be renewed at most once (`renewed_count < 1`) and only if it is not yet overdue and the member has no unpaid fines.
4. **Return and Fine Calculation (`return_book`):** Overdue days are computed from calendar-day differences in `Europe/Istanbul` after the due date. Monetary amounts use `Decimal` arithmetic (`overdue_days * loan.daily_rate`), bounded by `loan.fine_cap`. If the accrued amount is greater than zero, a `Fine` record is created atomically upon return and the physical copy status returns to available.

#### 4.3.2. Circulation Desk, Member Profile, and Final Verification Fixes

During final integration and review, five issues assigned to the `accounts` and `circulation` modules (#7–#11) were resolved and merged into `main` (PR #6 and PR #22):

**Table 4.4.** Circulation and Account Issues Resolved in the Final Phase.

| Issue | Finding | Resolution |
|---|---|---|
| #7 | Broken URL reverse `circulation:pay_fine` in `templates/circulation/desk.html` caused a `500` error when unpaid fines existed | Updated template action to `circulation:pay` and added regression test with unpaid fine rendering (PR #22) |
| #8 | Members could submit a new checkout request for a book title they already held as an active loan | Added active-loan title check in request validation and verified re-requesting after return (PR #22) |
| #9 | Role matrix, IDOR, and CSRF coverage needed explicit verification across all write endpoints | Added automated matrix tests covering visitor, reader, librarian, admin, inactive user, IDOR (`404`), and missing CSRF (`403`) (PR #22) |
| #10 | Date-sensitive fine and due-date edge cases needed deterministic fixed-clock boundary tests | Added fixed-clock tests for Istanbul midnight boundaries, consecutive closed days, fine steps (`0/5/15/95/100 TL`), multi-loan `300 TL` aggregate cap, and idempotent payment recording (PR #22) |
| #11 | Policy numbers (`3`, `14`, `7`, `5.00`, `100.00`) were duplicated as literals in templates and views | Replaced literals with named constants and passed loan-specific `daily_rate` and `fine_cap` values to `profile.html` and `desk.html` (PR #22) |

In addition, quick inventory copy lookup on the circulation desk and member workspace summaries in `profile.html` were improved in PR #6 (`6ce2129`).

**[FIGURE 4.4: Circulation desk showing active loans, quick copy lookup, and fine payment action (`docs/evidence/final-desk-active-loan.png`).]**

**[FIGURE 4.5: Member profile workspace displaying loan limits, due dates, and fine status (`docs/evidence/final-member-paid-fine.png`).]**

#### 4.3.3. Module Test Results

On the current `main` branch (`9e85cc1`, 7 December 2026), running `python manage.py test accounts circulation -v 2` executes **37 tests** (`30 passed, 7 skipped, 0 failed` on SQLite; full terminal output saved in `docs/evidence/member3-tests-20261207.txt`). The 7 skipped tests are PostgreSQL row-level locking tests (`ConcurrentLoanTests`) that execute in the PostgreSQL CI job.

---

### ABOUT THE AUTHORS AND AUTHOR CONTRIBUTIONS — Ali Haydar Doğan paragrafı

Ali Haydar Doğan ([öğrenci numarası]) is an undergraduate student in the Department of Computer Engineering at Çukurova University. He designed and implemented the authentication flow, role-based access control (`accounts`), and physical lending, renewal, return, and overdue fine management (`circulation`). In the final phase he:
- enhanced the circulation desk quick copy lookup and member profile workspace (`PR #6`, commit `6ce2129`);
- resolved the circulation desk fine payment URL defect (`#7`) and prevented duplicate checkout requests for books already held by the member (`#8`);
- centralized lending and fine tariff constants across models, views, and templates (`#11`);
- expanded unit, view, security, and fixed-clock boundary test suites for `accounts` and `circulation` (`#9`, `#10`, `PR #22`, commit `1d3a32e`).

---

### REFERENCES — bu bölümde kullanılan kaynaklar

Django Software Foundation. (n.d.-a). *Database transactions*. Django documentation (Version 6.1). Retrieved December 7, 2026, from https://docs.djangoproject.com/en/6.1/topics/db/transactions/

Django Software Foundation. (n.d.-b). *User authentication in Django*. Django documentation (Version 6.1). Retrieved December 7, 2026, from https://docs.djangoproject.com/en/6.1/topics/auth/

Python Software Foundation. (n.d.). *decimal — Decimal fixed-point and floating-point arithmetic*. Python 3.12 documentation. Retrieved December 7, 2026, from https://docs.python.org/3.12/library/decimal.html

---

### Kanıt dosyaları (yalnız sentetik/demo veriyle)

1. **Test çıktısı (7 Aralık 2026):** `docs/evidence/member3-tests-20261207.txt` (`Ran 37 tests in 14.609s ? OK (skipped=7)`).
2. **Teslim masası ekranı (Şekil 4.4):** `docs/evidence/final-desk-active-loan.png`.
3. **Üye profili ve ceza ekranı (Şekil 4.5):** `docs/evidence/final-member-paid-fine.png`.
