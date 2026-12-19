"""
BIL 305 - Regex'ten Minimum DFA'ya

Adımlar:
  1. Düzenli ifadeyi ayrıştır (parse)          -> sözdizim ağacı
  2. Thompson yapısı                            -> ε-NFA
  3. Alt küme (subset) yapısı                   -> DFA (tuzak durum dahil)
  4. Tablo doldurma (table filling)             -> Minimum DFA
  5. Kelime simülasyonu                         -> KABUL / RED

Desteklenen sözdizimi:
  harf/rakam  : sembol (a, b, c, 0, 1 ...)
  R|S         : birleşim
  RS          : art arda yazma
  R*  R+  R?  : yıldız, artı, soru işareti
  ( )         : gruplama
  ε  (veya boş seçenek, örn. (a|) )  : boş kelime

Kullanım:
  python otomat.py                                        # ifadeyi sorar, adımları yazdırır, arayüzü açar
  python otomat.py "b+(b|(ca)*c)?"                       # aynısı, ifade komut satırından
  python otomat.py "b+(b|(ca)*c)?" --arayuzsuz            # arayüz yok, kelimeleri terminalde sorar
  python otomat.py "b+(b|(ca)*c)?" -w ε b bc bca          # kelimeleri terminalde dener, sonra arayüzü açar
  python otomat.py "b+(b|(ca)*c)?" -A abc --dot cikti     # alfabeyi belirt, Graphviz dosyaları üret
"""

import argparse
import os
import sys

sys.setrecursionlimit(max(sys.getrecursionlimit(), 5000))
from collections import deque

EPS = "ε"


# ---------------------------------------------------------------------------
# 1. AYRIŞTIRICI (recursive descent)
#
#   birlesim  := ardisik ('|' ardisik)*
#   ardisik   := tekrar*                (boş olabilir -> ε)
#   tekrar    := oge ('*' | '+' | '?')*
#   oge       := sembol | 'ε' | '(' birlesim ')'
#
# Ağaç düğümleri tuple'dır:
#   ('sym', 'a') ('eps',) ('cat', L, R) ('alt', L, R)
#   ('star', X) ('plus', X) ('opt', X)
# ---------------------------------------------------------------------------

class RegexHatasi(Exception):
    pass


class Ayristirici:
    def __init__(self, metin):
        self.m = metin.replace(" ", "")
        self.i = 0

    def bak(self):
        return self.m[self.i] if self.i < len(self.m) else None

    def al(self):
        c = self.bak()
        self.i += 1
        return c

    def ayristir(self):
        agac = self.birlesim()
        if self.bak() is not None:
            raise RegexHatasi(f"{self.i + 1}. karakterde beklenmeyen '{self.bak()}'")
        return agac

    def birlesim(self):
        sol = self.ardisik()
        while self.bak() == "|":
            self.al()
            sag = self.ardisik()
            sol = ("alt", sol, sag)
        return sol

    def ardisik(self):
        parcalar = []
        while self.bak() is not None and self.bak() not in "|)":
            parcalar.append(self.tekrar())
        if not parcalar:
            return ("eps",)
        agac = parcalar[0]
        for p in parcalar[1:]:
            agac = ("cat", agac, p)
        return agac

    def tekrar(self):
        agac = self.oge()
        while self.bak() is not None and self.bak() in "*+?":
            op = self.al()
            agac = ({"*": "star", "+": "plus", "?": "opt"}[op], agac)
        return agac

    def oge(self):
        c = self.bak()
        if c == "(":
            self.al()
            agac = self.birlesim()
            if self.al() != ")":
                raise RegexHatasi("kapanmayan parantez")
            return agac
        if c == EPS:
            self.al()
            return ("eps",)
        if c is not None and c.isalnum():
            self.al()
            return ("sym", c)
        if c is None:
            raise RegexHatasi("ifade beklenirken metin bitti")
        raise RegexHatasi(f"{self.i + 1}. karakterde geçersiz '{c}'")


def agac_semboller(agac):
    if agac[0] == "sym":
        return {agac[1]}
    if agac[0] == "eps":
        return set()
    return set().union(*(agac_semboller(alt) for alt in agac[1:]))


# ---------------------------------------------------------------------------
# 2. THOMPSON YAPISI  (Regex -> ε-NFA)
#
# Her parça tek giriş (g) ve tek çıkış (ç) durumuna sahip bir parçadır.
# Art arda yazma, rehberdeki gibi ε geçişiyle bağlanır.
# ---------------------------------------------------------------------------

class ENFA:
    def __init__(self):
        self.gecisler = []  # gecisler[d] = [(sembol veya None(ε), hedef), ...]
        self.baslangic = None
        self.kabul = None

    def yeni_durum(self):
        self.gecisler.append([])
        return len(self.gecisler) - 1

    def ekle(self, kaynak, sembol, hedef):
        self.gecisler[kaynak].append((sembol, hedef))

    @property
    def durum_sayisi(self):
        return len(self.gecisler)


def thompson(agac):
    nfa = ENFA()

    def kur(d):
        tur = d[0]
        if tur in ("sym", "eps"):
            g, c = nfa.yeni_durum(), nfa.yeni_durum()
            nfa.ekle(g, d[1] if tur == "sym" else None, c)
            return g, c
        if tur == "cat":
            g1, c1 = kur(d[1])
            g2, c2 = kur(d[2])
            nfa.ekle(c1, None, g2)
            return g1, c2
        if tur == "alt":
            g, c = nfa.yeni_durum(), nfa.yeni_durum()
            g1, c1 = kur(d[1])
            g2, c2 = kur(d[2])
            nfa.ekle(g, None, g1)
            nfa.ekle(g, None, g2)
            nfa.ekle(c1, None, c)
            nfa.ekle(c2, None, c)
            return g, c
        if tur in ("star", "plus", "opt"):
            g, c = nfa.yeni_durum(), nfa.yeni_durum()
            g1, c1 = kur(d[1])
            nfa.ekle(g, None, g1)
            nfa.ekle(c1, None, c)
            if tur in ("star", "plus"):   # geri dönüş oku (tekrar)
                nfa.ekle(c1, None, g1)
            if tur in ("star", "opt"):    # atlama oku (sıfır kez)
                nfa.ekle(g, None, c)
            return g, c
        raise ValueError(tur)

    nfa.baslangic, nfa.kabul = kur(agac)
    return nfa


def eps_kapanis(nfa, durumlar):
    """Yalnızca ε ile ulaşılabilen tüm durumlar (kendileri dahil)."""
    yigin = list(durumlar)
    kume = set(durumlar)
    while yigin:
        d = yigin.pop()
        for s, h in nfa.gecisler[d]:
            if s is None and h not in kume:
                kume.add(h)
                yigin.append(h)
    return frozenset(kume)


def hareket(nfa, durumlar, sembol):
    return {h for d in durumlar for s, h in nfa.gecisler[d] if s == sembol}


# ---------------------------------------------------------------------------
# 3. ALT KÜME YAPISI  (ε-NFA -> DFA)
# ---------------------------------------------------------------------------

class DFA:
    def __init__(self, alfabe):
        self.alfabe = alfabe          # sıralı liste
        self.isimler = []             # durum adları (D0, D1, ... / q0, q1, ...)
        self.gecis = []               # gecis[i][sembol] = j
        self.kabuller = set()
        self.baslangic = 0
        self.aciklama = []            # her durumun içeriği (NFA kümesi / birleşen durumlar)

    @property
    def durum_sayisi(self):
        return len(self.isimler)

    def calistir(self, kelime):
        """Durum izini döndürür; alfabede olmayan sembolde None döner."""
        d = self.baslangic
        iz = [d]
        for ch in kelime:
            if ch not in self.alfabe:
                return None
            d = self.gecis[d][ch]
            iz.append(d)
        return iz

    def kabul_eder_mi(self, kelime):
        iz = self.calistir(kelime)
        return iz is not None and iz[-1] in self.kabuller


def alt_kume(nfa, alfabe):
    dfa = DFA(alfabe)
    d0 = eps_kapanis(nfa, [nfa.baslangic])
    kumeler = {d0: 0}
    sira = [d0]
    kuyruk = deque([d0])
    dfa.gecis.append({})
    while kuyruk:
        K = kuyruk.popleft()
        i = kumeler[K]
        for s in alfabe:
            U = eps_kapanis(nfa, hareket(nfa, K, s))
            if U not in kumeler:
                kumeler[U] = len(sira)
                sira.append(U)
                dfa.gecis.append({})
                kuyruk.append(U)
            dfa.gecis[i][s] = kumeler[U]
    for i, K in enumerate(sira):
        dfa.isimler.append(f"D{i}")
        dfa.aciklama.append(K)
        if nfa.kabul in K:
            dfa.kabuller.add(i)
    return dfa


# ---------------------------------------------------------------------------
# 4. TABLO DOLDURMA  (DFA -> Minimum DFA)
# ---------------------------------------------------------------------------

def tablo_doldur(dfa):
    """
    Döndürür: isaret[(p, q)] = işaretlendiği tur (0 = kabul/kabul değil farkı),
              işaretsiz çiftler sözlükte yoktur. p < q.
    """
    n = dfa.durum_sayisi
    isaret = {}
    for p in range(n):
        for q in range(p + 1, n):
            if (p in dfa.kabuller) != (q in dfa.kabuller):
                isaret[(p, q)] = 0
    tur = 0
    degisti = True
    while degisti:
        degisti = False
        tur += 1
        yeni = {}
        for p in range(n):
            for q in range(p + 1, n):
                if (p, q) in isaret:
                    continue
                for s in dfa.alfabe:
                    a, b = dfa.gecis[p][s], dfa.gecis[q][s]
                    if a == b:
                        continue
                    if (min(a, b), max(a, b)) in isaret:
                        yeni[(p, q)] = tur
                        break
        if yeni:
            isaret.update(yeni)
            degisti = True
    return isaret


def ayirt_eden_kelime(dfa, p, q):
    """p ve q durumlarını ayıran en kısa kelime (biri kabul eder, diğeri etmez).
    Denk durumlar için None döner. Boş kelime "" olarak gelir."""
    baslangic = (p, q)
    ebeveyn = {baslangic: None}
    kuyruk = deque([baslangic])
    while kuyruk:
        x, y = kuyruk.popleft()
        if (x in dfa.kabuller) != (y in dfa.kabuller):
            harfler = []
            cift = (x, y)
            while ebeveyn[cift] is not None:
                cift, harf = ebeveyn[cift]
                harfler.append(harf)
            return "".join(reversed(harfler))
        for s in dfa.alfabe:
            yeni = (dfa.gecis[x][s], dfa.gecis[y][s])
            if yeni not in ebeveyn:
                ebeveyn[yeni] = ((x, y), s)
                kuyruk.append(yeni)
    return None


def ulasilabilir(dfa):
    gorulen = {dfa.baslangic}
    kuyruk = deque([dfa.baslangic])
    while kuyruk:
        d = kuyruk.popleft()
        for s in dfa.alfabe:
            h = dfa.gecis[d][s]
            if h not in gorulen:
                gorulen.add(h)
                kuyruk.append(h)
    return gorulen


def minimize(dfa, isaret):
    n = dfa.durum_sayisi
    # Denk durumları grupla (birleşim-bul)
    temsil = list(range(n))

    def bul(x):
        while temsil[x] != x:
            temsil[x] = temsil[temsil[x]]
            x = temsil[x]
        return x

    for p in range(n):
        for q in range(p + 1, n):
            if (p, q) not in isaret:
                temsil[bul(q)] = bul(p)

    gruplar = {}
    for d in range(n):
        gruplar.setdefault(bul(d), []).append(d)

    # Yeni durumları başlangıçtan BFS sırasıyla numarala (q0, q1, ...)
    sira = {}
    kuyruk = deque([bul(dfa.baslangic)])
    sira[bul(dfa.baslangic)] = 0
    while kuyruk:
        g = kuyruk.popleft()
        for s in dfa.alfabe:
            h = bul(dfa.gecis[g][s])
            if h not in sira:
                sira[h] = len(sira)
                kuyruk.append(h)

    m = DFA(dfa.alfabe)
    ters = sorted(sira, key=sira.get)
    for i, g in enumerate(ters):
        m.isimler.append(f"q{i}")
        m.aciklama.append(gruplar[g])
        m.gecis.append({s: sira[bul(dfa.gecis[g][s])] for s in dfa.alfabe})
        if g in dfa.kabuller:
            m.kabuller.add(i)
    m.baslangic = 0
    return m


def tuzak_durumlari(dfa):
    """Kabul durumuna hiç ulaşamayan durumlar."""
    sonuc = set()
    for d in range(dfa.durum_sayisi):
        gorulen = {d}
        kuyruk = deque([d])
        while kuyruk:
            x = kuyruk.popleft()
            for s in dfa.alfabe:
                h = dfa.gecis[x][s]
                if h not in gorulen:
                    gorulen.add(h)
                    kuyruk.append(h)
        if not gorulen & dfa.kabuller:
            sonuc.add(d)
    return sonuc


# ---------------------------------------------------------------------------
# ÇIKTI
# ---------------------------------------------------------------------------

def kume_yaz(k):
    return "∅" if not k else "{" + ", ".join(map(str, sorted(k))) + "}"


def tablo_yaz(basliklar, satirlar):
    genislik = [len(b) for b in basliklar]
    for r in satirlar:
        for i, h in enumerate(r):
            genislik[i] = max(genislik[i], len(h))
    def satir(r):
        return "| " + " | ".join(h.ljust(genislik[i]) for i, h in enumerate(r)) + " |"
    print(satir(basliklar))
    print("|" + "|".join("-" * (w + 2) for w in genislik) + "|")
    for r in satirlar:
        print(satir(r))


def nfa_yazdir(nfa):
    print(f"Durum sayısı: {nfa.durum_sayisi}   Başlangıç: {nfa.baslangic}   Kabul: {nfa.kabul}")
    satirlar = []
    for d in range(nfa.durum_sayisi):
        gecisler = ", ".join(f"--{s if s else EPS}--> {h}" for s, h in nfa.gecisler[d]) or "-"
        on = ("→" if d == nfa.baslangic else "") + ("*" if d == nfa.kabul else "")
        satirlar.append([f"{on}{d}", gecisler])
    tablo_yaz(["Durum", "Geçişler"], satirlar)


def dfa_yazdir(dfa, nfa_kumeleri=True):
    tuzak = tuzak_durumlari(dfa)
    print(f"Durum sayısı: {dfa.durum_sayisi} (tuzak dahil)")
    basliklar = ["Durum"] + list(dfa.alfabe) + ["Kabul mü?"]
    basliklar.append("NFA kümesi" if nfa_kumeleri else "Birleştirilen")
    satirlar = []
    for i in range(dfa.durum_sayisi):
        ad = dfa.isimler[i]
        on = "→ " if i == dfa.baslangic else ("* " if i in dfa.kabuller else "")
        if i == dfa.baslangic and i in dfa.kabuller:
            on = "→* "
        etiket = on + ad + (" (tuzak)" if i in tuzak else "")
        if nfa_kumeleri:
            ek = kume_yaz(dfa.aciklama[i])
        else:
            ek = ", ".join(f"D{x}" for x in dfa.aciklama[i])
        satirlar.append([etiket]
                        + [dfa.isimler[dfa.gecis[i][s]] for s in dfa.alfabe]
                        + ["Evet" if i in dfa.kabuller else "Hayır", ek])
    tablo_yaz(basliklar, satirlar)


def alt_kume_adimlari(nfa, dfa):
    print(f"D0 = ε-kapanış({{{nfa.baslangic}}}) = {kume_yaz(dfa.aciklama[0])}")
    for i in range(dfa.durum_sayisi):
        K = dfa.aciklama[i]
        for s in dfa.alfabe:
            h = hareket(nfa, K, s)
            j = dfa.gecis[i][s]
            print(f"  hareket(D{i}, {s}) = {kume_yaz(h)}  →  ε-kapanış = "
                  f"{kume_yaz(dfa.aciklama[j])} = D{j}")


def isaret_tablosu_yazdir(dfa, isaret):
    n = dfa.durum_sayisi
    ad = dfa.isimler
    w = max(len(x) for x in ad) + 1
    print("X0 = kabul/kabul değil farkı ile işaretlendi, Xk = k. turda işaretlendi, "
          "boş = denk")
    for q in range(1, n):
        hucreler = []
        for p in range(q):
            t = isaret.get((p, q))
            hucreler.append(("X" + str(t) if t is not None else "").center(w))
        print(ad[q].ljust(w) + "|" + "|".join(hucreler) + "|")
    print(" " * w + " " + " ".join(x.center(w) for x in ad[:-1]))
    denk = [(ad[p], ad[q]) for p in range(n) for q in range(p + 1, n) if (p, q) not in isaret]
    if denk:
        print("Denk çiftler: " + ", ".join(f"({a}, {b})" for a, b in denk))
    else:
        print("Denk çift yok: DFA zaten minimum.")


def simulasyon_yazdir(dfa, kelime):
    gosterim = kelime if kelime else EPS
    iz = dfa.calistir(kelime)
    if iz is None:
        print(f"  {gosterim:<12} RED    (alfabede olmayan sembol)")
        return False
    yol = dfa.isimler[iz[0]]
    for ch, d in zip(kelime, iz[1:]):
        yol += f" -{ch}-> {dfa.isimler[d]}"
    sonuc = iz[-1] in dfa.kabuller
    print(f"  {gosterim:<12} {'KABUL' if sonuc else 'RED':<6} {yol}")
    return sonuc


def dot_yaz(dosya, ad, gecisler, baslangic, kabuller, isimler):
    """gecisler: [(kaynak, etiket, hedef), ...]"""
    with open(dosya, "w", encoding="utf-8") as f:
        f.write(f'digraph {ad} {{\n  rankdir=LR;\n  node [shape=circle];\n')
        f.write('  __bas [shape=point];\n')
        for d in kabuller:
            f.write(f'  "{isimler[d]}" [shape=doublecircle];\n')
        f.write(f'  __bas -> "{isimler[baslangic]}";\n')
        birlesik = {}
        for k, e, h in gecisler:
            birlesik.setdefault((k, h), []).append(e)
        for (k, h), etiketler in birlesik.items():
            f.write(f'  "{isimler[k]}" -> "{isimler[h]}" [label="{",".join(etiketler)}"];\n')
        f.write("}\n")


# ---------------------------------------------------------------------------
# ANA PROGRAM
# ---------------------------------------------------------------------------

def hepsini_kur(regex, alfabe=None):
    if not regex.replace(" ", ""):
        raise RegexHatasi("ifade boş; boş kelimeyi kastediyorsanız ε yazın")
    try:
        return _kur(regex, alfabe)
    except RecursionError:
        raise RegexHatasi("ifade çok uzun ya da çok iç içe (özyineleme sınırı aşıldı)") from None


def _kur(regex, alfabe):
    agac = Ayristirici(regex).ayristir()
    semboller = agac_semboller(agac)
    if alfabe:
        eksik = semboller - set(alfabe)
        if eksik:
            raise RegexHatasi(f"ifadedeki {sorted(eksik)} alfabede yok")
        alfabe = sorted(set(alfabe))
    else:
        alfabe = sorted(semboller)
    if not alfabe:
        raise RegexHatasi("ifadede hiç harf yok; alfabeyi ayrıca belirtin (Alfabe kutusu veya -A)")
    nfa = thompson(agac)
    dfa = alt_kume(nfa, alfabe)
    isaret = tablo_doldur(dfa)
    mdfa = minimize(dfa, isaret)
    return agac, nfa, dfa, isaret, mdfa


def baslik(metin):
    print()
    print("=" * 70)
    print(metin)
    print("=" * 70)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="Regex -> ε-NFA -> DFA -> Minimum DFA")
    ap.add_argument("regex", nargs="?", help='düzenli ifade, örn. "b+(b|(ca)*c)?"')
    ap.add_argument("-A", "--alfabe", help="alfabe, örn. abc (varsayılan: ifadedeki semboller)")
    ap.add_argument("-w", "--kelimeler", nargs="*", help="denenecek kelimeler (boş kelime için ε)")
    ap.add_argument("--dot", metavar="ONEK", help="Graphviz .dot dosyaları üret (ONEK_nfa.dot ...)")
    ap.add_argument("-q", "--sessiz", action="store_true", help="ara adımları yazdırma")
    ap.add_argument("--arayuzsuz", action="store_true",
                    help="görsel arayüzü açma, kelimeleri terminalde dene")
    args = ap.parse_args(argv)

    regex = args.regex
    while True:
        if regex is None:
            regex = input("Düzenli ifade: ").strip()
        try:
            sonuc = hepsini_kur(regex, args.alfabe)
            break
        except RegexHatasi as e:
            print(f"Hata: {e}")
            if args.regex is not None:   # komut satırından verildiyse tekrar sorma
                return 1
            regex = None
    agac, nfa, dfa, isaret, mdfa = sonuc

    print(f"Düzenli ifade: {regex}")
    print(f"Alfabe: {{{', '.join(dfa.alfabe)}}}")

    if not args.sessiz:
        baslik("1) THOMPSON YAPISI  →  ε-NFA")
        nfa_yazdir(nfa)

        baslik("2) ALT KÜME YAPISI  →  DFA")
        alt_kume_adimlari(nfa, dfa)
        print()
        dfa_yazdir(dfa, nfa_kumeleri=True)

        baslik("3) TABLO DOLDURMA  →  MİNİMUM DFA")
        isaret_tablosu_yazdir(dfa, isaret)
        print()
        dfa_yazdir(mdfa, nfa_kumeleri=False)

    print()
    print(f"Özet: ε-NFA {nfa.durum_sayisi} durum, DFA {dfa.durum_sayisi} durum, "
          f"Minimum DFA {mdfa.durum_sayisi} durum (tuzak dahil)")

    if args.dot:
        nfa_gecis = [(d, s if s else EPS, h)
                     for d in range(nfa.durum_sayisi) for s, h in nfa.gecisler[d]]
        dot_yaz(f"{args.dot}_nfa.dot", "ENFA", nfa_gecis, nfa.baslangic, [nfa.kabul],
                [str(i) for i in range(nfa.durum_sayisi)])
        for ad, a in (("dfa", dfa), ("min_dfa", mdfa)):
            g = [(i, s, a.gecis[i][s]) for i in range(a.durum_sayisi) for s in a.alfabe]
            dot_yaz(f"{args.dot}_{ad}.dot", ad.upper(), g, a.baslangic, a.kabuller, a.isimler)
        print(f"Graphviz dosyaları yazıldı: {args.dot}_nfa.dot, {args.dot}_dfa.dot, "
              f"{args.dot}_min_dfa.dot")

    if args.kelimeler is not None:
        baslik("4) KELİME SİMÜLASYONU (Minimum DFA)")
        for k in args.kelimeler:
            simulasyon_yazdir(mdfa, "" if k == EPS else k)

    if not args.arayuzsuz:
        print()
        print("Görsel arayüz açılıyor... (kapatınca program biter)")
        arayuzu_ac(regex, args.alfabe, sonuc)
    elif args.kelimeler is None:
        baslik("4) KELİME SİMÜLASYONU (Minimum DFA)")
        print("Kelime girin (boş kelime için ε veya boş satır, çıkmak için 'q'):")
        while True:
            try:
                k = input("> ").strip()
            except EOFError:
                break
            if k == "q":
                break
            simulasyon_yazdir(mdfa, "" if k == EPS else k)
    return 0


def arayuzu_ac(regex, alfabe, sonuc):
    """Hesaplanan sonuçları görsel arayüze (arayuz.py) verir."""
    # Bu dosya doğrudan çalıştırıldığında adı '__main__' olur; arayuz.py
    # 'import otomat' dediğinde dosyanın ikinci kez yüklenmemesi için:
    sys.modules.setdefault("otomat", sys.modules[__name__])
    klasor = os.path.dirname(os.path.abspath(__file__))
    if klasor not in sys.path:
        sys.path.insert(0, klasor)
    try:
        import arayuz
    except ImportError as e:
        print(f"Arayüz açılamadı ({e}). Terminalde denemek için: --arayuzsuz")
        return
    arayuz.main(regex, alfabe, sonuc)


if __name__ == "__main__":
    sys.exit(main())
