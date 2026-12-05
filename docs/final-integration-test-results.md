# CEN317 final entegrasyon test sonuçları

**Tarihsel karar — 2 Aralık 2026 · CONDITIONALLY READY.** 2 Aralık 2026 provasında katalog, üye hesabı, normal talep/teslim, iade, yenileme, ceza ve ödeme akışları çalıştı. İki görevlinin aynı bekleyen talebi farklı kopyalarla onayladığında iki ödünç oluşması final kabul koşuludur. Katalogdaki Türkçe demirbaş araması ayrı PR'da düzeltildi. Gecikme ve öneri filtreleri ilgili ekip işlerine iletildi.

## Güncel durum eki — 5 Aralık 2026 / PR #29 sonrası

Bu ek Üye 2'nin kanıt güncellemesidir; aşağıdaki 2 Aralık provası değiştirilmemiştir. Güncel [main `a757a22f4269eaf4ea9c6f9a33f908a281073f26`](https://github.com/Aysimacil/library-management-system/commit/a757a22f4269eaf4ea9c6f9a33f908a281073f26) PR #29 merge commit'idir. PR #23–#29 birleşti; #12, #13 ve #14 Completed olarak kapalıdır. PR #21 main'de değildir; #15'te [Üye 2 teknik kabulü](https://github.com/Aysimacil/library-management-system/issues/15#issuecomment-7437257575) vardır, ortak kabul beklenir.

**P1 çift teslim bulgusu giderildi.** [PR #29](https://github.com/Aysimacil/library-management-system/pull/29) / [a547b58](https://github.com/Aysimacil/library-management-system/commit/a547b58e77adacf691c593c7e318ee73772fa226), aynı üyenin aynı kitap için farklı kopyalarla ikinci aktif ödüncünü mevcut transaction ve üye → kopya kilitleri altında reddeder. `ConcurrentLoanTests.test_same_member_cannot_borrow_two_copies_of_one_book`, ikinci transaction'ın kilitte beklediğini denetler; sonuç tek Loan, ona bağlı tek karşılanmış talep ve stok **2 → 1** olur. Geçmiş/iade ve yeniden ödünç testleri korunur. Son PostgreSQL CI ve yerel koşuda geçti. Tarihsel tablodaki 302 + 302 bulgusu bu sürümün sonucu değildir.

| Son main kontrolü | Keşfedilen | Geçen | Atlanan | Başarısız |
|---|---:|---:|---:|---:|
| Linux SQLite CI | 144 | 136 | 8 | 0 |
| Linux PostgreSQL CI | 144 | 144 | 0 | 0 |
| Windows SQLite CI | 144 | 136 | 8 | 0 |
| Yerel SQLite | 144 | 136 | 8 | 0 |
| Yerel PostgreSQL 18.6 | 144 | 144 | 0 | 0 |

[Main Actions koşusu](https://github.com/Aysimacil/library-management-system/actions/runs/47514811659), [seçilmiş CI günlükleri](evidence/member2-main-ci-20261205.txt), [yeni yerel terminal özeti](evidence/member2-main-local-20261205.txt). System check ve migration dry-run her iki yerel motorda başarılıdır; SQLite'ta yedi PostgreSQL yarışı ve bir PostgreSQL yedek testi atlanır. `circulation.test_services` odak koşusu PostgreSQL'de 13/13, SQLite'ta 9 geçen / 4 atlanandır; tam pakete ilave ayrı test sayılmaz.

Katalog, kopya/raf, kapak, Admin korumaları, stok **3 → 2 → 3**, iade/yeniden teslim ve rollback mevcut otomatik testlerle son main'de doğrulandı. 1 Aralık tam PostgreSQL restore kanıtı tarihsel olarak korunur; yeni tam restore veya yeni tarayıcı provası yapıldığı iddia edilmez. 2 Aralık ekranlarının tarih/SHA bilgisi değiştirilmez.

Kalan gecikme filtresi P2'si ve diğer [#19](https://github.com/Aysimacil/library-management-system/issues/19) işleri ile kategori/öneri bulguları [#18](https://github.com/Aysimacil/library-management-system/issues/18)/[#20](https://github.com/Aysimacil/library-management-system/issues/20) kapsamındadır. **Ortak final kabulü verilmedi; #16 açık kalır.** Üç üyenin rapor katkıları, atıf/sayfa/şekil düzeni ve raporun tamamını okuma/onayı ayrıca gereklidir. Ayrıntılı kişisel teslim: [Üye 2 kanıt paketi](member2-final-evidence.md).

## Tarihsel prova — 2 Aralık 2026

## Kod tabanı ve ortam

- `origin/main` **`48456a4cfa9736b04de006ec0ef4b206ac73d805`**. PR #22 ve #1–#6 birleşik. Başlangıçta #21 ve #23–#26 açık, Issue #12–#20 açık. [Main CI](https://github.com/Aysimacil/library-management-system/actions/runs/46513611577)
- Açık [#23](https://github.com/Aysimacil/library-management-system/pull/23), [#24](https://github.com/Aysimacil/library-management-system/pull/24), [#25](https://github.com/Aysimacil/library-management-system/pull/25) ve [#26](https://github.com/Aysimacil/library-management-system/pull/26) çakışmasız yerel `test/final-integration-member2` dalına uygulandı. Dördünün son CI sonucu başarılı. #21 seed'i bu prova kapsamının dışındadır. [Demo incelemesi](https://github.com/Aysimacil/library-management-system/issues/15#issuecomment-7324869828)
- #23'ün `books.0006_catalog_identity_policy` migration'ı iki motorun temiz kurulumunda ve main tabanlı sentetik SQLite/PostgreSQL kopyalarında uygulandı. Kitap ilişkileri, stok, kopyalar, ödünç, ceza ve talep envanterleri önce ve sonra eşleşti. [Yeni arama PR'ı #27](https://github.com/Aysimacil/library-management-system/pull/27) migration gerektirmedi.
- Teslim PR'ı main tabanlıdır. Planı, bu raporu, yeni test kanıtlarını ve iki otomatik testi içerir.

## Otomatik testler

Yerel koşular macOS 27.0.1 arm64, Python 3.12.16, Django 6.1.2, SQLite 3.54.1 ve PostgreSQL 18.7 ile 2 Aralık'ta çalıştırıldı. Hücreler **keşfedilen / geçen / atlanan / başarısız** sırasındadır.

| Kod / kapsam | SQLite | PostgreSQL |
|---|---:|---:|
| `48456a4` main | 132 / 126 / 6 / 0 | 132 / 132 / 0 / 0 |
| `77b87c3` main + #23–#26 | 140 / 134 / 6 / 0 | 140 / 140 / 0 / 0 |
| `c59e579` birleşim + iki yeni test | 142 / 135 / 7 / 0 | 142 / 142 / 0 / 0 |
| `d1167f5` main + teslim PR'ındaki iki test | 134 / 127 / 7 / 0 | 134 / 134 / 0 / 0 |
| `28e3359` main + yalnız #27 | 133 / 127 / 6 / 0 | 133 / 133 / 0 / 0 |
| `c1484d2` son yerel birleşim, #27 dahil | **143 / 136 / 7 / 0** | **143 / 143 / 0 / 0** |

SQLite atlamaları PostgreSQL'e özgü satır kilidi ve yedek testleridir. Yeni iade–teslim testi yedinci atlamadır. Django system check, migration dry-run, temiz migration ve collectstatic geçti. Sentetik üretim profiliyle `check --deploy --fail-level WARNING` ve yerel Gunicorn yapılandırma kontrolü geçti. Nginx yapılandırması GitHub Linux işi kapsamındadır. [Terminal kanıtı](evidence/final-integration-terminal.txt)

Son birleşik uygulama ağacı, yalnız CI tetikleyicisi ekleyen ayrı `qa/member2-final-windows-verification` dalında `78edb99` SHA'sıyla yeniden çalıştı. Windows Server 2025 / Python 3.12.10 / SQLite **143 / 136 / 7 / 0**. Ubuntu 26.04 / Python 3.12.16 altında SQLite **143 / 136 / 7 / 0** ve PostgreSQL 18 **143 / 143 / 0 / 0**. Nginx yapılandırma işi başarılı. #24'ün `b03dfd0` üzerindeki 133 testlik Windows koşusu önceki kanıttır. [Yeni birleşik CI](https://github.com/Aysimacil/library-management-system/actions/runs/46749682883) · [Windows işi](https://github.com/Aysimacil/library-management-system/actions/runs/46749682883/job/143009001454) · [#24 Windows işi](https://github.com/Aysimacil/library-management-system/actions/runs/46739430598/job/142972166627)

## Uçtan uca senaryolar

Chrome for Testing 158.0.8127.88, Playwright ile izole localhost sunucularında kullanıldı. Ana E2E akışları `c59e579` ve son `c1484d2` üzerinde hem SQLite hem PostgreSQL'de çalıştı. #27 arama karşılaştırması orijinal main ve `c1484d2` üzerinde yapıldı. Uygulama zamanı 2 Aralık'a sabitlendi. Kapalı günler 16, 24 ve 25 Aralık olarak ayarlandı.

| Senaryo | Doğrulanan davranış |
|---|---|
| A · Üye | Kayıt, giriş, Türkçe başlık/yazar araması, kategori filtresi ve detaydan filtreli dönüş. Aynı talep iki gönderimde tek açık kayıt kaldı. Tükenmiş kitap için talep oluşmadı. Anonim POST girişe yönlendi. Kayıt formuna eklenen yönetici alanı rol vermedi. Başka üyenin geçmişi görünmedi, onun uzatma isteği 404 aldı. Çıkış çalıştı. |
| B · Görevli | İki farklı üyenin taleplerinden iki fiziksel kopya seçildi. Ekranda ve DB'de stok **3 → 2 → 1 → 2 → 3**. Demirbaşla üye ve vade görüntülendi. Ödünçteki aynı kopyayı yeniden teslim 400 döndü. Normal iadeler geçmişe işlendi. |
| C · Yenileme ve ceza | 14 günlük vade kapalı gün nedeniyle 17 Aralık. Tek uzatma iki kapalı gün ve hafta sonu nedeniyle 28 Aralık. İkinci uzatma reddedildi. 5 TL günlük ücret ve 100 TL üst sınırı doğrulandı. İade cezayı kesinleştirdi, borç yeni talebi engelledi. Ödeme görevli ve üye ekranında doğrulandı. Mevcut servis testi üç aktif ödünç sınırını ve ceza sınır değerlerini kapsadı. |
| D · Katalog | Personel ekranından iki yazar/kategorili kitap ve kopya oluşturuldu. Geçersiz/mükerrer ISBN ve mükerrer demirbaş reddedildi. Raf formu yalnız rafı değiştirdi. Admin'de Select2 ile yazar/kategori seçilip kitap ve kapak kaydedildi, kitap düzenlendi. Geçmişsiz demirbaş değiştirildi ve kopya silindi. İade geçmişli kimlik salt okunur kaldı, silme 403 döndü. Bağlı tanımlar korundu, bağlantısız tanımlar silindi. |
| E · Rol ve görünüm | Dört rol DB karşılaştırmasıyla denetlendi. 1280, 375 ve 320 px'de sayfa düzeyinde yatay taşma görülmedi. Teslim tablosu kendi içinde kaydı. “İçeriğe geç” bağlantısı Tab ve Enter ile çalıştı. Form etiketleri ve 403/404 sayfaları doğrulandı. |
| F · PostgreSQL | Aynı kopyaya çift teslim ve raf–teslim testleri geçti. Yeni iade–yeniden teslim testi işlem sırasına uygun stok ve en çok bir açık ödünç kaydı doğruladı. Aynı talep/farklı kopya üçer denemede iki açık ödünç oluşturdu. |
| G · Kapak ve yedek | Kapak yükleme, değiştirme ve temizlemede DB, dosya ve HTTP eşleşti. Geçersiz kapak eski dosyayı korudu. Birleşik PostgreSQL yedeğindeki iki kapak, kaynak DB referansları, manifest ve açılan JPEG SHA-256 değerleri eşleşti. Tam DB geri yükleme [#25 prova raporunda](https://github.com/Aysimacil/library-management-system/blob/test/backup-restore-issue14/docs/backup-restore-rehearsal.md). |
| H · Öneriler | Boş sorgu istemci ve sunucuda reddedildi. Anahtarsız ekran güvenli mesaj ve katalog bağlantısı sundu. Taklit sağlayıcıyla müsait/hariç kategori, katalog dışı kimlik, açıklamasız kayıt ve bozuk yanıt senaryoları denetlendi. Çoklu kategori hatası açık. |

[Demirbaş ve aktif ödünç](evidence/final-desk-active-loan.png) · [Üye ceza geçmişi](evidence/final-member-paid-fine.png) · [Katalog yönetimi ve kapak](evidence/final-catalog-management-cover.png) · [Admin kitap formu](evidence/final-admin-book-autocomplete.png) · [Mobil istatistik](evidence/final-mobile-statistics.png) · [Türkçe demirbaş araması](evidence/final-inventory-turkish-search.png).

### Rol matrisi

Kodlar HTTP durumudur. Yazma satırlarında **✓** beklenen DB değişimi, **–** iş verisinin aynı kaldığı anlamına gelir. Yetkili denemeler kendi transaction'ında geri alındı. İki motor aynı sonucu verdi.

| İşlem | Anonim | Üye | Görevli | Yönetici |
|---|---|---|---|---|
| Katalog görüntüle | 200 | 200 | 200 | 200 |
| Kendi profili | 302 | 200 | 200 | 200 |
| Katalog yönetimi | 302 | 403 | 200 | 200 |
| Kitap ekle/düzenle | 302 – | 403 – | 302 ✓ | 302 ✓ |
| Geçmişsiz kopyayı Admin'den sil | 302 – | 302 – | 302 ✓ | 302 ✓ |
| Teslim masasında üye sorgula | 302 | 403 | 200 | 200 |
| Admin kullanıcı kayıtları | 302 | 302 | 403 | 200 |
| Ödünç onayla / iade al / demo ödeme kaydet | 302 – | 403 – | 302 ✓ | 302 ✓ |
| Yönetici istatistikleri | 302 | 403 | 403 | 200 |
| Django Admin | 302 | 302 | 200 | 200 |
| Backup/restore HTTP rota kontrolü | 404 | 404 | 404 | 404 |

Backup ve restore, PostgreSQL ve dosya sistemi erişimi olan süreçte çalışan CLI komutlarıdır.

## Bulgular ve beklenen regresyon

Test edilen kapsamda P0 veri kaybı, çapraz erişim veya tek fiziksel kopyada iki açık ödünç gözlenmedi.

| Öncelik / etkilenen rol | Tekrar ve beklenen | Gözlem, kanıt ve durum |
|---|---|---|
| **P1 · Dolaşım / iki görevli** | Tek üye, tek bekleyen talep, iki müsait kopya. İki görevli aynı talebi açıp farklı kopyaları eşzamanlı gönderir. Talep bir kez karşılanmalı, stok 2→1 olmalı. | `48456a4`, `c59e579` ve `c1484d2` üçer denemenin tümünde 302+302, iki aktif `Loan`, stok 2→0 ve talepte tek `loan_id`. Aynı fiziksel kopya kontrolünde 302+400. Form üye ve demirbaş taşır. Regresyon testi aynı talebin ikinci onayını, ödünç sayısını ve stoku denetlemeli. Final kabul koşulu. [#19 bulgusu](https://github.com/Aysimacil/library-management-system/issues/19#issuecomment-7326250478) |
| **P2 · Katalog / ziyaretçi ve görevli** | `QA-İĞDE-ÖŞ` kodunu `qa-iğde-öş` ile ara. Katalog ve yönetim bir kitap göstermeli. | Main iki motorda sıfır sonuç verdi. Chrome iki ekranda 0→1 sonucunu doğruladı. Yeni test Türkçe, ASCII ve tam stok sayısını denetliyor. Düzeltme incelemede. [PR #27](https://github.com/Aysimacil/library-management-system/pull/27) |
| **P2 · Teslim arayüzü / görevli** | `/islemler/?overdue=1` açıp hızlı demirbaş sorgula. İşaretli kutu ve filtre korunmalı. | Main ve birleşik dalda liste ilk açılışta filtreleniyor, kutu işaretsiz. Hızlı arama filtreyi düşürüyor. Regresyon testi kutuyu, URL'yi ve gecikmemiş kaydın hariç kalmasını denetlemeli. [#19 bulgusu](https://github.com/Aysimacil/library-management-system/issues/19#issuecomment-7326250478) |
| **P2 · Öneri / üye** | Şehir Kültürü ve Bilim kategorilerine bağlı kitabı `bilim` sorgusu ve Şehir Kültürü dahil filtresiyle ara. Kitap uygun aday kalmalı. | Filtresiz var, dahil filtresiyle eleniyor. Main ve birleşik dalda yeniden üretildi. #15'teki etki ayrı fixture'la doğrulandı. Regresyon testi iki kategori ve ikincil kategori puanını denetlemeli. [#20 bulgusu](https://github.com/Aysimacil/library-management-system/issues/20#issuecomment-7326250447) |
| **P3 · Ortak arayüz / görevli** | Teslim masasında eylem, panel başlığı ve gecikme etiketi stilleri. | `.small`, `.panel-heading` ve `.tag.overdue` özgül stilleri #19'da kayıtlı. Ölçülen genişliklerde temel eylemler kullanılabildi. [Mevcut #19](https://github.com/Aysimacil/library-management-system/issues/19) |

## Sağlık ve performans

`/health/live/` süreç yanıtını, `/health/ready/` DB tablolarını, medya alanını ve CSS'i doğruladı. Normal durumda iki uç 200. Migrasyonsuz izole SQLite DB, eksik üretim CSS'i ve eksik medya işaretçisi için hazır olma 503, canlılık 200 döndü. Chrome'da normal sağlık yanıtları ve 375 px yönetici ekranındaki 2 teslim, 3 iade, 100 TL demo tahsilat doğrulandı.

Yerel Django test istemcisiyle bir ısınma ve yedi ölçüm. Her çift **4 → 28 kitap** sonuçlarını gösterir. Sayfalama 12 kayıt. Süre medyanı milisaniyedir. Ölçüm SQL ve şablon üretimini kapsar. Ağ ve üretim yükü kapsam dışıdır.

| Rota | PostgreSQL sorgu | PostgreSQL ms | SQLite sorgu | SQLite ms |
|---|---:|---:|---:|---:|
| Kitap listeleme | 6 → 6 | 3.55 → 4.2 | 6 → 6 | 2.43 → 3.56 |
| Kitap arama | 6 → 6 | 6.0 → 7.27 | 6 → 6 | 4.76 → 6.46 |
| Kategori filtresi | 7 → 7 | 3.02 → 4.75 | 7 → 7 | 2.19 → 3.72 |
| Kitap detay | 4 → 6 | 1.76 → 2.79 | 4 → 6 | 1.35 → 2.25 |
| Teslim masasında kopya | 14 → 14 | 4.28 → 4.33 | 14 → 14 | 3.19 → 3.14 |
| Yönetici istatistikleri | 15 → 15 | 3.98 → 3.89 | 15 → 15 | 3.16 → 3.14 |

Liste, arama, kategori, teslim ve istatistikte sorgu sayısı sabit kaldı. Detayda ilişkili kitaplar sonuç vermeye başlayınca yazar ve kategori için iki toplu sorgu eklendi. Ölçülen rotalarda kayıt başına sorgu artışı görülmedi.

## Final kabul matrisi

PASS, belirtilen senaryo geçti. FAIL, doğrulanmış beklenti karşılanmadı. BLOCKED, dış ortam veya ekip girdisi bekleniyor. NOT TESTED, o kanalda koşu yapılmadı.

| Modül | Birim testi | Entegrasyon | Gerçek tarayıcı | Sonuç |
|---|---|---|---|---|
| Katalog | PASS | PASS | PASS | PASS · #27 düzeltmesiyle |
| Kitap detay | PASS | PASS | PASS | PASS |
| Üye hesabı | PASS | PASS | PASS | PASS |
| Ödünç talebi | PASS | FAIL | PASS | FAIL · aynı talebin farklı kopyalarla eşzamanlı onayı |
| Teslim masası | PASS | FAIL | FAIL | FAIL · talep yarışı ve gecikme filtresi |
| İade işlemi | PASS | PASS | PASS | PASS |
| Yenileme | PASS | PASS | PASS | PASS |
| Ceza | PASS | PASS | PASS | PASS |
| Katalog yönetimi | PASS | PASS | PASS | PASS · #27 düzeltmesiyle |
| Django Admin | PASS | PASS | PASS | PASS |
| Yönetici istatistikleri | PASS | PASS | PASS | PASS |
| Kapak sistemi | PASS | PASS | PASS | PASS |
| Yedekleme | PASS | PASS | NOT TESTED | PASS · CLI ve test DB |
| Öneriler | PASS | FAIL | PASS | FAIL · çoklu kategori, anahtarsız davranış güvenli |
| Sağlık kontrolleri | PASS | PASS | PASS | PASS |
| Canlı Gemini ve hedef üretim ortamı | NOT TESTED | NOT TESTED | NOT TESTED | BLOCKED · ekip sağlayıcı ve altyapı kabulü |

## Sonraki üç adım

1. #19'da aynı talebin ikinci onayını atomik olarak reddet ve PostgreSQL regresyonunu geçir. Gecikme filtresini aynı akışta düzelt.
2. #23–#27'yi incele. Birleştirmelerden sonra main üzerinde migration, iki motor tam paket ve Windows CI sonuçlarını yeniden doğrula. #21'i seed kimliği ve #15 ortak kabulüyle ayrı değerlendir.
3. Final raporuna stok hareketi, sabit tarihli vade ve ceza ekranı, Admin geçmiş koruması, Windows CI, PostgreSQL yarış çıktısı ve #25 restore kanıtını ekle. #18/#20 sağlayıcı kabulünü ve hedef yayın kontrollerini ekiple tamamla.
