# CEN317 final raporu için Üye 2 kanıt paketi

1 Aralık 2026 itibarıyla katalog, fiziksel kopyalar, kitap kapağı ve katalog–ödünç bağlantısı için kişisel katkı kaydı. Başlangıç uygulama sürümü `48456a4cfa9736b04de006ec0ef4b206ac73d805`. Ortak akademik rapor dosyası `main` içinde bulunmadığı için katkı metni ve kanıtlar burada teslim edildi. Ortak raporun birleştirilmesi, ekipçe okunması ve kabulü [Issue #16](https://github.com/Aysimacil/library-management-system/issues/16) kapsamındadır.

## Rapora aktarılabilecek katkı metni

Katalog veri modelini kitap, yazar, kategori ve fiziksel kopya olarak tasarlayıp uyguladım. Başlık bilgisiyle demirbaşın fiziksel kimliğini ayrı kayıtlarda tuttum. Çoklu yazar ve kategori ilişkilerini, ISBN doğrulamasını, katalog aramasını ve izinli personel ekranlarını geliştirdim. Django Admin temasını katalogla uyumlu hale getirdim. Kapak dosyalarının doğrulanmasını, işlem kuyruğunu ve yedekleme desteğini uyguladım. Fiziksel kopya seçimini dolaşım ekranına bağladım ve katalog stok değişimlerini PostgreSQL üzerinde sınadım. Final hazırlığında, demirbaş, yazar ve kategori silme kurallarını doğruladım, Windows test sorunlarını düzelttim, sentetik veriyi ayrı PostgreSQL veritabanına geri yükledim ve ekip arkadaşımın Gemini demo kataloğunu yerel aday puanlarıyla inceledim.

## Uygulama ve doğrulama

| Başlık | Katkı ve ilgili dosyalar | Test kanıtı ve durum |
|---|---|---|
| 1. Katalog veri modeli | `books/models.py`, `books/migrations/0001_initial.py`. Başlık ve fiziksel kopyayı ayrı modellerde tuttum. [Model commit'i](https://github.com/Aysimacil/library-management-system/commit/b1eba27), [veri modeli](catalog-data-model.md). | `books.tests.CatalogModelTests` alan ve DB kısıtlarını doğrular. `main` içinde. |
| 2. Çoklu yazar ve kategori | `books/models.py`, `books/forms.py`, `books/admin.py`. Çoktan çoğa bağlar ile personel ve Admin formları. [Model commit'i](https://github.com/Aysimacil/library-management-system/commit/b1eba27), [yönetim commit'i](https://github.com/Aysimacil/library-management-system/commit/6ef43ff). | `books.tests`, `books.test_management` ve tarihsel Chrome kanıtı. `main` içinde. Silme politikası için #23 inceleme bekliyor. [Yönetim kanıtı](catalog-management.md). |
| 3. ISBN ve demirbaş | `books/validators.py`, `books/models.py`, `books/admin.py`. ISBN-10/13 kontrol basamağı ve dolu ISBN'ler için benzersizlik, her kopya için benzersiz demirbaş. [Model commit'i](https://github.com/Aysimacil/library-management-system/commit/b1eba27), [Admin commit'i](https://github.com/Aysimacil/library-management-system/commit/574053e). | `books.tests` ve `books.test_management` geçersiz ISBN, mükerrer kod ve yeni kopya işlemlerini kapsar. `main` içinde. |
| 4. Katalog arama ve filtreleme | `books/views.py`, `books/search.py`, `books/forms.py`. Başlık, yazar, ISBN, demirbaş ve kategori araması, Türkçe harf eşleme ve stok/yıl filtreleri. [Arama](https://github.com/Aysimacil/library-management-system/commit/c097514), [Türkçe eşleme](https://github.com/Aysimacil/library-management-system/commit/f5e848f), [kategori](https://github.com/Aysimacil/library-management-system/commit/b1eb746). | `books.test_catalog`, `books.test_enhancements`, `books.test_management`. `main` içinde. |
| 5. Katalog yönetim ekranları | `books/management_views.py`, `templates/books/manage/`. Personel kitap, yazar, kategori, kopya ve raf işlemlerini model izinleriyle sınırlandırdım. [Uygulama commit'i](https://github.com/Aysimacil/library-management-system/commit/6ef43ff). | `books.test_management` CRUD, izin, CSRF ve kopya testleri. Tarihsel Chrome oturumunda iki yazar, iki kategori ve üç kopya oluşturuldu. `main` içinde. [Ekran akışı](catalog-management.md). |
| 6. Django Admin tasarım uyumu | `templates/admin/base_site.html`, `static/css/admin-theme.css`. Açık tema, katalog dönüşü, dar ekran araması ve yerleşik widget düzeni. [Tema commit'i](https://github.com/Aysimacil/library-management-system/commit/7eff668), [mobil düzeltme](https://github.com/Aysimacil/library-management-system/commit/4ffb15d). | `library_system.test_admin_theme`, tarihsel Chrome masaüstü ve mobil emülasyon. Güncel #23 ekranları aşağıda. `main` içinde. [Tema kanıtı](admin-theme.md). |
| 7. Kitap kapağı ve dosya yönetimi | `books/covers.py`, `books/media_lifecycle.py`, `books/views.py`. JPEG normalizasyonu, veritabanı kuyruk kaydı, atomik yayın, tekrar deneme ve korumalı kapak URL'si. [Kapak commit'i](https://github.com/Aysimacil/library-management-system/commit/0657d26), [kalıcı kuyruk](https://github.com/Aysimacil/library-management-system/commit/350c740). | `books.test_media_lifecycle`, `books.test_enhancements`, `books.test_backups`. Temel sistem `main` içinde. Windows düzeltmesi [PR #24](https://github.com/Aysimacil/library-management-system/pull/24) CI'ı geçti ve inceleme bekliyor. |
| 8. Katalog–ödünç entegrasyonu | `circulation/views.py`, `templates/circulation/desk.html`, `circulation/test_catalog_integration.py`. Talebi, üyeyi ve fiziksel kopya seçimini teslim akışında birleştirdim. [B04 commit'i](https://github.com/Aysimacil/library-management-system/commit/b7eae60), [entegrasyon PR'ı](https://github.com/Aysimacil/library-management-system/pull/5). | Stok 3 → 2 → 3, üye profili, tekrarlı iade ve rollback testleri. Tarihsel Chrome uçtan uca kanıtı mevcut. `main` içinde. [B04 kaydı](catalog-circulation-integration.md). |
| 9. Eşzamanlı stok işlemleri | `circulation/test_catalog_integration.py`, `circulation/test_services.py`, `books/management_views.py`. Katalog raf güncellemesi ve ödünç tesliminin aynı kopya satırına etkisini doğruladım. [B04 commit'i](https://github.com/Aysimacil/library-management-system/commit/b7eae60). | PostgreSQL'li odak çalıştırmasında 9/9, birleşik tam pakette 145/145 geçti. İki teslim denemesinde bir açık ödünç, raf ve teslim yarışında her iki geçerli değişiklik korundu. `main` içinde. [Güncel terminal özeti](evidence/member2-integration-tests.txt). |
| 10. Katalog veri bütünlüğü | `books/models.py`, `books/admin.py`, `books/migrations/0006_catalog_identity_policy.py`. Geçmişli kopyanın demirbaşını ve bağlı yazar/kategoriyi korudum. [Commit](https://github.com/Aysimacil/library-management-system/commit/7caaf03046fbd2fe8439a3b608d63d24787d6e6d), [Issue #13](https://github.com/Aysimacil/library-management-system/issues/13), [PR #23](https://github.com/Aysimacil/library-management-system/pull/23). | SQL, ORM, Admin, doğrudan HTTP, yetki ve ileri/geri migration doğrulandı. Linux ve yerel SQLite/PostgreSQL geçti. Taslak incelemede. |
| 11. Yedekleme ve restore provası | `books/backup.py`, `books/management/commands/`, `docs/production.md`. Mevcut yedekleme komutlarıyla 3 kitap, 4 kopya, ilişkiler, ödünçler, cezalar ve kapakları ayrı boş PostgreSQL hedefinde geri yükledim. [İlk PostgreSQL test commit'i](https://github.com/Aysimacil/library-management-system/commit/83fb66d), [Issue #14](https://github.com/Aysimacil/library-management-system/issues/14), [PR #25 ve prova raporu](https://github.com/Aysimacil/library-management-system/pull/25). | Hedef uygulama sağlık, katalog ve kapak isteklerini karşıladı. Ödeme ilişkileri ve SHA-256 değerleri eşleşti. Kuyruk yeniden yayımlandı. Prova tamamlandı, rapor taslak incelemede. |
| 12. Gemini demo kataloğu incelemesi | Üye 1'in `seed_llm_catalog.py` ve `recommendations/test_demo_catalog.py` çalışmasını katalog açısından inceledim. Başlık/kod değişimi, çakışma, yazar, 10 sorgu ve açıklamasız kayıt için kanıt çıkardım. [PR #21](https://github.com/Aysimacil/library-management-system/pull/21), [Issue #15 inceleme raporu](https://github.com/Aysimacil/library-management-system/issues/15#issuecomment-7324869828). | SQLite 131 geçti + 6 atlandı, PostgreSQL 137/137. Gerçek Gemini çağrısı kullanılmadı. Değişiklik önerisi yayınlandı. Seed düzeltmesi ve ortak onay açık. |

Dolaşımın diğer üyelerce yapılan son düzeltmeleri [PR #22](https://github.com/Aysimacil/library-management-system/pull/22) kapsamındadır. Üye 1'in canlı öneri kalitesi ve sağlayıcı davranışı [#18](https://github.com/Aysimacil/library-management-system/issues/18) ve [#20](https://github.com/Aysimacil/library-management-system/issues/20), ortak arayüz ve geniş uçtan uca kabul [#19](https://github.com/Aysimacil/library-management-system/issues/19) kapsamında devam eder.

## Güncel test çıktısı

| Çalıştırılan SHA / iş | Ortam | DB | Keşfedilen | Geçen | Atlanan | Hata |
|---|---|---|---:|---:|---:|---:|
| [`48456a4` main CI](https://github.com/Aysimacil/library-management-system/actions/runs/46513611577) | Ubuntu 26.04, Python 3.12.16 | SQLite | 132 | 126 | 6 | 0 |
| [`48456a4` main CI](https://github.com/Aysimacil/library-management-system/actions/runs/46513611577) | Ubuntu 26.04, Python 3.12.16 | PostgreSQL 18 | 132 | 132 | 0 | 0 |
| [`bb9f415` PR #23 CI](https://github.com/Aysimacil/library-management-system/actions/runs/46738982912) | Ubuntu 26.04, Python 3.12.16 | SQLite | 139 | 133 | 6 | 0 |
| [`bb9f415` PR #23 CI](https://github.com/Aysimacil/library-management-system/actions/runs/46738982912) | Ubuntu 26.04, Python 3.12.16 | PostgreSQL 18 | 139 | 139 | 0 | 0 |
| [`b03dfd0` PR #24 CI](https://github.com/Aysimacil/library-management-system/actions/runs/46739430598/job/142972166845) | Ubuntu 26.04, Python 3.12.16 | SQLite | 133 | 127 | 6 | 0 |
| [`b03dfd0` PR #24 CI](https://github.com/Aysimacil/library-management-system/actions/runs/46739430598/job/142972166836) | Ubuntu 26.04, Python 3.12.16 | PostgreSQL 18 | 133 | 133 | 0 | 0 |
| [`b03dfd0` PR #24 CI](https://github.com/Aysimacil/library-management-system/actions/runs/46739430598/job/142972166627) | Windows Server 2025, Python 3.12.10 | SQLite | 133 | 127 | 6 | 0 |
| PR #21 yerel QA `b0b171f` | macOS 27.0.1 arm64, Python 3.12.16 | SQLite 3.54.1 | 137 | 131 | 6 | 0 |
| PR #21 yerel QA `b0b171f` | macOS 27.0.1 arm64, Python 3.12.16 | PostgreSQL 18.7 | 137 | 137 | 0 | 0 |
| Birleşik QA `8f8c11d` | macOS 27.0.1 arm64, Python 3.12.16 | SQLite 3.54.1 | 145 | 139 | 6 | 0 |
| Birleşik QA `8f8c11d` | macOS 27.0.1 arm64, Python 3.12.16 | PostgreSQL 18.7 | 145 | 145 | 0 | 0 |
| Birleşik QA `8f8c11d`, odak testi | macOS 27.0.1 arm64, Python 3.12.16 | PostgreSQL 18.7 | 9 | 9 | 0 | 0 |

Birleşik yerel dal, güncel main üstüne #23, #24 ve PR #21'in kodunu uyguladı. Django system check ve migration dry-run iki motorda da geçti. SQLite atlamaları beş PostgreSQL satır kilidi testi ve bir PostgreSQL yedekleme testidir. Odak testi, tam paketin içindeki senaryoları tekrar çalıştırır. [Terminal özeti](evidence/member2-integration-tests.txt).

## Şekil ve terminal kanıtları

Görüntüler `7caaf03` üzerinde, macOS Chrome for Testing 158.0.8127.88 ile izole SQLite veritabanından ve sentetik hesapla alındı.

- [Bağlı yazarın silinmesi engelleniyor](evidence/issue13-admin-author-protection.png)
- [Bağlı kategorinin silinmesi engelleniyor](evidence/issue13-admin-category-protection.png)
- [İade edilmiş kopyada salt okunur demirbaş ve düzenlenebilir raf alanı](evidence/issue13-admin-returned-copy.png)
- [Sentetik PostgreSQL restore terminal kaydı](https://github.com/Aysimacil/library-management-system/blob/test/backup-restore-issue14/docs/evidence/backup-restore-issue14.txt)
- [Birleşik test çıktısı](evidence/member2-integration-tests.txt)

Sağlık adresleri `/health/live/` ve `/health/ready/` olarak doğrulandı. İkinci adres geri yüklenmiş hedefin DB, medya ve statik dosya kontrollerinden geçti. [Prova raporu](https://github.com/Aysimacil/library-management-system/blob/test/backup-restore-issue14/docs/backup-restore-rehearsal.md).

## ER diyagramı

Mevcut diyagram `USER o|--o{ FINE` ilişkisini ve `FINE.paid_by_id` yabancı anahtarını içeriyor. `Fine.paid_by` nullable bir `PROTECT` ilişkisi. Her cezada sıfır veya bir ödeme kaydedicisi bulunabilir. Bir kullanıcı sıfır veya çok ceza ödemesi kaydedebilir. `fine_payment_complete` kısıtı ödeme zamanı ve kaydedici alanının birlikte dolmasını gerektiriyor. Bu gösterim için değişiklik gerekmedi. [ER diyagramı](er-diagram.md), [dolaşım modeli](../circulation/models.py).

## APA 7 kaynakça önerisi

Sürüm numarası doküman tarihi yerine kullanılmadı. Sayfaya özgü yayın tarihi bulunmayan teknik referanslarda `n.d.` kullanıldı. Kaynaklar, raporun ilgili metin içi atıflarıyla eşlenebilir. [APA Style web sayfası örnekleri](https://apastyle.apa.org/style-grammar-guidelines/references/examples/webpage-website-references).

- Django Software Foundation. (n.d.-a). *Model field reference*. Django documentation. [Django 6.1](https://docs.djangoproject.com/en/6.1/ref/models/fields/).
- Django Software Foundation. (n.d.-b). *Models*. Django documentation. [Django 6.1](https://docs.djangoproject.com/en/6.1/topics/db/models/).
- GitHub. (n.d.). *Building and testing Python*. GitHub Docs. [GitHub Actions](https://docs.github.com/en/actions/tutorials/build-and-test-code/python).
- PostgreSQL Global Development Group. (n.d.). *pg_restore*. PostgreSQL 18 documentation. [PostgreSQL 18](https://www.postgresql.org/docs/18/app-pgrestore.html).
- Python Software Foundation. (n.d.). *sqlite3 — DB-API 2.0 interface for SQLite databases*. Python 3.12 documentation. [Bağlantı bağlam yöneticisi](https://docs.python.org/3.12/library/sqlite3.html#how-to-use-the-connection-context-manager).

Django atıfları katalog modeli ve silme politikasına, PostgreSQL atfı geri yükleme yöntemine, Python atfı Windows kilit sorununa ve GitHub Actions atfı CI yöntemine bağlanır. Ortak Evergreen ve IFLA atıfları ile sayfa/şekil numaraları akademik rapor metni üzerinden ekipçe eşlenmelidir.
