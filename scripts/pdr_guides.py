"""PDR bölümü, çalışma alanları ve maaş rehberlerinin içeriği (build_career_pages.py üretir).

Sayılar data/pdr-programs-2026.json içindeki resmî ÖSYM tablolarından hesaplanır.
approxRank2026: taban puanın ÖSYM'nin 2026 yerleştirme puanı dağılımındaki yaklaşık yeri; resmî sıra değildir.
"""
from html import escape as E
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
REVIEWED = '2026-12-27'
SRC = {
    'puan': ('https://www.osym.gov.tr/2026-yks-yerlestirme-sonuclarina-iliskin-sayisal-bilgiler', 'ÖSYM · 2026-YKS yerleştirme sonuçları, en küçük ve en büyük puanlar'),
    'kilavuz': ('https://osym.gov.tr/2026-yuksekogretim-kurumlari-sinavi-yks-yuksekogretim-programlari-ve-kontenjanlari-kilavuzu', 'ÖSYM · 2026 Programlar ve Kontenjanlar Kılavuzu'),
    'dagilim': ('https://dokuman.osym.gov.tr/pdfdokuman/2026/YKS/SB/sayisal_ykdd21072026.pdf', 'ÖSYM · 2026-YKS puan dağılımı'),
    'atlas': ('https://yokatlas.yok.gov.tr/lisans-anasayfa.php', 'YÖK Atlas · lisans programları'),
    'akademi': ('https://personel.meb.gov.tr/www/milli-egitim-akademisi-ogretmenlik-meslegine-hazirlik-egitimi-basvuru-ve-kayit-duyurusu-kasim-2026/icerik/1785/tr', 'MEB · Hazırlık eğitimi başvuru duyurusu, Kasım 2026'),
    'yonetmelik': ('https://akademi.meb.gov.tr/meb_iys_dosyalar/2026_04/69d373065ed38866397105_Haz%C4%B1rl%C4%B1k_E%C4%9Fitimi_Y%C3%B6netmeli%C4%9Fi.pdf', 'MEB · Öğretmenlik Mesleğine Hazırlık Eğitimi Yönetmeliği (17 Mart 2026)'),
    'ags': ('https://dokuman.osym.gov.tr/web/2026/8/2026-meb-ags-sinav-sonuclarina-liskin-sayisal-bilgiler-3p3l3d-31125057.pdf', 'ÖSYM · 2026-MEB-AGS sayısal bilgiler'),
    'surec': ('https://egitimajansi.com/haber/milli-egitim-akademisinin-usul-ve-esaslari-resmi-gazetede-haberi-87849h.html', 'Eğitim Ajansı · Akademi sonrası sözleşmeli görev ve kadroya geçiş'),
    'ashb': ('https://www.aile.gov.tr/media/314784/1-680_sozlesmeli_personel_alim-ilani_2026_2.pdf', 'Aile ve Sosyal Hizmetler Bakanlığı · 680 sözleşmeli personel ilanı, Mayıs 2026'),
    'adalet': ('https://pgm.adalet.gov.tr/Home/SayfaDetay/406-kadrolu-psikolog-pedagog-sosyal-calismaci-alim-ilani30112022082401', 'Adalet Bakanlığı · Psikolog, pedagog ve sosyal çalışmacı ilanı, 2022'),
    'aile': ('https://www.aktuelpsikoloji.com/aile-danisma-merkezleri-yonetmeligi-7-kasim-2026-21576h.htm', 'Aktüel Psikoloji · Aile Danışma Merkezleri Yönetmeliği, 7 Kasım 2026'),
    'ekders': ('https://personel.meb.gov.tr/meb_iys_dosyalar/2026_07/6a564f36a1fa1873525434_2026_KARAR.pdf', 'MEB · Yönetici ve öğretmenlerin ders ve ek ders saatlerine ilişkin Karar'),
    'maas1': ('https://kadimhukuk.com.tr/makale/ogretmen-maaslari-ne-kadar/', 'Kadim Hukuk · Öğretmen maaşları, Temmuz–Aralık 2026 (hesaplama)'),
    'maas2': ('https://memurmaaslari.com/meslekler/rehber-ogretmen', 'Memur Maaşları · Rehber öğretmen (hesaplama)'),
}


def number(value):
    return f'{value:,}'.replace(',', '.')


def score(value):
    return f'{value:.2f}'.replace('.', ',')


def section(ident, title, body):
    return f'<section id="{ident}"><h2>{E(title)}</h2>{body}</section>'


def p(*rows):
    return ''.join(f'<p>{row}</p>' for row in rows)


def ul(*rows, tag='ul'):
    return f'<{tag}>' + ''.join(f'<li>{row}</li>' for row in rows) + f'</{tag}>'


def sources(*keys):
    return section('kaynaklar', 'Kaynaklar', ul(*(f'<a href="{E(SRC[k][0])}" target="_blank" rel="noopener noreferrer">{E(SRC[k][1])} ↗</a>' for k in keys)))


def table(caption, head, rows):
    return ('<div class="career-table-wrap" tabindex="0" role="region" aria-label="' + E(caption) + '"><table class="career-table"><caption>' + E(caption) + '</caption><thead><tr>'
            + ''.join(f'<th scope="col">{E(h)}</th>' for h in head) + '</tr></thead><tbody>'
            + ''.join('<tr>' + ''.join(f'<td>{E(c)}</td>' for c in row) + '</tr>' for row in rows) + '</tbody></table></div>')


def programs():
    rows = json.loads((ROOT / 'data/pdr-programs-2026.json').read_text(encoding='utf-8'))
    assert len({r['code'] for r in rows}) == len(rows), 'Yinelenen program kodu'
    for r in rows:
        assert r['type'] in ('DEVLET', 'VAKIF', 'KKTC', 'YURTDISI KAMU', 'YURTDISI VAKIF'), r['code']
        assert (r['min2026'] is None) == (r['approxRank2026'] is None), r['code']
    return rows


def rank_row(r, name):
    return [name, number(r['quota']), score(r['min2026']), '≈ ' + number(r['approxRank2026']), number(r['rank2025']) if r['rank2025'] else '—']


def department():
    rows = programs()
    state = sorted((r for r in rows if r['type'] == 'DEVLET'), key=lambda r: -r['min2026'])
    private = [r for r in rows if r['type'] == 'VAKIF']
    cyprus = [r for r in rows if r['type'] == 'KKTC']
    abroad = [r for r in rows if r['type'].startswith('YURTDISI')]
    count = lambda group: number(sum(r['quota'] for r in group))
    unis = len({r['university'] for r in state})
    top, last = state[0], state[-1]
    under = lambda n: sum(r['approxRank2026'] <= n for r in state)
    grant = sorted((r for r in private if '(Burslu)' in r['program']), key=lambda r: -r['min2026'])
    half = [r for r in private if '%50' in r['program']]
    head = ['Üniversite', 'Kontenjan', '2026 taban puan', '2026 yaklaşık sıra', '2025 başarı sırası']

    def label(r):
        # İki ayrı fakültede program açan üniversite, fakülte adıyla ayrılır.
        same = sum(s['university'] == r['university'] for s in state) > 1
        return r['university'] + (' · ' + r['faculty'] if same else '') + (' · İngilizce' if '(İngilizce)' in r['program'] else '')

    body = section('nedir', 'PDR bölümü nedir?', p(
        'PDR, “Psikolojik Danışmanlık ve Rehberlik” sözcüklerinin kısaltmasıdır. Üniversitedeki resmî adı Rehberlik ve Psikolojik Danışmanlık olan dört yıllık bir lisans bölümüdür. Öğrencilere psikolojik danışma, gelişim, bireyi tanıma, okul rehberliği ve kariyer danışmanlığı öğretilir.',
        'Mezunların büyük bölümü okullarda rehber öğretmen olarak çalışmayı hedefler. Psikoloji ile karıştırılsa da iki ayrı bölümdür: PDR eğitim fakültelerinde okutulur ve okul ortamına ağırlık verir. Derslerin yıllara dağılımı için <a href="/pdr-ogrencileri/pdr-bolumu-dersleri/">PDR bölümü dersleri</a> sayfasına bakabilirsiniz.'))
    body += section('fakulte', 'PDR hangi fakültede?', p(
        f'PDR, eğitim fakültesi bölümüdür. 2026’da devlet üniversitelerindeki {len(state)} PDR programının tamamı bir eğitim fakültesine ya da eğitim bilimleri fakültesine bağlıdır.',
        'Ankara Üniversitesi ve İstanbul Medeniyet Üniversitesinde fakültenin adı Eğitim Bilimleri Fakültesidir. Bazı üniversitelerde fakülte ana kampüste değil, ilçededir. Manisa Celâl Bayar’da Demirci, Zonguldak Bülent Ecevit’te Ereğli, Recep Tayyip Erdoğan’da Çayeli buna örnektir. Tercihten önce fakültenin ilçesine de bakın.'))
    body += section('siralama', 'PDR kaç binle alıyor?', p(
        f'2026’da devlet üniversitelerinde PDR taban sırası yaklaşık {number(top["approxRank2026"])} ile {number(last["approxRank2026"])} arasında değişti. En yüksek taban puan {score(top["min2026"])} ile Boğaziçi Üniversitesinde, en düşük taban puan {score(last["min2026"])} ile Hakkari Üniversitesinde oluştu. PDR, eşit ağırlık (EA) puanıyla öğrenci alır.',
        'PDR tercih edebilmek için EA başarı sırasının ilk 300.000 içinde olması gerekir. Bu yalnızca tercih hakkı sağlar, yerleşmeyi garanti etmez.')
        + '<p>Devlet programları için sıranıza göre kabaca tablo şöyle:</p>'
        + ul(*(f'İlk {number(n)}: 72 programdan {under(n)} tanesinin taban sırası bu sınırın içinde kaldı.'.replace('72 programdan', f'{len(state)} programdan') for n in (50000, 100000, 150000)))
        + p('Aşağıdaki taban puanlar ÖSYM’nin 2026 sonuç tablosundan, 2025 sıraları 2026 kılavuzundan alındı. ÖSYM’nin bu tablosunda 2026 başarı sırası yer almadığı için “yaklaşık sıra” sütununu ÖSYM’nin puan dağılımından biz hesapladık. Gerçek sıra birkaç bin farklı olabilir. Tercih yaparken kesin sırayı YÖK Atlas’tan kontrol edin.')
        + table('Devlet üniversiteleri PDR taban puanları ve başarı sıraları (genel kontenjan)', head, [rank_row(r, label(r)) for r in state]))
    body += section('vakif', 'Vakıf üniversitelerinde burslu PDR taban puanları', p(
        f'2026’da {len({r["university"] for r in private})} vakıf üniversitesi PDR programına öğrenci aldı. Tam burslu programların taban puanları {score(grant[-1]["min2026"])} ile {score(grant[0]["min2026"])} arasında kaldı. %50 indirimli programların çoğunda taban puan 311 ile 325 arasındaydı.')
        + table('Vakıf üniversiteleri tam burslu PDR programları', head, [rank_row(r, r['university'] + (' · İngilizce' if '(İngilizce)' in r['program'] else '')) for r in grant]))
    body += section('kontenjan', 'PDR kaç kişi alıyor?', p(
        f'2026’da PDR için devlet üniversitelerinde {count(state)}, vakıf üniversitelerinde {count(private)}, KKTC’de {count(cyprus)} ve diğer ülkelerdeki üniversitelerde {count(abroad)} genel kontenjan ayrıldı. Toplamda {count(rows)} genel kontenjan oluştu.')
        + ul(f'Devlet: {unis} üniversitede {len(state)} program. Genel kontenjanların tamamı doldu.',
             f'Vakıf: {count(private)} kontenjana {number(sum(r["placed"] for r in private))} kişi yerleşti. Boş kalan yerler ücretli ve %50 indirimli programlardaydı.',
             f'Devlet programlarında ayrıca {number(sum(r["schoolFirst"] for r in state))} okul birincisi kontenjanı vardı.')
        + p('Kontenjanlar her yıl yeniden belirlenir. Sayılar ana yerleştirmeye aittir, ek yerleştirme dahil değildir.'))
    body += section('burs', 'PDR okuyanlara MEB bursu var mı?', p(
        'Evet. MEB, 2026-2027 öğretim yılında aralarında PDR’nin de bulunduğu öğretmenlik programlarına yerleşen 5.000 öğrenciye burs duyurdu. Burs için devlet üniversitesine, ilk beş tercihten birine ve ana yerleştirmede yerleşmiş olmak gerekiyordu.')
        + ul('T.C. vatandaşı olmak ve 2004 veya sonrasında doğmuş olmak gerekiyordu.', 'Burs, her program için kılavuzda gösterilen sayıda öğrenciye puan sırasıyla ayrıldı.', 'Ek yerleştirmeyle gelenler kapsam dışında kaldı.')
        + p('Koşullar gelecek yıl değişebilir. 2027 tercihlerinde yeni kılavuza bakın.'))
    body += section('mezuniyet', 'PDR okuduktan sonra ne oluyor?', p(
        'PDR mezunları okullarda, rehberlik ve araştırma merkezlerinde, özel kurumlarda ve ilan açıldığında bazı bakanlıklarda çalışabilir. Devlet okulunda görev almak için MEB-AGS sınavı ve Millî Eğitim Akademisi eğitimi gerekir.',
        '<a href="/pdr-ogrencileri/pdr-mezunu-ne-is-yapar/">PDR mezunu ne iş yapar, iş imkânı nasıl? →</a>', '<a href="/pdr-ogrencileri/rehber-ogretmen-maasi/">Rehber öğretmen maaşı ne kadar? →</a>'))
    body += sources('puan', 'kilavuz', 'dagilim', 'atlas')
    return dict(
        path='/bolumler/pdr/', title='PDR Bölümü 2026: Taban Puanları, Sıralama ve Kontenjan',
        desc=f'PDR bölümü nedir, hangi fakültede, kaç binle alıyor? {unis} devlet üniversitesinin 2026 taban puanları, başarı sıraları ve kontenjanları tek tabloda.',
        kicker='ÜNİVERSİTE · EĞİTİM FAKÜLTESİ', lead='Rehberlik ve Psikolojik Danışmanlık bölümünün ne olduğunu, kaç binle öğrenci aldığını ve hangi üniversitede kaç kontenjan bulunduğunu resmî verilerle derledik.',
        facts=[('Puan türü', 'Eşit ağırlık (EA)'), ('Eğitim süresi', '4 yıl'), ('Sıra şartı', 'İlk 300.000'), ('Devlet kontenjanı', count(state))],
        nav=[('nedir', 'PDR nedir?'), ('fakulte', 'Hangi fakülte?'), ('siralama', 'Kaç binle alıyor?'), ('vakif', 'Vakıf üniversiteleri'), ('kontenjan', 'Kaç kişi alıyor?'), ('burs', 'MEB bursu'), ('mezuniyet', 'Mezuniyet sonrası')],
        related=[('/pdr-ogrencileri/pdr-mezunu-ne-is-yapar/', 'PDR mezunu ne iş yapar?'), ('/pdr-ogrencileri/rehber-ogretmen-maasi/', 'Rehber öğretmen maaşı'), ('/pdr-ogrencileri/pdr-bolumu-dersleri/', 'PDR bölümü dersleri'), ('/bolumler/psikoloji/', 'Psikoloji bölümü'), ('/yks/tercih-nasil-yapilir/', 'YKS tercih rehberi'), ('/bolumler/', 'Tüm bölümler')],
        body=body)


def careers():
    body = section('ne-is-yapar', 'PDR mezunu ne iş yapar?', p(
        'PDR mezunu, öğrencilerin ve yetişkinlerin kişisel, sosyal, eğitsel ve mesleki konularda desteklenmesi için çalışır. En yaygın iş, okulda rehber öğretmenliktir. Rehber öğretmen bireysel görüşme yapar, sınıf rehberliğini planlar, velilerle ve öğretmenlerle birlikte çalışır.')
        + ul('Öğrencilerle bireysel ve grup görüşmeleri yapmak', 'Okulun yıllık rehberlik planını hazırlamak ve yürütmek', 'Ders, alan ve meslek seçiminde öğrencilere yol göstermek', 'Devamsızlık, akran zorbalığı ve kriz durumlarında destek planlamak', 'Gerektiğinde öğrenciyi rehberlik ve araştırma merkezine veya sağlık kuruluşuna yönlendirmek'))
    body += section('nerede', 'PDR mezunu nerelerde çalışabilir?', p(
        'PDR mezunları devlet okullarında, rehberlik ve araştırma merkezlerinde (RAM), özel okullarda, özel eğitim ve rehabilitasyon merkezlerinde ve bazı bakanlıklarda çalışabilir. Kamuda işe giriş yolu kurumdan kuruma değişir.')
        + table('PDR mezunlarının çalışabileceği yerler ve giriş yolu', ['Çalışma yeri', 'Yapılan iş', 'Nasıl girilir?'], [
            ['Devlet okulları ve RAM', 'Rehber öğretmen / psikolojik danışman', 'MEB-AGS ve ÖABT, ardından Millî Eğitim Akademisi. RAM’larda genellikle MEB kadrosundaki öğretmenler çalışır.'],
            ['Özel okullar', 'Okul psikolojik danışmanı', 'Okulun kendi iş başvurusu ve sözleşmesi'],
            ['Özel eğitim ve rehabilitasyon merkezleri', 'Birey ve aile ile çalışma', 'Kurumun kendi iş başvurusu ve sözleşmesi'],
            ['Aile ve Sosyal Hizmetler Bakanlığı', 'Aile sosyal destek personeli', 'İlan açıldığında KPSS puanı ile. Mayıs 2026 ilanında PDR için 5 kişilik yer ayrıldı.'],
            ['Adalet Bakanlığı', 'Pedagog', 'İlan açıldığında. 2022 ilanında PDR lisansı pedagog kadrosu için kabul edildi, KPSS ve sözlü sınav uygulandı.'],
            ['Üniversiteler', 'Araştırma görevlisi, öğretim elemanı', 'ALES, yabancı dil ve lisansüstü eğitim koşulları'],
        ]) + p('Bakanlık ilanları her yıl açılmayabilir ve koşulları değişebilir. Açık ilanları <a href="/personel-alim-ilanlari/">personel alım ilanları</a> sayfamızdan izleyebilirsiniz.'))
    body += section('rehber-ogretmen', 'PDR okuyan rehber öğretmen olabilir mi?', p(
        'Evet, rehber öğretmenliğin temel lisans bölümü PDR’dir. Ancak devlet okulunda göreve başlamak için diploma tek başına yetmez. Sınavda yeterli puan almak, Millî Eğitim Akademisine kabul edilmek ve oradaki hazırlık eğitimini başarıyla bitirmek gerekir.')
        + ul('<strong>Sınav:</strong> MEB-AGS ile Rehberlik alanındaki ÖABT’ye girilir. Kasım 2026 başvurusunda en az 50 puan şartı arandı.',
             '<strong>Akademi başvurusu:</strong> Kontenjan kadar aday, puan sırasına göre hazırlık eğitimine alınır.',
             '<strong>Hazırlık eğitimi:</strong> Süresi dört dönemdir. Bakanlık bazı programlar için üç dönem uygulayabilir. Adaya bu sürede aylık ödeme yapılır.',
             '<strong>Sözleşmeli öğretmenlik:</strong> Eğitimi başarıyla bitirenler sözleşmeli olarak göreve başlar. Üç yılın sonunda istekleri hâlinde kadroya geçerler.', tag='ol')
        + p('Akademi süreci hakkında ayrıntı için <a href="/atama/pdr-akademi-yerlestirme/">PDR Akademi yerleştirme</a> rehberine bakabilirsiniz.'))
    body += section('is-imkani', 'PDR iş imkânı var mı?', p(
        'İş imkânı var, ancak devlette rekabet yüksek. 2026’da Rehberlik ÖABT’sine 23.236 aday girdi. MEB’in Kasım 2026 duyurusunda rehberliğe 1.059 kontenjan ayrıldı. Yani her kontenjana yaklaşık 22 aday düşüyor.',
        'Aynı sınava 2025’te 19.414 kişi girmişti. Aday sayısı bir yılda yaklaşık %20 arttı. Buna karşılık rehberlik, 15.000 kişilik toplam kontenjanda en çok yer ayrılan dördüncü alan oldu.',
        'Bu tablo size şunu söyler: PDR’yi yalnızca “ataması var” diye seçmek risklidir. Özel okul, rehabilitasyon merkezi ve yüksek lisans seçeneklerini de baştan planlamak daha güvenlidir. Kontenjanların nasıl okunacağını <a href="/atama/pdr-akademi-kontenjan/">PDR Akademi kontenjanı</a> sayfasında anlattık.'))
    body += section('aile-danismani', 'PDR mezunu aile danışmanı olabilir mi?', p(
        'Olabilir, ancak artık yüksek lisans gerekiyor. 7 Kasım 2026’da yayımlanan yeni yönetmelik, PDR gibi bölümlerden mezun olanlardan ilgili alanda yüksek lisans veya doktora istiyor. Yeni adaylar için yalnızca sertifika programıyla aile danışmanı olma yolu kapandı.',
        'Daha önce sertifika almış veya eğitime başlamış olanlar için geçiş hükümleri var. Kendi durumunuz için yönetmeliğin Resmî Gazete’deki metnini ve il müdürlüğünü esas alın.'))
    body += section('psikolog', 'PDR mezunu psikolog olur mu?', p(
        'Hayır, PDR mezununun unvanı psikolojik danışmandır; psikolog unvanı psikoloji bölümü mezunlarına aittir. PDR lisansının üzerine klinik ortamda uygulamalı klinik psikoloji yüksek lisansı yapanlar ise 1219 sayılı Kanun’daki klinik psikolog tanımına girer.',
        'Bu yolu düşünüyorsanız başvurmadan önce programın “klinik ortamda uygulama” koşulunu karşıladığını üniversiteden yazılı olarak öğrenin.'))
    body += sources('akademi', 'yonetmelik', 'ags', 'surec', 'ashb', 'adalet', 'aile')
    return dict(
        path='/pdr-ogrencileri/pdr-mezunu-ne-is-yapar/', title='PDR Mezunu Ne İş Yapar? Çalışma Alanları ve İş İmkânı',
        desc='PDR mezunu nerelerde çalışabilir, rehber öğretmen nasıl olur, iş imkânı var mı? 2026 aday sayısı, kontenjan ve güncel şartlarla açıkladık.',
        kicker='PDR ÖĞRENCİLERİ · MESLEK', lead='Okuldan bakanlıklara PDR mezunlarının çalışabileceği yerleri, rehber öğretmen olma adımlarını ve 2026’daki gerçek rekabeti sayılarla anlattık.',
        facts=[('En yaygın iş', 'Rehber öğretmen'), ('2026 sınav adayı', '23.236'), ('Kasım 2026 kontenjanı', '1.059'), ('Kontenjan başına', 'Yaklaşık 22 aday')],
        nav=[('ne-is-yapar', 'Ne iş yapar?'), ('nerede', 'Nerelerde çalışır?'), ('rehber-ogretmen', 'Rehber öğretmen olma'), ('is-imkani', 'İş imkânı'), ('aile-danismani', 'Aile danışmanlığı'), ('psikolog', 'Psikolog unvanı')],
        related=[('/bolumler/pdr/', 'PDR taban puanları ve sıralama'), ('/pdr-ogrencileri/rehber-ogretmen-maasi/', 'Rehber öğretmen maaşı'), ('/atama/', 'PDR atama ve Akademi'), ('/personel-alim-ilanlari/', 'Personel alım ilanları')],
        body=body)


def salary():
    pay, lesson = 23310 * 1.575512, 140 * 1.575512
    assert number(round(pay)) == '36.725' and score(lesson) == '220,57'
    body = section('ne-kadar', 'Rehber öğretmen ne kadar maaş alır?', p(
        'Temmuz–Aralık 2026 döneminde göreve yeni başlayan bir rehber öğretmenin ek ders hariç net maaşı için yayımlanan hesaplar 63.000 ile 77.000 TL arasında değişiyor. Hesapların çoğu 70.000–72.000 TL çevresinde toplanıyor. Bunlar resmî rakam değil, maaş hesaplama sitelerinin tahminleridir.',
        'Ocak 2027 zammıyla bu tutarlar değişecek. Yeni katsayı açıklandığında sayfayı güncelleyeceğiz. Kendi maaşınızın kesin tutarını bordronuzdan görebilirsiniz.'))
    body += section('neye-bagli', 'Maaş kişiden kişiye neden değişir?', p(
        'Aynı okulda çalışan iki rehber öğretmenin maaşı farklı olabilir. Derece ve kademe, unvan, aile durumu, sendika üyeliği, vergi dilimi ve ek ders saati ele geçen parayı değiştirir.')
        + ul('<strong>Unvan:</strong> Uzman öğretmen ve başöğretmenler daha yüksek maaş alır.', '<strong>Aile durumu:</strong> Çalışmayan eş ve çocuk için ayrıca yardım ödenir.', '<strong>Vergi dilimi:</strong> Yıl içinde vergi dilimi yükseldikçe net maaş bir miktar düşebilir.', '<strong>Kesintiler:</strong> Bireysel emeklilik ve sendika aidatı gibi kalemler net tutarı etkiler.'))
    body += section('ek-ders', 'Rehber öğretmen ek ders ücreti alır mı?', p(
        f'Evet. Okullarda görevli rehber öğretmenlerin ders yılı süresince haftada 18 saati ek ders olarak sayılır ve fiilen çalışılan günler için ödenir. Temmuz–Aralık 2026’da gündüz ek ders saatinin brüt ücreti {score(lesson)} TL’dir.',
        f'Tam çalışılan bir haftanın brüt karşılığı 18 × {score(lesson)} = {number(round(18 * lesson))} TL eder. Vergi kesildikten sonra ele geçen tutar daha düşüktür. Yaz tatilinde, raporlu veya izinli günlerde bu ödeme yapılmaz.'))
    body += section('akademi', 'Akademideki aday öğretmen ne kadar alır?', p(
        f'Millî Eğitim Akademisinde hazırlık eğitimi alan adaya her ay 23.310 gösterge rakamının memur aylık katsayısıyla çarpımı kadar ödeme yapılır. Temmuz–Aralık 2026’da bu tutar brüt {number(round(pay))} TL’dir ve yalnızca damga vergisi kesilir.',
        'Aday bu dönemde genel sağlık sigortasından da yararlanır. Öğretmen maaşı, eğitim başarıyla tamamlanıp sözleşmeli göreve başlandığında alınır.'))
    body += section('ozel', 'Özel okulda PDR maaşı ne kadar?', p(
        'Özel okul ve rehabilitasyon merkezlerinde tek bir maaş yoktur; ücret, kurumla yapılan sözleşmeye göre belirlenir. Şehir, deneyim, haftalık çalışma saati ve sözleşmenin kaç ay sürdüğü tutarı değiştirir.')
        + p('Teklif alırken şunları sorun:') + ul('Sözleşme 10 aylık mı, 12 aylık mı?', 'Ücretin tamamı sigortaya bildiriliyor mu?', 'Hafta sonu ve tanıtım dönemi çalışmaları ayrıca ödeniyor mu?', 'Yemek, servis veya çocuk için okul indirimi var mı?'))
    body += section('degisim', 'Maaşlar ne zaman güncellenir?', p(
        'Memur ve öğretmen maaşları yılda iki kez, ocak ve temmuz aylarında güncellenir. Ek ders ücreti ve Akademi ödemesi de aynı katsayıya bağlı olduğu için maaşla birlikte artar.'))
    body += sources('ekders', 'yonetmelik', 'maas1', 'maas2')
    return dict(
        path='/pdr-ogrencileri/rehber-ogretmen-maasi/', title='Rehber Öğretmen (PDR) Maaşı 2026: Ek Ders ve Akademi',
        desc='PDR mezunu kaç TL maaş alır? Rehber öğretmen maaşı, haftada 18 saat ek ders, Akademi ödemesi ve özel okul ücretleri; Temmuz–Aralık 2026.',
        kicker='PDR ÖĞRENCİLERİ · MAAŞ', lead='Devlette, Akademide ve özel kurumda PDR mezunlarının ne kazandığını, hangi rakamın resmî hangisinin tahmin olduğunu ayırarak yazdık.',
        facts=[('Yeni öğretmen, net', '≈ 70.000–72.000 TL (tahmin)'), ('Ek ders', 'Haftada 18 saat'), ('Ek ders saati, brüt', score(lesson) + ' TL'), ('Akademi ödemesi, brüt', number(round(pay)) + ' TL')],
        nav=[('ne-kadar', 'Maaş ne kadar?'), ('neye-bagli', 'Neye göre değişir?'), ('ek-ders', 'Ek ders ücreti'), ('akademi', 'Akademi ödemesi'), ('ozel', 'Özel okul maaşı'), ('degisim', 'Güncelleme zamanı')],
        related=[('/pdr-ogrencileri/pdr-mezunu-ne-is-yapar/', 'PDR mezunu ne iş yapar?'), ('/bolumler/pdr/', 'PDR taban puanları ve sıralama'), ('/atama/', 'PDR atama ve Akademi')],
        body=body)


GUIDES = (department, careers, salary)
