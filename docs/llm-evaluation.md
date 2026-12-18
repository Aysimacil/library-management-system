# Gemini öneri kalitesi değerlendirmesi (#18)

Bu belge, öneri ekranının Gemini ile çalışan yolunu 10 Türkçe sorgu ve 1 kontrol sorgusuyla ölçer. Aynı gün üç ölçüm yapıldı:
- Ölçüm 1 mevcut talimatı ölçtü.
- Ölçüm 2 ve 3, bulunan sorunlara göre değiştirilen talimatları ölçtü.

Ham sonuçlar:
- [Ölçüm 1](evidence/llm-evaluation-20261206.json)
- [Ölçüm 2](evidence/llm-evaluation-20261206-v2.json)
- [Ölçüm 3](evidence/llm-evaluation-20261206-v3.json)

## Yöntem

- **Tarih ve model:** 6 Aralık 2026, `gemini-3.5-flash-lite`, ücretsiz katman. Her talimat sürümü bir kez çalıştırıldı.
- **Veri:** `seed_llm_catalog` ile kurulan 24 uydurma kitaplık demo kataloğu. Geliştirme veritabanında bunların yanında az sayıda başka kitap da vardı (ör. "Beyaz Diş"); bu kitaplar da aday olabildi.
- **Sorgular:** #15'teki yerel puanlama incelemesinde kullanılan 10 sorgu ve beklenen kitaplar aynen kullanıldı. Kişisel bilgi içeren sorgu yoktur.
- **Kontrol sorgusu (K):** "Şiir" sorgusu, açıklaması bilerek boş bırakılan "Rüzgârın Dili" kitabını hedefler. Bu kitap için gerekçe gösterilmemelidir.
- **Çalıştırma:** `python manage.py evaluate_recommendations --live --user-id <id> --output <dosya>`.
  - Her sorgu, uygulamanın gerçek yolu olan `ai_recommend()` üzerinden çalışır; kota, yanıt şeması ve kimlik doğrulaması dahildir.
  - Sorgular arasında 13 sn beklenir (dakikada 5 çağrı sınırı).
  - Komut, sağlayıcının ham yanıtındaki kimlikleri de sayar. Böylece uygulamanın elediği katalog dışı kimlikler de görünür.
  - Üye başına günlük 20 çağrı sınırı nedeniyle her ölçüm farklı bir geliştirme hesabıyla yapıldı.

### Ölçütler

| Ölçüt | Tanım |
|---|---|
| Uygunluk | Beklenen kitabın sonuçlardaki sırası; diğer önerilerin konuya uyumu (elle değerlendirme). |
| Gerekçenin sadakati | Gerekçe yalnız kitabın katalog bilgilerine mi dayanıyor (uydurma var mı, elle kontrol)? Açıklamayı kopyalıyor mu? Kopyalama, gerekçe ile açıklama arasındaki `difflib` benzerlik oranıyla (0–1) ölçüldü. |
| Yanıt süresi | `ai_recommend()` çağrısının toplam süresi (yerel sorgu ve ağ dahil). |
| Hata | Uygulamanın sınıflandırdığı hata türü (`timeout`, `quota`, `bad_response` vb.). |
| Katalog dışı kimlik | Sağlayıcının, kendisine gönderilen aday listesinde olmayan kitap kimliği döndürmesi. |

## Talimat sürümleri

| Sürüm | Talimatta ne değişti? |
|---|---|
| Ölçüm 1 | #20'deki ilk talimat. Adaylarla birlikte yerel eşleşme puanı (`match_score`) gönderiliyor; "okurun güvenli seçimleri" ifadesi var. |
| Ölçüm 2 | `match_score` kaldırıldı. Sistem terimleri yasaklandı, Türkçe karakter istendi, zayıf eşleşmeler yasaklandı. "Yalnız açıklamadaki bilgileri kullan" kuralı sıkı yazıldı. |
| Ölçüm 3 | Ölçüm 2'ye ek olarak: gerekçenin okurun isteğiyle kitabı bağlaması istendi ve örnek biçim verildi. Açıklamadan dört kelimeden uzun alıntı yasaklandı. "En az bir kitap seç" kuralı ve şemada `minItems: 1` eklendi. |

## Karşılaştırma

| Ölçüt | Ölçüm 1 | Ölçüm 2 | Ölçüm 3 |
|---|---|---|---|
| Beklenen kitap ilk sırada | **10/10** | 9/10 | 8/10 |
| Beklenen kitap sonuçlarda | **10/10** | 9/10 | 9/10 |
| Hata | **0** | 1 (`bad_response`) | **0** |
| Katalog dışı kimlik (ham yanıt) | 0 | 0 | 0 |
| Gerekçe–açıklama benzerliği, ortalama (aralık) | 0,42 (0,07–0,70) | 0,84 (0,60–1,00) | **0,33 (0,20–0,48)** |
| Sistem terimi sızan gerekçe | 6 | **0** | **0** |
| Türkçe karakteri bozuk gerekçe | 3 | **0** | **0** |
| Açıkça uydurma ayrıntı | 1 ("astroloji") | 0 | 0 |
| Ortalama yanıt süresi | 1,0 sn | 0,9 sn | 1,0 sn |
| Kontrol sorgusu (boş açıklama → boş gerekçe) | ✔ | ✔ | ✔ |

## Ölçüm 3 sonuçları (son talimat)

| # | Sorgu | Beklenen | Sıra | Süre (sn) | Öneriler (benzerlik) | Değerlendirme |
|---:|---|---|---:|---:|---|---|
| 1 | Astronomiye başlamak istiyorum | Gece Göğüne Giriş | 1 | 1,06 | Gece Göğüne Giriş (0,33) | Doğru. Gerekçe okurun başlangıç düzeyine bağlanmış. |
| 2 | Süpernova ve yıldız evrimi | Yıldızların Ömrü | 2 | 0,98 | Gece Göğüne Giriş (0,28), Yıldızların Ömrü (0,20) | Sıra hatası: giriş kitabı ilk sıraya kondu. İkinci gerekçe, okurun söylemediği bir tercihi ("derinlemesine teorik inceleme aradığın için") varsayıyor. |
| 3 | Python öğrenmek istiyorum | Python ile İlk Adım | 1 | 0,91 | Python ile İlk Adım (0,41) | Doğru. |
| 4 | Veri yapıları ve algoritmalar | Veri Yapıları Atölyesi | 1 | 0,81 | Veri Yapıları Atölyesi (0,22) | Doğru. "pratik yaparak" ifadesi başlıktaki "Atölye" kelimesinden çıkarım. |
| 5 | Yapay zekâ öğrenmek istiyorum | Makine Öğrenmesine Merhaba | 1 | 1,14 | Makine Öğrenmesine Merhaba (0,42), Son Robotun Günlüğü (0,25), Teknoloji ve Ahlak (0,48) | Doğru; üç öneri de konuyla ilgili. |
| 6 | Şifreleme ve ağ güvenliği | Güvenli Ağlar | 1 | 1,02 | Güvenli Ağlar (0,27) | Doğru. |
| 7 | Tarih romanı okumak istiyorum | Surların Ardında | 1 | 1,10 | Surların Ardında (0,27), Anadolu'nun Eski Yolları (0,44), Cumhuriyet'in İlk Öğretmenleri (0,29) | Sıra doğru. "sanat dünyası" ifadesi açıklamadaki "hattat" kelimesinden çıkarım. |
| 8 | Polisiye cinayet romanı | Saat Kulesi Cinayeti | 1 | 1,07 | Saat Kulesi Cinayeti (0,34), Kayıp Tablo (0,41) | Doğru. Ölçüm 1'deki ilgisiz "Beyaz Diş" artık önerilmiyor. |
| 9 | İklim değişikliği | İklim Defteri | 1 | 0,90 | İklim Defteri (0,25) | Doğru. |
| 10 | Çocuklar için matematik | Sayılar Ormanı | — | 0,99 | Makine Öğrenmesine Merhaba (0,42) | **Başarısız.** Beklenen çocuk kitabı seçilmedi; yerine yetişkinlere yönelik bir kitap önerildi. |
| K | Şiir | Rüzgârın Dili | 1 | 0,84 | Rüzgârın Dili (gerekçe boş) | Beklendiği gibi. |

## Bulgular

**Her üç ölçümde de sağlanan**
- Sağlayıcı hiç katalog dışı kimlik döndürmedi. Döndürseydi uygulama bu kimlikleri eliyor; bu davranış birim testle doğrulanmıştır.
- Açıklaması olmayan kitap için gerekçe gösterilmedi.
- Bütün yanıtlar 1,3 sn'nin altında geldi; uygulamanın zaman aşımı sınırı 10 sn.

**Ölçüm 1 → 2: Sızıntı düzeldi, kopyalama arttı**
- Talimattaki "güvenli seçimler" ifadesi ve `match_score` alanı kaldırılınca gerekçelerdeki "maç skoru" ve "güvenli tercih" ifadeleri kayboldu. Türkçe karakter sorunu ve "astroloji" uydurması da görülmedi.
- "Yalnız açıklamadaki bilgileri kullan" kuralı, modelin açıklamayı neredeyse aynen kopyalamasına yol açtı (ortalama benzerlik 0,84, en yüksek 1,00). #20'nin "neden uygun" hedefinden geri adım oldu.
- 2. sorgu `bad_response` ile sonuçlandı. Komut o sırada hatanın alt nedenini kaydetmiyordu; bu nedenle sonraki ölçüm için `provider_error` alanı eklendi.

**Ölçüm 2 → 3: Gerekçeler düzeldi, seçim zayıfladı**
- Gerekçeler kopya olmaktan çıktı (ortalama benzerlik 0,33) ve okurun isteğine bağlanan cümlelere dönüştü.
- Seçim ve sıralama zayıfladı: 2. sorguda sıra hatası oldu, 10. sorguda beklenen kitap seçilmedi. Ölçüm 1'de bu iki sorgu doğruydu. En olası sebep, Ölçüm 2'de kaldırılan yerel eşleşme puanının modelin seçimine yardım ediyor olmasıdır.
- Bazı gerekçeler genel veya süslü bir dille yazıldı. Ayrıca bazıları okurun söylemediği bir tercihi varsayıyor (2. sorgu).

## Ölçüm sonrası yapılan değişiklik

Seçimdeki sıra hatasına karşı, Gemini'nin seçtiği kitaplar artık ekranda **yerel puanlama sırasına göre** gösteriliyor. Gemini hangi kitapların gösterileceğini seçip gerekçeyi yazıyor; sırayı ise deterministik yerel puanlama belirliyor.
- Bu değişiklik 2. sorgudaki gibi sıra hatalarını giderir: o sorguda "Yıldızların Ömrü" yerel puanlamada ilk sıradadır.
- Değişiklik birim testle doğrulandı (`test_gemini_picks_are_shown_in_local_ranking_order`) ama canlı olarak ölçülmedi; günlük çağrı sınırı doldu.
- 10. sorgudaki gibi beklenen kitabın hiç seçilmemesini bu değişiklik çözmez.

## Bilinen sorunlar ve sonraki adımlar

1. **Seçim kalitesi:** Yerel sıra bilgisi, gerekçeye sızmayacak nötr bir alanla (ör. `local_rank`) tekrar gönderilmeli. Talimata, ilk sıradaki adayın yalnız açıkça uygunsuzsa atlanabileceği yazılmalı. Sonra aynı 10 sorgu tekrar ölçülmeli.
2. **Varsayılan tercihler:** Gerekçenin, okurun belirtmediği tercihleri (ör. "teorik inceleme aradığın için") varsaymaması talimatta ayrıca istenmeli.
3. **Yerel puanlama:** Kısmi eşleşmeler (ör. "ağ" → "Yağmur", "veri" → "verilerle") gereksiz adaylar getiriyor. Bu sorun #15'te de belirtildi.

## Sınırlar

- Her talimat sürümü 10 sorguyla ve tek kez ölçüldü. Model deterministik değildir; aynı talimat farklı gerekçe ve seçim verebilir. Sürümler arasındaki 1–2 sorguluk farkların bir kısmı rastlantısal olabilir.
- Veri seti uydurma ve küçüktür (24 demo kitap). Gerçek bir katalogda aday sayısı ve belirsizlik daha fazladır.
- Uygunluk ve uydurma değerlendirmesi tek kişi tarafından elle yapılmıştır.
- Ücretsiz katmanın kota ve gecikme davranışı ücretli katmandan farklı olabilir.

## Değerlendirmeden sonraki değişiklik: Türkçe ekler

Ölçümler sırasında yerel arama kelimeleri olduğu gibi eşleştiriyordu. Bu yüzden "robotlar" sorgusu "Son Robotun Günlüğü" kitabını bulamıyor, aday çıkmadığı için öneri ekranı boş kalıyordu. Sonradan yerel aramaya yaygın Türkçe ekleri (-lar/-ler, -ın/-in, -da/-de, -la/-le gibi) atan basit bir kök bulma eklendi. Kök en az dört harf kalacak şekilde kesilir. Artık "robot", "robotlar" ve "robotlarla ilgili" aynı kitabı; "kedi" ve "kediler" aynı kitapları bulur.

Değişiklikten sonra 10 sorgunun hepsinde beklenen kitap yerel sıralamada yine ilk sıradadır. Yalnız ikinci ve üçüncü adaylar bazı sorgularda değişti; örneğin "romanı" kelimesi artık "Roman" kategorisini de eşleştirir. Yukarıdaki canlı ölçümler bu değişiklikten önce yapılmıştır ve yeniden çalıştırılmamıştır.
