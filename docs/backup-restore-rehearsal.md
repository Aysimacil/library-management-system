# PostgreSQL yedekleme ve geri yükleme provası

[Issue #14](https://github.com/Aysimacil/library-management-system/issues/14) kapsamında 1 Aralık 2026'da uygulamanın `48456a4cfa9736b04de006ec0ef4b206ac73d805` sürümüyle sentetik veri geri yüklendi. Başlangıç 23.38.22, bitiş 23.38.25, süre 3 saniye (Türkiye saati, UTC+3). `pg_restore` tek başına 0,04 saniye sürdü. Ölçüm küçük prova veri setine aittir. [Terminal kaydı](evidence/backup-restore-issue14.txt).

Ortam macOS 27.0.1 arm64, Python 3.12.16, Django 6.1.2, psycopg 3.3.8 ve PostgreSQL 18.7 idi. `pg_dump` ile `pg_restore` 18.7 kullanıldı. Başlangıç ve hedef veritabanları ayrı bir geçici PostgreSQL kümesinde, yalnız yerel Unix soketiyle oluşturuldu. Hedefte import öncesi public tablo sayısı 0 olarak doğrulandı.

## İşlem

1. Kaynakta `migrate --noinput` ve `sync_library_roles` çalıştırıldı. Sentetik kitaplar, ilişkiler, kopyalar, üyeler, ödünçler ve cezalar oluşturuldu. Kaynakta bir kapak yayımlandı. İkinci görselin yayın adımında kontrollü hata oluşturularak bir `WRITE` kaydı kuyrukta bırakıldı.
2. Kaynak ayarları ve medya köküyle `python manage.py backup_library --output "$archive"` çalıştırıldı. Kaynak envanterinde ilişki kimlikleri, ödünç tarihleri, tarife, ödeme bilgileri, stok ve görsel hash'leri kaydedildi.
3. `python manage.py restore_library_backup --archive "$archive" --target "$offline"` arşivi yeni bir dizinde doğrulayıp açtı. Hedef PostgreSQL veritabanı bu adımın ardından hâlâ boştu.
4. `pg_restore --exit-on-error --no-owner --no-acl --host "$socket" --port "$port" --username "$qa_user" --dbname "$target_db" "$offline/database.dump"` dump'ı hedefe yükledi.
5. Uygulama ayrı hedef veritabanı ve çıkarılmış medya köküyle açıldı. `manage.py check` geçti ve `manage.py migrate --plan` bekleyen işlem göstermedi. Kaynak ve hedefin sıralı JSON envanterleri birebir eşleşti.

Komut sözleşmesi ve ortam ayarları [üretim belgesinde](production.md) kayıtlıdır.

## Kaynak ve hedef karşılaştırması

Hedef sütunu, PostgreSQL importundan sonra ve kuyruk yeniden çalıştırılmadan önce ölçüldü.

| Kontrol | Yedek öncesi | Restore sonrası | Sonuç |
|---|---:|---:|---|
| Kitap | 3 | 3 | Eşleşti |
| Fiziksel kopya | 4 | 4 | Eşleşti |
| Yazar | 3 | 3 | Eşleşti |
| Kategori | 3 | 3 | Eşleşti |
| Aktif ödünç | 1 | 1 | Eşleşti |
| İade edilmiş ödünç | 2 | 2 | Eşleşti |
| Ceza | 2 | 2 | Eşleşti |
| Ödenmiş ceza | 1 | 1 | Eşleşti |
| Kapak dosyası | 1 | 1 | Eşleşti |
| Bekleyen kapak işlemi | 1 | 1 | Eşleşti |
| Uygulanan migration | 26 | 26 | Eşleşti |

- Dört kitap–yazar ve üç kitap–kategori bağlantısı hedefte aynı kitap ve tanım kimliklerine bağlı kaldı. Dört kopyadan `RESTORE-QA-01` ödünçte, diğer üçü müsaitti. Müsait/toplam stok Gök Atlası için 1/2, Kent Arşivi ve Nehir Romanı için 1/1 idi.
- Ödünç kayıtlarının üye ve kopya kimlikleri, teslim, vade ve iade zamanları ile tarife değerleri eşleşti. Teslimle tamamlanan talep aynı ödünç kaydına bağlı kaldı. İkinci ödüncün 10,00 TL cezası açık, üçüncü ödüncün 25,00 TL cezası ödenmişti. Ödeme zamanı ve işlemi kaydeden sentetik görevli bağlantısı aynıydı.
- Fiziksel JPEG'in SHA-256 özeti kaynakta, manifestte ve hedefte `efcee969cb0d2aaaa48f2306e86e5659832152a43046be5e91fac8b45e6a72ee` idi. Bekleyen `WRITE` içeriğinin SHA-256 özeti `de38c694223659edfbfc577a34d798e4b6a83b73cf61c238e579e61f227c48ba` idi ve veri tabanı kopyasında korundu.
- Hedef uygulamanın canlılık, hazır olma ve katalog istekleri HTTP 200 döndürdü. Her iki JPEG de HTTP 200 döndürdü ve indirilen baytların SHA-256 değerleri envanterle eşleşti. İkinci JPEG yeniden yayın öncesi kuyruktan sunuldu.
- Hedefte `process_cover_operations` bir işlem tamamladı. Kuyruk 1 → 0, fiziksel kapak sayısı 1 → 2 oldu. Yeni dosya, kuyruktaki orijinal JPEG ile aynı SHA-256 değerine sahipti. Katalog ve dolaşım envanteri aynı kaldı.

Terminaldeki `cover_publish_retry_required` kaydı, kaynakta bekleyen işlem oluşturmak için tetiklenen beklenen uyarıdır. Prova geçici geliştirme profilinde tamamlandı. Canlı ortama geçiş yapılmadı. Yedek arşivi, dump ve sentetik veritabanları prova dizininde tutuldu.
