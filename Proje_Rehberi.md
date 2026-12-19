# BIL 305 Proje Rehberi: Regex'ten Minimum DFA'ya

Grubun düzenli ifadesi: `b+(b|(ca)*c)?` — Alfabe: {a, b, c}

> El çözümünü önce 5. bölüme bakmadan yapın, sonra oradaki sonuçlarla karşılaştırın.

## 1. Ne isteniyor?

```text
Düzenli ifade ──Thompson──▶ ε-NFA ──Alt küme──▶ DFA ──Minimizasyon──▶ Min DFA ──▶ Kelime: KABUL / RED
```

## 2. Regex nasıl okunur?

| Parça | Anlamı |
|---|---|
| `b+` | bir veya daha fazla b |
| `(ca)*` | sıfır veya daha fazla "ca" |
| `(ca)*c` | c, cac, cacac, ... |
| `b\|(ca)*c` | ya tek b ya da yukarıdakilerden biri |
| `(...)?` | parantezin tamamı olabilir de olmayabilir de |

Dil: **en az bir b, ardından ya hiçbir şey ya da c(ac)\***

## 3. Yöntemler

### 3.1 Thompson yapısı (Regex → ε-NFA)

Küçük parçalardan büyüğe doğru kurulur. Her parçanın tek girişi ve tek çıkışı vardır.

```text
Sembol a:     (g) ──a──▶ (ç)

Art arda RS:  [ R ] ──ε──▶ [ S ]

Birleşim R|S:        ┌─ε─▶ [ R ] ─ε─┐
                 (g)─┤              ├─▶(ç)
                     └─ε─▶ [ S ] ─ε─┘

Yıldız R*:            ┌──────ε──────┐
                      ▼             │
              (g)─ε─▶[      R      ]┴─ε─▶(ç)
               └────────────ε───────────▲

R+ : yıldızla aynı, ama atlama oku (g→ç) YOK   (en az bir kez)
R? : yıldızla aynı, ama geri dönüş oku YOK     (en fazla bir kez)
```

### 3.2 Alt küme yapısı (ε-NFA → DFA)

1. Başlangıç durumunun ε-kapanışını al (yalnızca ε ile gidilebilen her yer, kendisi dahil). Bu D0.
2. D0'daki durumlardan `a` ile gidilebilen yerleri bul, ε-kapanışını al.
3. Bu küme daha önce çıkmadıysa yeni bir DFA durumu aç.
4. Aynısını `b` ve `c` için, sonra her yeni DFA durumu için yap.
5. Boş küme (∅) çıkarsa o **tuzak durumdur**.
6. İçinde NFA'nın kabul durumu geçen her küme, DFA'da **kabul** durumudur.

### 3.3 Tablo doldurma (DFA → Min DFA)

1. Tüm durum çiftleri için üçgen bir tablo çiz.
2. Biri kabul, diğeri değil olan çiftleri işaretle.
3. İşaretsiz her (p, q) çifti için a, b, c ile gidilen çifte bak. O çift işaretliyse (p, q)'yu da işaretle.
4. Yeni işaret çıkmayana kadar 3. adımı tekrarla.
5. İşaretsiz kalan çiftler denktir, tek durumda birleşir.

### 3.4 Kelime simülasyonu

Başlangıçtan başla, her harfte tablodan bir sonraki duruma geç. Kelime bittiğinde kabul durumundaysan **KABUL**, değilsen **RED**.

## 4. Kontrol için kelimeler

| Kelime | Sonuç | Neden |
|---|---|---|
| ε | RED | en az bir b lazım |
| b | KABUL | `b+` |
| bbb | KABUL | `b+` |
| bc | KABUL | b, sonra c |
| bbcac | KABUL | bb, sonra cac |
| c | RED | b ile başlamıyor |
| bca | RED | a'dan sonra c gelmeli |
| bcb | RED | c'den sonra b gelemez |

## 5. Sonuçlar (karşılaştırma için)

- ε-NFA: **18 durum** (art arda yazma ε ile bağlanırsa; durumları birleştiren yöntemde sayı değişir)
- DFA: **6 durum** (tuzak dahil)
- Minimum DFA: **5 durum** (tuzak dahil)

DFA:

| Durum | a | b | c | Kabul mü? |
|---|---|---|---|---|
| → D0 | D1 | D2 | D1 | Hayır |
| D1 (tuzak) | D1 | D1 | D1 | Hayır |
| \* D2 | D1 | D3 | D4 | Evet |
| \* D3 | D1 | D3 | D4 | Evet |
| \* D4 | D5 | D1 | D1 | Evet |
| D5 | D1 | D1 | D4 | Hayır |

Minimum DFA (D2 ve D3 birleşir):

| Durum | a | b | c | Birleştirilen | Anlamı |
|---|---|---|---|---|---|
| → q0 | q1 | q2 | q1 | D0 | henüz b gelmedi |
| q1 | q1 | q1 | q1 | D1 | tuzak |
| \* q2 | q1 | q2 | q3 | D2, D3 | b'ler okunuyor |
| \* q3 | q4 | q1 | q1 | D4 | c ile bitti |
| q4 | q1 | q1 | q3 | D5 | a geldi, c bekleniyor |

## 6. Olası sunum soruları

**NFA ile DFA farkı nedir?**
DFA'da her durumdan her sembol için tam bir geçiş vardır ve ε yoktur. NFA'da bir sembolle birden çok yere gidilebilir, hiç gidilmeyebilir veya ε ile harf okumadan ilerlenebilir.

**ε-kapanışı nedir?**
Bir durumdan hiç harf okumadan ulaşılabilen durumların kümesi, kendisi dahil.

**Tuzak durum neden var?**
DFA'nın tam olması için. Kelimenin artık kabul edilme ihtimali kalmadığında gidilen ve çıkılamayan durumdur.

**n durumlu NFA'dan en fazla kaç durumlu DFA çıkar?**
2ⁿ, çünkü n elemanlı kümenin 2ⁿ alt kümesi vardır.

**D2 ve D3 neden birleşti?**
İkisi de kabul durumu ve geçiş satırları birebir aynı (a→D1, b→D3, c→D4). Hiçbir kelime onları ayırt edemez.

**q2 ile q3 neden birleşmedi?** (ikisi de kabul)
b ile q2 yine q2'ye (kabul), q3 ise tuzağa gider. `b` kelimesi onları ayırt eder.

**Minimum DFA tek midir?**
Evet, durum isimleri dışında tektir (Myhill-Nerode teoremi).

**`+` ile `*` farkı?**
`*` sıfır veya daha fazla, `+` bir veya daha fazla. `R+ = RR*`.

**İfadedeki `b|` kısmını silsek dil değişir mi?**
Hayır. O seçeneğin üreteceği b'yi `b+` zaten üretiyor. `b+((ca)*c)?` aynı dildir.

## 7. Teslim kontrol listesi

- [ ] El çözümü kendi el yazınızla yapıldı, fotoğraflandı
- [ ] Program kendi regex'inizle ve hiç görmediğiniz bir regex'le denendi
- [ ] Rapor şablonla hazırlandı, kural kutusu silindi, kapak hariç en fazla 8 sayfa
- [ ] Raporun kelime bölümünde (şablonun ilgili bölümü) en az 3 kabul, 2 red kelime var ve biri ε
- [ ] İş bölümü ve imzalar tamam
- [ ] Yapay zekâ beyanı eksiksiz
- [ ] Zip: `ogrencino_adsoyad.zip` (Türkçe karakter ve boşluk yok)
- [ ] Her üye kendi adıyla LMS'e ayrı yükledi
- [ ] Son teslim: **21 Aralık Pazartesi 23:59** — Sunum: **23 Aralık Çarşamba**
