# Regex'ten Minimum DFA'ya (BIL 305)

Düzenli ifadeyi adım adım **ε-NFA → DFA → Minimum DFA**'ya çeviren ve kelimeleri
KABUL / RED olarak sınayan program. Grubun ifadesi: `b+(b|(ca)*c)?` (alfabe `{a, b, c}`).

```text
Regex ──Thompson──▶ ε-NFA ──Alt küme──▶ DFA ──Tablo doldurma──▶ Min DFA ──▶ KABUL / RED
```

## Dosyalar

| Dosya | Görevi |
|---|---|
| `otomat.py` | Tüm algoritmalar (ayrıştırıcı, Thompson, alt küme, tablo doldurma, simülasyon) ve komut satırı |
| `arayuz.py` | tkinter ile görsel arayüz (yalnızca çizer, algoritma içermez) |
| `test_otomat.py` | Otomatik testler |
| `Proje_Rehberi.md` | Yöntemler, beklenen sonuçlar, sunum soruları, teslim listesi |

## Gereksinimler

Python 3.9+. Yalnızca standart kütüphane kullanılır. Görsel arayüz için `tkinter` gerekir
(Windows'ta Python ile gelir; macOS Homebrew için `brew install python-tk`; Debian/Ubuntu için
`sudo apt install python3-tk`). `tkinter` yoksa program arayüzsüz çalışır.

## Kullanım

```bash
python otomat.py                                   # ifadeyi sorar, adımları yazar, arayüzü açar
python otomat.py "b+(b|(ca)*c)?"                   # ifade komut satırından
python otomat.py "b+(b|(ca)*c)?" --arayuzsuz       # arayüz yok, kelimeleri terminalde sorar
python otomat.py "b+(b|(ca)*c)?" -w ε b bc bca     # kelimeleri dener, sonra arayüzü açar
python otomat.py "b+(b|(ca)*c)?" -A abc --dot cikti   # alfabe belirt, Graphviz .dot dosyaları üret
python otomat.py "b+(b|(ca)*c)?" -q --arayuzsuz -w bc # ara adımları gizle
```

| Seçenek | Anlamı |
|---|---|
| `-A`, `--alfabe` | Alfabe (varsayılan: ifadedeki harfler) |
| `-w`, `--kelimeler` | Denenecek kelimeler (boş kelime için `ε`) |
| `--dot ONEK` | `ONEK_nfa.dot`, `ONEK_dfa.dot`, `ONEK_min_dfa.dot` üretir |
| `-q`, `--sessiz` | Ara adımları yazdırmaz |
| `--arayuzsuz` | Görsel arayüzü açmaz |

Hata durumunda çıkış kodu `1` olur.

### Sözdizimi

| Yazım | Anlamı |
|---|---|
| `a`, `0` | Sembol (harf/rakam; büyük-küçük harf farklıdır) |
| `RS` | Art arda yazma |
| `R\|S` | Birleşim (`a\|` gibi boş seçenek ε sayılır) |
| `R*` `R+` `R?` | Yıldız, artı, soru işareti |
| `( )` | Gruplama |
| `ε` | Boş kelime. Yalnızca `ε` yazılırsa alfabeyi `-A` ile verin |

Boşluklar yok sayılır. Boş ifade hata verir. `.`, `[ ]`, `{ }`, `\` desteklenmez.

## Görsel arayüz

- Sekmeler: ε-NFA, DFA, tablo doldurma (tur tur), Minimum DFA.
- Tablo doldurma sekmesinde her işaretli çift için **neden** ve **onları ayıran en kısa kelime**
  yazar (ör. `(D1, D5)` için `c`). Sonda denk çiftler yeşil şeritle gösterilir.
- Oklar düğümlerin içinden geçmez, ok etiketleri (`a,b,c`) düğümlere ve birbirine çarpmaz,
  kendine dönüşler boş yöne çizilir.
- Tuzak durum gri ve kesiklidir. "Tuzak durumunu göster" kutusuyla çizimden gizlenebilir
  (hesapta ve tabloda yine vardır, durum sayıları tuzak dahildir).
- Sağda kelime simülasyonu: adım adım, aktif durum kırmızı. `←` / `→` ile geri/ileri.
- Fare tekerleği yakınlaştırır, sürüklemek kaydırır, "Çizimi sığdır" sıfırlar.
- Hücrenin ya da durumun üzerine gelince alt çubukta açıklama çıkar.

## Testler

```bash
python test_otomat.py
```

- Grubun ifadesi: 18 / 6 / 5 durum, DFA ve minimum DFA tabloları, kontrol kelimeleri.
- 400 rastgele ifadede ε-NFA, DFA ve minimum DFA, Python `re` ile aynı kelimeleri kabul eder.
- Minimumluk, tablo doldurmadan bağımsız Moore bölmesi ve çarpım-BFS ile ayrıca doğrulanır.
- Sözdizimi köşe durumları, çok uzun ifadeler, komut satırı çıkış kodları, `.dot` dosyaları.
- Her işaretli çift için `ayirt_eden_kelime` gerçekten ayıran kelimeyi verir (100 rastgele ifade).
- Arayüz: etiket/ok çakışması yok, neden listesi kelimeyi gösterir, ifade değişince eski simülasyon
  sızmaz. Arayüz testleri `tkinter` ya da ekran yoksa atlanır.

## Bilinen sınırlar

- Alt küme yapısı en kötü durumda üsteldir (n durumlu NFA'dan en fazla 2ⁿ durumlu DFA).
- Çok uzun (binlerce karakter) ya da çok iç içe ifadeler temiz bir hata mesajıyla reddedilebilir.
- ε-NFA durum sayısı (18) art arda yazmanın ε ile bağlandığı Thompson biçimine göre verilir.
