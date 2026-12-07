# CEN317 final raporu için Üye 1 bölümleri

Taslak tarihi: 7 Aralık 2026. Aynı metin #16'ya yorum olarak girildi. Güncel kanıtlar: [Gemini değerlendirmesi](llm-evaluation.md), `circulation/test_e2e.py`, PR #21, #31–#35.

Şablon: CEN317 Final Report. Bölüm 3 "Project Materials", Bölüm 4 "The Project".
Numaralar ara rapordaki sırayla verildi (Üye 1 = 3.1 ve 4.1). Raporu birleştiren kişi tablo ve şekil numaralarını son halde güncellemeli.
Şekil yer tutucuları **[FIGURE: …]** ile işaretli. Öğrenci numarası Word'de eklenecek.

---

### 3.1. Project Skeleton, Integration Workflow, and Recommendation Reliability (Aysima Çil)

The application is structured as a modular monolith within a single Django project (`library_system`) organized around four domain applications: `books`, `accounts`, `circulation`, and `recommendations`. At the beginning of development, the GitHub repository, the initial Django project skeleton, the application scaffolds, and the shared template hierarchy (`templates/base.html`) were created to give the team a common baseline. Figure 3.1 shows the high-level architecture, the directory layout is given in Appendix C, and the relational schema is given in Appendix B. The source code and documentation are publicly hosted on GitHub (https://github.com/Aysimacil/library-management-system).

**[FIGURE 3.1: Updated high-level architecture. Show the four apps, SQLite/PostgreSQL, the Gemini API boundary, and the local catalog fallback path.]**

#### 3.1.1. Documentation Structure and Business Rule Integration

Project documentation is kept under `docs/`. It includes the architecture, the ER diagram, the data model, development notes, test plans, and evaluation reports. The core business rules (loan period, closed-day due-date shifting, fine rate and cap, active loan limit, and data-sharing boundaries) were integrated with the skeleton so that all modules share the same URL routing, template inheritance, and schema conventions. In the final phase, the README was rewritten to describe the `main` branch and verified by a clean installation from a fresh clone.

#### 3.1.2. Integration Workflow and Continuous Integration

All changes enter the protected `main` branch through pull requests; direct pushes are rejected by a repository rule. Review findings were recorded as GitHub issues with acceptance criteria and assigned to the responsible member; fourteen such issues (#7–#20) were opened during the final phase. Every pull request runs the continuous integration workflow shown in Table 3.3.

**Table 3.3.** Continuous Integration Jobs.

| Job | Environment | Purpose |
|---|---|---|
| test (sqlite) | Ubuntu, Python 3.12, SQLite | System check, migration check, full test suite |
| test (postgresql) | Ubuntu, Python 3.12, PostgreSQL 18 service | Full test suite including row-locking and backup tests |
| windows-sqlite | Windows, Python 3.12, SQLite | Platform compatibility of file and cover operations |
| deployment-config | Ubuntu, Nginx | Validation of the reverse-proxy configuration |

#### 3.1.3. Recommendation Reliability and Evaluation Method

The recommendation service, whose first version was built in the catalog module (Section 3.2), was extended for reliability and evaluated against the live Gemini API. Four methods were applied:

- **Structured output:** The request includes a response schema (an array of at most three objects with `id` and `summary`) so that the provider must return machine-readable output (Google, n.d.).
- **Failure classification:** Provider failures are mapped to eight categories: configuration, key or permission, provider quota, local quota, busy database, timeout, invalid response, and unavailable service. Only the category is logged; the key and the provider response are never written to pages or logs.
- **Local fallback:** When Gemini cannot be used, the top three locally ranked catalog matches are shown under the label "Catalog match" so that they are never presented as AI recommendations.
- **Evaluation dataset:** A development-only command (`seed_llm_catalog`) installs 24 fictional books with descriptions across 12 categories. One book intentionally has no description, which makes it possible to check that no justification is invented for it.

The evaluation used ten Turkish queries without personal data and one control query. For each query, a management command (`evaluate_recommendations`) recorded the rank of the expected book, the latency, the failure category, any out-of-catalog identifiers in the raw provider response, and the textual similarity between the generated justification and the book description.

### 4.1. Recommendation Behavior, Evaluation Results, and End-to-End Verification (Aysima Çil)

#### 4.1.1. Recommendation Flow

A member enters a topic on the recommendation screen and may choose a category, an excluded category, availability, and reading level.
1. The server ranks up to ten local candidates by weighted matches in title, author, category, and description.
2. It sends only catalog fields and the member's selections to Gemini. Free text that does not match catalog words, account data, and loan history are not sent.
3. Returned identifiers are validated against the candidate set, at most three books are kept, and they are displayed in local ranking order with a "Why it fits" justification.

A defect found during review was also corrected: filtering by a category had hidden the book's other categories from scoring. The filter now uses a subquery, and a regression test covers a book with two categories.

**[FIGURE 4.1: Recommendation screen with the "Yapay zekâ önerisi" label and justifications (demo catalog, query "astronomi").]**

**[FIGURE 4.2: The same screen without an API key, showing the "Katalog eşleşmesi" fallback and its notice.]**

#### 4.1.2. Live Evaluation Results

Three instruction versions were measured on 6 December 2026 with the `gemini-3.5-flash-lite` model on the free tier:
- Run 1 used the initial instruction.
- Run 2 removed internal terms and tightened grounding.
- Run 3 balanced grounding with an explicit "link the request to the book" style.

The results are summarized in Table 4.2; the full per-query results are in `docs/llm-evaluation.md`.

**Table 4.2.** Live Recommendation Evaluation Across Instruction Versions (10 queries each).

| Metric | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Expected book ranked first | 10/10 | 9/10 | 8/10 |
| Expected book in results | 10/10 | 9/10 | 9/10 |
| Failed requests | 0 | 1 (invalid response) | 0 |
| Out-of-catalog identifiers (raw response) | 0 | 0 | 0 |
| Justification–description similarity, mean | 0.42 | 0.84 | 0.33 |
| Justifications leaking internal terms | 6 | 0 | 0 |
| Justifications with broken Turkish characters | 3 | 0 | 0 |
| Fabricated detail observed | 1 | 0 | 0 |
| Mean latency | 1.0 s | 0.9 s | 1.0 s |

Run 1 selected well but exposed internal terms ("match score") and invented one detail. Run 2 removed these problems but almost copied the descriptions (mean similarity 0.84). Run 3 produced justifications that connect the request to the book (mean similarity 0.33), but selection weakened: in one query, the expected children's book was not selected. To limit ordering errors without additional live calls, the selected books are now displayed in local ranking order. In all runs:
- no out-of-catalog identifier was returned;
- the book without a description received no justification;
- every response arrived within 1.3 seconds, well under the 10-second timeout.

#### 4.1.3. End-to-End Verification and Defects Found

Two end-to-end tests (`circulation/test_e2e.py`) drive the application through real login and form submissions with a fixed clock:
1. Registration → checkout request → staff issue → renewal (a second renewal is rejected) → return.
2. Overdue loan → estimated fine → return with a 50.00 TL fine → blocked request while the fine is unpaid → staff payment → accepted request.

In addition, a crawl opened 40 application URLs with each of the four roles, including search, filter, and error cases. It found no server error and no leaked object text in any non-admin page.

The review and verification work found the defects listed in Table 4.3, all of which were corrected with regression tests.

**Table 4.3.** Defects Found and Corrected During Final Verification.

| Defect | Effect | Correction |
|---|---|---|
| Category filter limited scoring (#15, #20) | Books in several categories disappeared from filtered recommendations | Subquery filter (PR #31) |
| Overdue filter state lost (#19) | The "overdue only" box was unchecked and the quick lookup dropped the filter | Filter value passed to the template (PR #33) |
| Quick copy field showed `<QueryDict: {}>` | False "copy not found" errors on every search | Parameter read in the view (PR #34) |
| Restriction notice showed "unpaid fine (0 TL)" | Misleading message; amount format differed between databases | Notice names the real reason; two-decimal amount (PR #35) |

At the time of writing, the full suite contains 160 tests. On SQLite, 152 pass and 8 are skipped; the skipped tests are the row-locking and backup tests that require PostgreSQL. In the PostgreSQL CI job, all 160 tests run.

**[FIGURE 4.3: Clean terminal output of the full test suite (replaces Figure 4.2 of the interim report).]**

---

### ABOUT THE AUTHORS AND AUTHOR CONTRIBUTIONS — Aysima Çil paragrafı

Aysima Çil ([öğrenci numarası]) is an undergraduate student in the Department of Computer Engineering at Çukurova University. She established the GitHub repository, the initial Django project skeleton, the shared template hierarchy, and the project documentation structure. In the final phase she:
- extended the Gemini recommendation service with a response schema, request-specific justifications, classification of provider failures, and a labelled local catalog fallback, and corrected the category-filter scoring defect;
- built the fictional evaluation catalog and evaluation command, and evaluated the service against the live API with three instruction versions;
- added end-to-end circulation tests, completed the circulation desk interface, rewrote the README, and verified a clean installation;
- reviewed the integrated system, recording findings as GitHub issues for the responsible members and correcting the interface defects found by a full-application crawl.

---

### REFERENCES — bu bölümde kullanılan kaynaklar

Kaynakçaya eklenecek. Lewis vd. (2020) ara raporda zaten var.

Google. (n.d.). *Structured output*. Gemini API documentation. Retrieved December 7, 2026, from https://ai.google.dev/gemini-api/docs/structured-output

Django Software Foundation. (n.d.). *Testing tools*. Django documentation (Version 6.1). Retrieved December 7, 2026, from https://docs.djangoproject.com/en/6.1/topics/testing/tools/

> Not: #16'ya göre yalnız gerçekten okunan kaynaklar yazılmalı. Göndermeden önce iki bağlantıyı aç ve başlıkları doğrula.

---

### Eksik kanıtlar: ekran görüntüleri (yalnız demo veriyle)

1. **Şekil 4.1:** `/oneriler/`, anahtar girili, sorgu "astronomi". "Yapay zekâ önerisi" etiketi ve "Neden uygun" satırları görünmeli.
2. **Şekil 4.2:** Aynı ekran anahtarsız, yeni bir terminalde. "Katalog eşleşmesi" etiketi ve uyarı notu görünmeli.
3. **Şekil 4.3:** `python manage.py test` çıktısının son satırları (`Ran 160 tests … OK (skipped=8)`).
4. **Şekil 3.1:** Güncel mimari şekil. Ara rapordaki şekle Gemini sınırı ve yerel yedek oku eklenerek yapılabilir.
