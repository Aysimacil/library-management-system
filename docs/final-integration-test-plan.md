# CEN317 final entegrasyon test planı

2 Aralık 2026. Bu plan katalog, hesap, dolaşım, yönetim, öneriler ve çalıştırma ortamının ders teslimine uygunluğunu ölçer. Temel akışlarda form gönderimi, kalıcı veri ve kullanıcıya gösterilen sonuç birlikte gözlemlenir.

## Karşılaştırma ve ortam

Önce güncel `origin/main` çalıştırılır. Sonra açık #23–#26 değişiklikleri tek bir yerel test dalında uygulanır. Zaten birleşmiş değişiklik varsa dalda yeniden uygulanmaz. #21'in seed değişikliği bu test tabanının dışındadır. Şüpheli her davranış özgün main ve birleşik dalda aynı verilerle karşılaştırılır.

- İzole macOS ortamında Python 3.12 ve projenin sanal ortamı kullanılır. SQLite dosyası, PostgreSQL kümesi ve medya kökleri yalnız prova için oluşturulur. Sunucu ayrı localhost portunda çalışır.
- SQLite ve PostgreSQL tam Django testleri, sistem kontrolü, migration dry-run ve test veritabanında migration çalıştırılır. PostgreSQL eşzamanlılığı gerçek ayrı bağlantılarla test edilir.
- Gerçek Chrome ile masaüstü ve mobil genişlikler, form etiketleri, Türkçe metin, hata ekranları ve klavye gezinmesi kontrol edilir. Test günü uygulama sürecinde sabitlenir. İşletim sisteminin saati kullanılmaya devam eder.
- Sağlayıcı çağrıları taklit edilir. Anahtarsız kullanıcı davranışı ayrıca kontrol edilir. Windows çalışmaları için #24'ün CI kanıtı referans alınır. Windows'u etkileyen kod değişirse yeni koşu gerekir.

## Senaryolar ve geçiş ölçütleri

| Senaryo | Yapay veri ve işlem | Geçiş ölçütü |
|---|---|---|
| A · Üye | İki üye, birden fazla yazar ve kategori, müsait ve tükenmiş kopya. Giriş, arama, filtre, detay, talep, profil, çıkış | Doğru başlık ve stok görünür. Yinelenen talep ikinci kayıt yaratmaz. Yetkisiz ve hatalı istekler veri değiştirmez. Başka üyenin geçmişi görünmez. |
| B · Görevli | Bir kitaba 3 kopya. İki üye için iki teslim ve iki iade. Demirbaş araması | Stok 3 → 2 → 1 → 2 → 3. Açık ödünç, tarih, üye ve kopya ilişkileri ekranda ve DB'de eşleşir. Çifte teslim reddedilir. |
| C · Yenileme ve ceza | Sabit saat, ek kapalı gün, hafta sonu, yeni ödünç ve 20 günden eski gecikme | Üç aktif ödünç sınırı ve bir kez uzatma uygulanır. İlk açık gün doğru hesaplanır. İadede günlük 5 TL, üst sınır 100 TL. Ödeme zamanı ve görevli kaydı korunur. |
| D · Katalog yönetimi | Personel ve yönetici, iki yazar/kategori, geçerli/geçersiz ISBN, iki yapay PNG | Kitap/kopya ekleme ve düzenleme, Türkçe arama, ISBN ve demirbaş tekrarı. Kapak ekleme/değiştirme/temizleme. #23 sonrası geçmişli kimlik ve bağlı tanımlar korunur. Bağı olmayan tanımlar silinir. |
| E · Yetkiler | Anonim, üye, görevli, yönetici. Profil, yönetim, değişiklik endpoint'leri ve komut yüzeyi | Durum kodu ve DB farkı ayrı kaydedilir. Kişisel geçmiş sahibine aittir. Backup/restore işletim sistemi ve DB erişimi gerektiren CLI komutlarıdır. |
| F · Eşzamanlılık | Ayrı PostgreSQL bağlantıları, aynı kopya ve talep | İki teslim, iade–teslim, raf–teslim ve aynı talebin iki kez onayı sırasında en çok bir açık ödünç, doğru stok ve kaybolmayan raf güncellemesi. |
| G · Kapak ve backup | Geçerli, değiştirilen ve geçersiz kapak. Mevcut yedek testleri | DB kapağı ve JPEG türü eşleşir. Eski dosya ve kuyruk doğru temizlenir. Başarısız işlem kalıcı bozuk medya bırakmaz. #24 ve #25 kanıtları bağlanır. |
| H · Öneriler | Yerel katalog ve taklit sağlayıcı. Filtre, boş sorgu, anahtarsız ve hatalı yanıt | Uygun yerel adaylar seçilir. Katalog dışı kimlikler görünmez. Anahtarsız ve hatalı istekler güvenli mesajla karşılanır. |

Sağlık uç noktaları sağlıklı ve eksik bağımlılık durumlarında karşılaştırılır. Yapay, küçük ve genişletilmiş katalogda liste, arama, filtre, detay, demirbaş ve istatistik için sorgu sayısı ve yanıt süresi kaydedilir. Bulgular P0–P3 olarak sınıflandırılır. Kritik veri bütünlüğü ve yetki ihlali kabulü durdurur. Temel akışlar sağlamsa açık koşullar sonuç raporunda belirtilir.
