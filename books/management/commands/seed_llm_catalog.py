from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from books.models import Author, Book, BookCopy, Category

MARKER = "Yapay zekâ önerisi demosu için uydurma yazar."

# Kurgusal kitaplar: (başlık, yazar, kategoriler, yıl, açıklama)
BOOKS = [
    ("Gece Göğüne Giriş", "Selin Örnekoğlu", ["Astronomi", "Bilim"], 2018,
     "Astronomiye yeni başlayanlar için takımyıldızları, gezegenleri ve teleskop seçimini sade bir dille anlatır."),
    ("Yıldızların Ömrü", "Selin Örnekoğlu", ["Astronomi", "Bilim"], 2021,
     "Yıldızların doğuşundan süpernovaya uzanan evrimini ileri düzeyde, astrofizik denklemleriyle inceler."),
    ("Mars'ta İlk Kış", "Kerem Kurgulu", ["Bilim Kurgu"], 2020,
     "Mars kolonisinde enerjisi tükenen bir ekibin uzay yolculuğunu ve hayatta kalma çabasını konu alan roman."),
    ("Son Robotun Günlüğü", "Kerem Kurgulu", ["Bilim Kurgu"], 2023,
     "Terk edilmiş bir şehirde uyanan robot, yapay zekâ ve bilinç üzerine sorular sorar."),
    ("Python ile İlk Adım", "Derya Denemeci", ["Bilgisayar"], 2022,
     "Programlamaya yeni başlayanlara Python dilinde değişkenleri, döngüleri ve küçük projeleri öğretir."),
    ("Veri Yapıları Atölyesi", "Derya Denemeci", ["Bilgisayar"], 2019,
     "Ağaç, çizge ve karma tabloları algoritma analiziyle ele alan ileri düzey programlama kitabı."),
    ("Makine Öğrenmesine Merhaba", "Onur Taslak", ["Bilgisayar", "Bilim"], 2024,
     "Yapay zekâ ve makine öğrenmesinin temel kavramlarını matematik korkusu olanlar için örneklerle açıklar."),
    ("Güvenli Ağlar", "Onur Taslak", ["Bilgisayar"], 2021,
     "Bilgisayar ağlarında güvenlik, şifreleme ve saldırı tespiti konularını uygulamalı olarak inceler."),
    ("Surların Ardında", "Nihan Hayali", ["Tarih", "Roman"], 2017,
     "Osmanlı döneminde İstanbul surlarının yakınında yaşayan bir hattatın hikâyesini anlatan tarih romanı."),
    ("Anadolu'nun Eski Yolları", "Nihan Hayali", ["Tarih"], 2016,
     "Hititlerden Selçuklulara Anadolu tarihini ticaret yolları ve kervansaraylar üzerinden anlatır."),
    ("Cumhuriyet'in İlk Öğretmenleri", "Mert Varsayım", ["Tarih"], 2023,
     "Cumhuriyet döneminde köylere giden öğretmenlerin eğitim mücadelesini inceler."),
    ("Saat Kulesi Cinayeti", "Ece Uydurma", ["Polisiye"], 2019,
     "Küçük bir kasabada saat kulesinde işlenen cinayeti çözmeye çalışan dedektifin polisiye romanı."),
    ("Kayıp Tablo", "Ece Uydurma", ["Polisiye"], 2022,
     "Bir müzeden çalınan tablonun izini süren komiserin gerilim dolu soruşturması."),
    ("Zihnin Haritası", "Aslı Temsilî", ["Psikoloji"], 2020,
     "Bellek, dikkat ve duygu konularını psikolojiye yeni başlayanlar için günlük örneklerle açıklar."),
    ("Kaygıyla Yaşamak", "Aslı Temsilî", ["Psikoloji"], 2021,
     "Kaygı ve stres ile başa çıkma yöntemlerini anlatan, alıştırmalar içeren psikoloji kitabı."),
    ("Soruların Peşinde", "Baran Kurmaca", ["Felsefe"], 2018,
     "Bilgi, ahlak ve özgürlük üzerine felsefe tarihinin temel sorularına giriş niteliğinde bir kitap."),
    ("Teknoloji ve Ahlak", "Baran Kurmaca", ["Felsefe", "Bilgisayar"], 2024,
     "Yapay zekâ çağında sorumluluk, mahremiyet ve etik tartışmalarını ileri düzeyde ele alır."),
    ("Ormanın Sessizliği", "Yağmur Misal", ["Doğa"], 2017,
     "Orman ekosistemini, ağaçların iletişimini ve yaban hayatını anlatan doğa kitabı."),
    ("İklim Defteri", "Yağmur Misal", ["Doğa", "Bilim"], 2023,
     "İklim değişikliğinin nedenlerini, çevre üzerindeki etkilerini ve çözüm yollarını verilerle açıklar."),
    ("Limonlu Yaz", "Pelin Tasarı", ["Roman"], 2015,
     "Ege'de bir yaz boyunca yeniden karşılaşan iki arkadaşın aşk ve dostluk hikâyesini anlatan roman."),
    ("Uzak İstasyon", "Pelin Tasarı", ["Roman"], 2020,
     "Trenini kaçıran bir kadının ailesiyle ve geçmişiyle yüzleşmesini anlatan roman."),
    ("Denizci Kedi Pati", "Can Örneksel", ["Çocuk"], 2021,
     "Gemide yaşayan kedi Pati'nin denizdeki maceralarını anlatan, dostluk temalı çocuk kitabı."),
    ("Sayılar Ormanı", "Can Örneksel", ["Çocuk"], 2022,
     "Çocuklara toplama ve çıkarmayı bir orman macerasıyla öğreten eğlenceli matematik kitabı."),
    # Açıklaması bilerek boş: özet uydurulmadığını denetlemek için.
    ("Rüzgârın Dili", "Can Örneksel", ["Şiir"], 2014, ""),
]


CODE_PREFIX = "DEMO-LLM-"


class Command(BaseCommand):
    """Demo kataloğunu tek seferde kurar.

    Kimlik başlıktan veya demirbaş kodundan değil, MARKER biyografili uydurma
    yazarlardan çıkarılır. Bu yazarlar yalnız bu komutla oluşur ve kitaplara
    PROTECT ile bağlıdır. Kurulumdan sonra personel başlığı, kodu veya
    açıklamayı değiştirse de komut hiçbir şey eklemez ve hata vermez.

    Aynı adlı gerçek bir yazar varsa ona dokunulmaz. Demo kitaplar ayrı,
    MARKER biyografili yazar satırına bağlanır; uydurma bir kitap gerçek bir
    kişiye bağlanmasın diye bu ikinci satır bilerek oluşturulur.
    Kategoriler adla paylaşılır; mevcut kategorinin alanları değişmez.
    """

    help = "Öneri denemeleri için açıklamalı, uydurma demo kataloğunu bir kez kurar."

    @transaction.atomic
    def handle(self, *args, **options):
        if settings.PRODUCTION:
            raise CommandError("Bu komut yalnız yerel geliştirme içindir.")
        if Book.objects.filter(authors__biography=MARKER).exists():
            self.stdout.write("Demo kataloğu zaten kurulu; hiçbir şey eklenmedi.")
            return
        taken = list(BookCopy.objects.filter(inventory_code__startswith=CODE_PREFIX)
                     .values_list("inventory_code", flat=True)[:5])
        if taken:
            raise CommandError(
                f"{', '.join(taken)} demirbaş kodu demo dışı bir kayıtta kullanılıyor; hiçbir şey eklenmedi."
            )
        authors = {}
        for number, (title, writer, genres, year, description) in enumerate(BOOKS, start=1):
            if writer not in authors:
                authors[writer] = Author.objects.create(name=writer, biography=MARKER)
            book = Book.objects.create(title=title, publication_year=year, description=description)
            book.authors.add(authors[writer])
            for genre in genres:
                book.categories.add(Category.objects.get_or_create(name=genre)[0])
            BookCopy.objects.create(book=book, inventory_code=f"{CODE_PREFIX}{number:02}", shelf_location="DEMO")
        self.stdout.write(f"Demo kataloğu kuruldu: {len(BOOKS)} kitap.")
