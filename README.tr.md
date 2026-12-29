# farzet

**Kod yazan ajanın tahmin yürütür. farzet bu tahminleri kodun çalışırken sınar, yanlış çıkanları ajana söyler.**

Python 3.9+ · Node.js 22+ · bağımlılık yok · [English](README.md)

![farzet demo](docs/demo.svg)

Ajan `user.email.lower()` yazar, çünkü her kullanıcının e-postası vardır. Testler
geçer. Üç hafta sonra biri telefonla kaydolur ve bunun bir tahmin olduğunu kimse
hatırlamaz.

farzet ile tahmin, kodun bir parçası olur:

```python
from farzet import farzet

farzet("her kullanıcının e-postası var", user.email is not None,
       because="kayıt formu zorunlu tutuyor")
```

Kimsenin fark etmediği tahminler için de gelen satırları izletirsin:

```python
for row in watch("kayıtlar", csv.DictReader(dosya)):
```

`watch` satırları değiştirmez. İlk gördüklerine benzemeyenler çıkınca hangi alanın kaç
satırda değiştiğini söyler, değerleri göstermez.

Hata fırlatmaz, sayar. Ajan projeyi bir daha açtığında tahminin 412 kontrolün
9'unda yanlış çıktığını, dosya ve satır numarasıyla öğrenir.

## Dene

Python:

```bash
pip install farzet
farzet demo
```

JavaScript ve TypeScript:

```bash
npm install github:kocakmhmt/farzet
npx farzet demo
```

## İşe yarıyor mu?

Üç Claude ajanına gerçek deprem verisinin ilk 5 satırını verip farzet ile bir özet
programı yazdırdık. 10.393 satırlık tam dosyada üç programda da aynı iki tahmin
bozuldu. Biri "her satır bir depremdir" idi, 143 satır değildi.

Sonra altı ajan aynı veri için ikinci bir program yazdı. Ölçütü onlar başlamadan önce
belirledik. Yanlış çıkmış bir tahmini farzet kaydını gören **3 ajanın hiçbiri**
tekrarlamadı, görmeyen **3 ajanın üçü de** tekrarladı.

Yeni bir veride, ülke başına sipariş sayan programlarda farzet kullanan **3 ajanın üçü
de** iptalleri ayıkladı, kullanmayan **3 ajanın üçü de** iptalleri sipariş saydı. Farkı
yaratan, `farzet init`in ajana verdiği yönergeydi. Başka bir veride iki grup da doğru
yazdı.

**Yetmediği yer:** Kodda bir hata varken `watch` uyarısını gören 3 ajanın üçü de bunu
kullanıcıya söyledi, ama hiçbiri düzeltmedi. Denemeler küçük, kesin kanıt sayılmaz.
[Yöntem ve sınırları](https://github.com/kocakmhmt/farzet/blob/main/docs/experiment/README.md) (İngilizce).

## Projene ekle

```bash
farzet init
```

Bu komut ajanına varsayımları ne zaman ve nasıl kaydedeceğini öğretir. Claude Code
için bir beceri ve oturum başında çalışan bir hook, diğer ajanlar için `AGENTS.md`
yazar. Var olan içeriğe dokunmaz.

| Komut | |
|---|---|
| `farzet report` | tüm varsayımlar, önce bozulanlar |
| `farzet report --fail` | bozulan varsa 1 koduyla çıkar (CI için) |
| `farzet context` | ajan için kısa özet, sorun yoksa sessiz |
| `farzet export`, `farzet import` | özeti sunucudan kendi bilgisayarına taşır |
| `farzet clear ID` | düzelttiğin varsayımı siler |

Tahminler çoğu zaman sunucuda bozulur. Oradaki özeti ajanına şöyle taşırsın:

```bash
farzet export production.json --name production     # sunucuda
farzet import production.json                       # kendi projende
```

Aynı makineden tekrar içe aktarmak eskisinin yerine geçer, sayılar iki kez eklenmez.

Veriler projendeki `.farzet/` klasöründe kalır, hiçbir yere gönderilmez. Başka bir
kopyaya veya worktree'ye de kendiliğinden taşınmaz. Gerçek
değerler, sen `FARZET_EXAMPLES=1` ile açmadıkça kaydedilmez.

Ayarlar ve ayrıntılar [İngilizce README](README.md)'de. Lisans: MIT.
