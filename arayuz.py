"""
BIL 305 - Regex'ten Minimum DFA'ya : Görsel arayüz (tkinter)

Çalıştırmak için:   python arayuz.py

Algoritmaların hepsi otomat.py içindedir; bu dosya yalnızca sonuçları çizer.
  - Sekmeler: ε-NFA (Thompson), DFA (alt küme), Tablo doldurma, Minimum DFA
  - Sağ panel: kelime simülasyonu (adım adım, aktif durum kırmızı yanar)
  - Fare tekerleği: yakınlaştır / uzaklaştır, sürükle: kaydır, "Sığdır": sıfırla
  - Klavye: ← / → simülasyonda geri / ileri
"""

import math
import sys
import tkinter as tk
from tkinter import font as tkfont
from collections import deque
from tkinter import ttk

from otomat import EPS, RegexHatasi, ayirt_eden_kelime, eps_kapanis, hareket, hepsini_kur, kume_yaz, tuzak_durumlari

GRUP_REGEX = "b+(b|(ca)*c)?"
GRUP_KELIMELERI = ["ε", "b", "bbb", "bc", "bbcac", "c", "bca", "bcb"]
HAZIR_IFADELER = [
    GRUP_REGEX,
    "(a|b)*abb",
    "(0|1)*01",
    "a(b|c)*a",
    "(ab|ba)+",
    "a*b*c*",
    "(a|ε)b+",
]

# Palet: lacivert-mor başlık, beyaz kartlar, mor vurgu, zümrüt (kabul), gül (red)
ARKA = "#eef1f7"          # pencere zemini
ZEMIN = "#ffffff"         # kart / çizim zemini
HEADER = "#1e1b4b"        # üst şerit
CIZGI = "#dbe1ec"         # ince kenarlıklar
MUREKKEP = "#0f172a"
ORTA = "#475569"          # ikincil yazı
SOLUK = "#94a3b8"
KENAR = "#64748b"         # ok / kenar rengi
MAVI = "#4f46e5"          # ana vurgu (indigo)
KOYU_MAVI = "#4338ca"
ACIK_MAVI = "#e0e7ff"
AKTIF = "#4f46e5"         # simülasyonda aktif durum
AKTIF_HALE = "#c7d2fe"
YESIL = "#059669"         # kabul
ACIK_YESIL = "#d1fae5"
KIRMIZI = "#e11d48"       # red / hata
ACIK_KIRMIZI = "#ffe4e9"
DENK = "#fef3c7"
TUZAK_ZEMIN = "#f1f5f9"
if sys.platform == "win32":
    YAZI, KOD = "Segoe UI", "Consolas"
elif sys.platform == "darwin":
    YAZI, KOD = "Helvetica Neue", "Menlo"
else:
    YAZI, KOD = "DejaVu Sans", "DejaVu Sans Mono"


# ---------------------------------------------------------------------------
# Graf yerleşimi: soldan sağa katmanlar
#   1. DFS ile geri dönen kenarları bul (döngüleri kır)
#   2. Kalan kenarlarda en uzun yola göre katman (sütun) ata
#   3. Her sütunda düğümleri, öncüllerinin ortalama yüksekliğine göre sırala
# ---------------------------------------------------------------------------

def etiket_adi_(u):
    """Bir düğümün tuval etiketi (ipucu bağlamak için)."""
    return f"n{u}"


def yerlesim(dugumler, kenarlar, bas, dx, dy):
    cikis = {u: [] for u in dugumler}
    for u, v in kenarlar:
        if u != v and v not in cikis[u]:
            cikis[u].append(v)

    renk = {u: 0 for u in dugumler}
    sira, geri = [], set()

    def dfs(u):
        renk[u] = 1
        sira.append(u)
        for v in cikis[u]:
            if renk[v] == 1:
                geri.add((u, v))
            elif renk[v] == 0:
                dfs(v)
        renk[u] = 2

    sys.setrecursionlimit(max(sys.getrecursionlimit(), 4 * len(dugumler) + 100))  # asla düşürme
    dfs(bas)
    for u in dugumler:
        if renk[u] == 0:
            dfs(u)

    katman = {u: 0 for u in dugumler}
    for _ in range(len(dugumler)):
        degisti = False
        for u in dugumler:
            for v in cikis[u]:
                if (u, v) not in geri and katman[v] < katman[u] + 1:
                    katman[v] = katman[u] + 1
                    degisti = True
        if not degisti:
            break

    onculler = {u: [] for u in dugumler}
    for u in dugumler:
        for v in cikis[u]:
            if (u, v) not in geri:
                onculler[v].append(u)

    sutunlar = {}
    for u in sira:
        sutunlar.setdefault(katman[u], []).append(u)

    yuk = {}

    def ortala(liste):
        for i, u in enumerate(liste):
            yuk[u] = i - (len(liste) - 1) / 2

    for liste in sutunlar.values():
        ortala(liste)
    for _ in range(4):
        for k in sorted(sutunlar)[1:]:
            liste = sutunlar[k]
            liste.sort(key=lambda u: (sum(yuk[p] for p in onculler[u]) / len(onculler[u]))
                       if onculler[u] else yuk[u])
            ortala(liste)

    konum = {u: (katman[u] * dx, yuk[u] * dy) for u in dugumler}
    return konum, geri, katman


# ---------------------------------------------------------------------------
# Otomat çizim paneli
# ---------------------------------------------------------------------------

class GrafPanel(ttk.Frame):
    def __init__(self, master, app, dx=130, dy=100):
        super().__init__(master)
        self.app, self.dx, self.dy = app, dx, dy
        self.c = tk.Canvas(self, bg=ZEMIN, highlightthickness=0)   # kart içinde, çerçevesiz
        ys = ttk.Scrollbar(self, orient="vertical", command=self.c.yview)
        xs = ttk.Scrollbar(self, orient="horizontal", command=self.c.xview)
        self.c.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)
        self.c.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.model = None
        self.son = None
        self.vurgu_d, self.vurgu_k = set(), set()
        self.zoom = 1.0
        self.c.bind("<Configure>", lambda e: self.ciz())
        self.c.bind("<MouseWheel>", self.tekerlek)          # Windows / macOS
        self.c.bind("<Button-4>", lambda e: self.tekerlek(e, 1))    # Linux yukarı
        self.c.bind("<Button-5>", lambda e: self.tekerlek(e, -1))   # Linux aşağı
        self.c.bind("<ButtonPress-1>", lambda e: self.c.scan_mark(e.x, e.y))
        self.c.bind("<B1-Motion>", lambda e: self.c.scan_dragto(e.x, e.y, gain=1))

    def ayarla(self, dugumler, kenarlar, bas):
        """dugumler: [{id, ad, kabul, tuzak, ipucu}], kenarlar: {(u, v): [etiket, ...]}"""
        ids = [d["id"] for d in dugumler]
        konum, geri, katman = yerlesim(ids, kenarlar, bas, self.dx, self.dy)
        self.model = (dugumler, kenarlar, bas, konum, geri, katman)
        self.vurgu_d, self.vurgu_k = set(), set()
        self.ciz()

    def vurgula(self, dugumler, kenarlar):
        self.vurgu_d, self.vurgu_k = set(dugumler), set(kenarlar)
        self.ciz()

    def tekerlek(self, e, yon=None):
        yon = yon if yon is not None else (1 if e.delta > 0 else -1)
        self.zoom = max(0.3, min(4.0, self.zoom * (1.12 if yon > 0 else 1 / 1.12)))
        self.ciz()

    def sigdir(self):
        self.zoom = 1.0
        self.c.xview_moveto(0)
        self.c.yview_moveto(0)
        self.ciz()

    def ciz(self):
        c = self.c
        c.delete("all")
        self.son = None
        if not self.model:
            return
        dugumler, kenarlar, bas, konum, geri, katman = self.model
        W, H = max(c.winfo_width(), 50), max(c.winfo_height(), 50)
        xs = [p[0] for p in konum.values()]
        ys = [p[1] for p in konum.values()]
        M = 85 + 12 * (max(katman.values(), default=0) > 6)
        gw, gh = max(xs) - min(xs) + 2 * M, max(ys) - min(ys) + 2 * M
        s = min(W / gw, H / gh, 1.5 * self.app.dpi) * self.zoom
        tw, th = gw * s, gh * s
        ox, oy = max(0, (W - tw) / 2), max(0, (H - th) / 2)
        c.configure(scrollregion=(0, 0, max(W, tw), max(H, th)))

        def P(u):
            x, y = konum[u]
            return ox + (x - min(xs) + M) * s, oy + (y - min(ys) + M) * s

        R = 22 * s
        font = (YAZI, -max(10, round(14 * s)))
        efont = (YAZI, -max(10, round(13 * s)), "bold")
        ok = (max(6, 11 * s), max(7, 13 * s), max(3, 5 * s))
        tuzaklar = {d["id"] for d in dugumler if d["tuzak"]}
        yer = {d["id"]: P(d["id"]) for d in dugumler}
        olcu = tkfont.Font(font=efont)

        def egri(p0, k, p1, n=28):
            """İkinci derece Bézier örnekleri (çizim ve çarpışma denetimi aynı noktaları kullanır)."""
            return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * k[0] + t * t * p1[0],
                     (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * k[1] + t * t * p1[1])
                    for t in (i / n for i in range(n + 1))]

        def kirp(p, k):
            """p merkezli düğümün kenarından, k noktasına doğru çıkış noktası."""
            ux, uy = k[0] - p[0], k[1] - p[1]
            d = math.hypot(ux, uy) or 1
            return p[0] + ux / d * R, p[1] + uy / d * R

        def yol(u, v, k):
            return egri(kirp(yer[u], k), k, kirp(yer[v], k))

        def temiz(noktalar, u, v):
            """Eğri, u ve v dışındaki hiçbir düğüme değmiyor mu?"""
            for w, (wx, wy) in yer.items():
                if w in (u, v):
                    continue
                for px, py in noktalar[2:-2]:
                    if math.hypot(px - wx, py - wy) < R + 7 * s:
                        return False
            return True

        # --- Kenar geometrisi: düğümlerin içinden geçmeyen ilk eğriyi seç -------------
        egriler = {}       # (u, v) -> (kontrol noktası, örnek noktalar)
        for (u, v) in kenarlar:
            if u == v:
                continue
            x, y = yer[u]
            qx, qy = yer[v]
            ddx, ddy = qx - x, qy - y
            L = math.hypot(ddx, ddy) or 1
            ku, kv = katman[u], katman[v]
            aralik = abs(kv - ku)
            arada = [yer[w][1] for w in konum if min(ku, kv) <= katman[w] <= max(ku, kv)]
            mx, my = (x + qx) / 2, (y + qy) / 2
            nx, ny = -ddy / L, ddx / L
            if (u, v) in geri and aralik > 0:        # geri dönüş: aradakilerin üstünden
                tepe = min(arada) - (42 + 10 * aralik) * s
                temel = (mx, 2 * tepe - my)
            elif ku < kv and aralik > 1 and (v, u) not in kenarlar:   # atlayan ok: altından
                dip = max(arada) + (42 + 10 * aralik) * s
                temel = (mx, 2 * dip - my)
            else:
                if (u, v) in geri or (v, u) in kenarlar:
                    sapma = 16
                elif aralik != 1:
                    sapma = 12 + 0.06 * L / s
                else:
                    sapma = 0
                temel = (mx + nx * 2 * sapma * s, my + ny * 2 * sapma * s)
            adaylar = [temel] + [(mx + nx * 2 * a * s, my + ny * 2 * a * s)
                                 for a in (22, -22, 42, -42, 68, -68, 100, -100, 140, -140)]
            secilen = None
            for k in adaylar:
                nk = yol(u, v, k)
                if temiz(nk, u, v):
                    secilen = (k, nk)
                    break
            egriler[(u, v)] = secilen or (temel, yol(u, v, temel))

        # --- Kendine dönüşler: yanındaki oklardan en uzak yöne ------------------------
        gelen = {u: [] for u in yer}          # düğüme bağlı okların çıkış açıları
        for (u, v), (k, _) in egriler.items():
            gelen[u].append(math.atan2(k[1] - yer[u][1], k[0] - yer[u][0]))
            gelen[v].append(math.atan2(k[1] - yer[v][1], k[0] - yer[v][0]))
        gelen.setdefault(bas, []).append(math.pi)     # başlangıç oku soldan gelir

        def aci_farki(a, b):
            d = abs(a - b) % (2 * math.pi)
            return min(d, 2 * math.pi - d)

        yonler = [-math.pi / 2, math.pi / 2, -math.pi / 4, -3 * math.pi / 4,
                  math.pi / 4, 3 * math.pi / 4, 0.0, math.pi]
        donusler = {}      # u -> (yön)
        for (u, v) in kenarlar:
            if u == v:
                donusler[u] = max(yonler, key=lambda f: (
                    round(min((aci_farki(f, a) for a in gelen[u]), default=9), 3),
                    -yonler.index(f)))

        def donus_noktasi(u, f, dis, yan):
            """Düğüme göre (dışarı=dis, yana=yan) yerel koordinatını tuval noktasına çevirir."""
            x, y = yer[u]
            return (x + math.cos(f) * dis + math.cos(f + math.pi / 2) * yan,
                    y + math.sin(f) * dis + math.sin(f + math.pi / 2) * yan)

        # --- Etiket yerleşimi: düğümlere ve birbirine çarpmayan ilk konum ---------------
        yerlesen = []      # (x1, y1, x2, y2)
        etiketler_son = []

        def kutu(merkez, metin):
            w, h = olcu.measure(metin) + 8, olcu.metrics("linespace") + 2
            return (merkez[0] - w / 2, merkez[1] - h / 2, merkez[0] + w / 2, merkez[1] + h / 2)

        def carpiyor(k):
            for wx, wy in yer.values():
                en_x = min(max(wx, k[0]), k[2])
                en_y = min(max(wy, k[1]), k[3])
                if math.hypot(wx - en_x, wy - en_y) < R + 3 * s:
                    return True
            return any(k[0] < o[2] + 2 and o[0] < k[2] + 2 and k[1] < o[3] + 2 and o[1] < k[3] + 2
                       for o in yerlesen)

        for (u, v), etk in kenarlar.items():       # önce kendine dönüşlerin etiketleri
            if u == v:
                m = ",".join(etk)
                nokta = donus_noktasi(u, donusler[u], 2.75 * R, 0)
                k = kutu(nokta, m)
                yerlesen.append(k)
                etiketler_son.append(((u, v), nokta, m, k))
        for (u, v), etk in kenarlar.items():
            if u == v:
                continue
            m = ",".join(etk)
            k0, noktalar = egriler[(u, v)]
            secim = None
            for t in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74, 0.18, 0.82):
                a, b = yer[u], yer[v]
                nokta = egri(kirp(a, k0), k0, kirp(b, k0), n=1000)[int(t * 1000)]
                kt = kutu(nokta, m)
                if not carpiyor(kt):
                    secim = (nokta, kt)
                    break
            if secim is None:
                nokta = noktalar[len(noktalar) // 2]
                secim = (nokta, kutu(nokta, m))
            yerlesen.append(secim[1])
            etiketler_son.append(((u, v), secim[0], m, secim[1]))

        # --- Çizim: oklar, düğümler, etiketler (etiketler en üstte, hep okunur) --------
        for (u, v) in kenarlar:
            on = (u, v) in self.vurgu_k
            soluk = v in tuzaklar and not on
            renk = AKTIF if on else (SOLUK if soluk else KENAR)
            kal = max(1.4, (3.2 if on else 1.6) * s)
            if u == v:
                f = donusler[u]
                nok = [donus_noktasi(u, f, 0.85 * R, -0.55 * R), donus_noktasi(u, f, 2.8 * R, -1.2 * R),
                       donus_noktasi(u, f, 2.8 * R, 1.2 * R), donus_noktasi(u, f, 0.85 * R, 0.55 * R)]
                c.create_line(*[q for pt in nok for q in pt], smooth=True, arrow="last",
                              arrowshape=ok, width=kal, fill=renk)
            else:
                c.create_line(*[q for pt in egriler[(u, v)][1] for q in pt], arrow="last",
                              arrowshape=ok, width=kal, fill=renk, capstyle="round",
                              joinstyle="round")

        for d in dugumler:
            u = d["id"]
            x, y = yer[u]
            on = u in self.vurgu_d
            if u == bas:
                c.create_line(x - R - 40 * s, y, x - R, y, arrow="last", arrowshape=ok,
                              width=max(1.5, 2.4 * s), fill=MAVI)
            etiket_adi = etiket_adi_(u)
            if on:
                c.create_oval(x - R - 7 * s, y - R - 7 * s, x + R + 7 * s, y + R + 7 * s,
                              fill=AKTIF_HALE, outline="", tags=etiket_adi)
                dolgu, cizgi, yazi = AKTIF, AKTIF, ZEMIN
            elif d["tuzak"]:
                dolgu, cizgi, yazi = TUZAK_ZEMIN, SOLUK, SOLUK
            elif d["kabul"]:
                dolgu, cizgi, yazi = ACIK_YESIL, YESIL, MUREKKEP
            else:
                dolgu, cizgi, yazi = ZEMIN, KENAR, MUREKKEP
            if not d["tuzak"] or on:   # hafif gölge
                c.create_oval(x - R + 2 * s, y - R + 4 * s, x + R + 2 * s, y + R + 4 * s,
                              fill="#e3e8f1", outline="", tags=etiket_adi)
            ek = {"dash": (4, 3)} if d["tuzak"] and not on else {}
            c.create_oval(x - R, y - R, x + R, y + R, fill=dolgu, outline=cizgi,
                          width=max(1.5, 2.2 * s), tags=etiket_adi, **ek)
            if d["kabul"]:
                r2 = R - 5 * s
                c.create_oval(x - r2, y - r2, x + r2, y + r2,
                              outline=ZEMIN if on else YESIL,
                              width=max(1, 1.6 * s), tags=etiket_adi)
            c.create_text(x, y, text=d["ad"], fill=yazi, font=font, tags=etiket_adi)
            c.tag_bind(etiket_adi, "<Enter>", lambda e, t=d["ipucu"]: self.app.ipucu(t))
            c.tag_bind(etiket_adi, "<Leave>", lambda e: self.app.ipucu(""))

        for kenar, nokta, metin, k in etiketler_son:
            on = kenar in self.vurgu_k
            soluk = kenar[1] in tuzaklar and not on
            renk = AKTIF if on else (SOLUK if soluk else ORTA)
            c.create_rectangle(k[0], k[1], k[2], k[3], fill=ZEMIN, outline=CIZGI)
            c.create_text(nokta[0], nokta[1], text=metin, fill=renk, font=efont)

        # Testler ve hata ayıklama için son çizimin geometrisi
        self.son = dict(R=R, dugumler=yer, etiketler=[(e[0], e[3]) for e in etiketler_son],
                        egriler={k: v[1] for k, v in egriler.items()})


# ---------------------------------------------------------------------------
# Ana pencere
# ---------------------------------------------------------------------------

def tablo_kur(agac, sutunlar, satirlar, genislikler=None):
    """Sütun genişlikleri içeriğe göre ayarlanır; uzun kümeler kesilmez."""
    agac.delete(*agac.get_children())
    agac["columns"] = sutunlar
    agac["show"] = "headings"
    govde = tkfont.Font(font=(KOD, 10, "bold"))
    baslik = tkfont.Font(font=(YAZI, 10, "bold"))
    for i, ad in enumerate(sutunlar):
        en = baslik.measure(ad) + 28
        for degerler, _ in satirlar:
            en = max(en, govde.measure(str(degerler[i])) + 24)
        agac.heading(ad, text=ad)
        agac.column(ad, width=en, minwidth=en, anchor="w" if i == 0 or en > 130 else "center",
                    stretch=i == len(sutunlar) - 1)
    for degerler, etiket in satirlar:
        agac.insert("", "end", values=degerler, tags=(etiket,))


def kaydirmali_tablo(ust):
    cerceve = ttk.Frame(ust)
    agac = ttk.Treeview(cerceve, height=6)
    ys = ttk.Scrollbar(cerceve, orient="vertical", command=agac.yview)
    xs = ttk.Scrollbar(cerceve, orient="horizontal", command=agac.xview)
    agac.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
    agac.grid(row=0, column=0, sticky="nsew")
    ys.grid(row=0, column=1, sticky="ns")
    xs.grid(row=1, column=0, sticky="ew")
    cerceve.rowconfigure(0, weight=1)
    cerceve.columnconfigure(0, weight=1)
    agac.tag_configure("kabul", foreground=YESIL, font=(YAZI, 10, "bold"))
    agac.tag_configure("tuzak", foreground=SOLUK)
    agac.tag_configure("yeni", background="#f5f7ff")
    return cerceve, agac


class Uygulama(tk.Tk):
    def __init__(self, regex=GRUP_REGEX, alfabe="", hazir=None):
        """hazir: otomat.hepsini_kur()'un sonucu; verilirse algoritma tekrar çalıştırılmaz."""
        super().__init__()
        self._ilk = (regex, alfabe, hazir)
        self.title("Regex → ε-NFA → DFA → Minimum DFA")
        self.geometry("1400x860")
        self.minsize(1000, 640)
        try:
            self.state("zoomed")  # Windows'ta tam ekran aç
        except tk.TclError:
            pass
        self.configure(bg=ARKA)
        self.dpi = float(self.tk.call("tk", "scaling")) / (96 / 72)
        self.sonuc = None
        self.sim = None
        self.oynuyor = False
        self.tur = 0
        self._stiller()
        self._ust_cubuk()
        self._govde()
        self._alt_cubuk()
        self.bind_all("<Right>", lambda e: self._ok(e, 1))
        self.bind_all("<Left>", lambda e: self._ok(e, -1))
        self.after(50, self.olustur)

    # --- Görünüm --------------------------------------------------------

    def _stiller(self):
        st = ttk.Style(self)
        st.theme_use("clam")   # her platformda aynı, özelleştirilebilir görünüm
        st.configure(".", font=(YAZI, 10), background=ZEMIN, foreground=MUREKKEP,
                     bordercolor=CIZGI, lightcolor=ZEMIN, darkcolor=ZEMIN, focuscolor=ZEMIN)
        st.configure("TFrame", background=ZEMIN)
        st.configure("TLabel", background=ZEMIN, foreground=MUREKKEP)
        st.configure("TPanedwindow", background=ARKA)
        st.configure("TSeparator", background=CIZGI)
        # Üst şerit
        st.configure("Ust.TFrame", background=HEADER)
        st.configure("UstBaslik.TLabel", background=HEADER, foreground="#ffffff",
                     font=(YAZI, 20, "bold"))
        st.configure("UstAlt.TLabel", background=HEADER, foreground="#a5b4fc", font=(YAZI, 11))
        st.configure("UstKucuk.TLabel", background=HEADER, foreground="#818cf8",
                     font=(YAZI, 9))
        st.configure("UstEtiket.TLabel", background=HEADER, foreground="#e0e7ff",
                     font=(YAZI, 10, "bold"))
        st.configure("Ust.TCheckbutton", background=HEADER, foreground="#e0e7ff")
        st.map("Ust.TCheckbutton", background=[("active", HEADER)],
               foreground=[("active", "#ffffff")])
        # Metin etiketleri
        st.configure("Ozet.TLabel", background=ARKA, foreground=MAVI, font=(YAZI, 12, "bold"))
        st.configure("Hata.TLabel", background=ARKA, foreground=KIRMIZI, font=(YAZI, 12, "bold"))
        st.configure("Ara.TLabel", font=(YAZI, 11, "bold"), foreground=MUREKKEP)
        st.configure("Kucuk.TLabel", font=(YAZI, 9), foreground=ORTA)
        st.configure("Durum.TLabel", font=(YAZI, 9), foreground=ORTA, background=ARKA)
        # Düğmeler
        st.configure("TButton", background="#e8ecf4", foreground=MUREKKEP, borderwidth=0,
                     padding=(12, 6), font=(YAZI, 10))
        st.map("TButton", background=[("pressed", "#cbd5e1"), ("active", "#dbe1ec")])
        st.configure("Accent.TButton", background=MAVI, foreground="#ffffff",
                     font=(YAZI, 10, "bold"), padding=(16, 6))
        st.map("Accent.TButton", background=[("pressed", "#3730a3"), ("active", KOYU_MAVI)])
        # Giriş kutuları
        st.configure("TEntry", fieldbackground="#ffffff", padding=6, bordercolor=CIZGI)
        st.configure("TCombobox", fieldbackground="#ffffff", padding=6, arrowcolor=MAVI,
                     background="#e8ecf4", bordercolor=CIZGI)
        st.map("TCombobox", fieldbackground=[("readonly", "#ffffff")])
        # Sekmeler
        st.configure("TNotebook", background=ARKA, borderwidth=0, tabmargins=(2, 6, 2, 0))
        st.configure("TNotebook.Tab", font=(YAZI, 11), padding=(20, 10), background="#dfe5f0",
                     foreground=ORTA, borderwidth=0)
        st.map("TNotebook.Tab", background=[("selected", ZEMIN), ("active", "#eceff8")],
               foreground=[("selected", MAVI), ("active", MUREKKEP)],
               expand=[("selected", (0, 0, 0, 2))])
        # Tablolar
        st.configure("Treeview", font=(KOD, 10), rowheight=int(26 * self.dpi),
                     background=ZEMIN, fieldbackground=ZEMIN, borderwidth=0)
        st.map("Treeview", background=[("selected", ACIK_MAVI)],
               foreground=[("selected", MUREKKEP)])
        st.configure("Treeview.Heading", font=(YAZI, 10, "bold"), background="#eef2ff",
                     foreground="#3730a3", relief="flat", padding=(6, 7))
        st.map("Treeview.Heading", background=[("active", "#e0e7ff")])
        st.configure("TScrollbar", background="#cbd5e1", troughcolor=ARKA, borderwidth=0,
                     arrowsize=12, relief="flat")
        st.map("TScrollbar", background=[("active", "#94a3b8")])

    def _ust_cubuk(self):
        ust = ttk.Frame(self, style="Ust.TFrame", padding=(24, 16, 24, 16))
        ust.pack(fill="x")
        baslik = ttk.Frame(ust, style="Ust.TFrame")
        baslik.grid(row=0, column=0, columnspan=9, sticky="w")
        ttk.Label(baslik, text="Regex → Minimum DFA", style="UstBaslik.TLabel").pack(anchor="w")
        ttk.Label(baslik, text="ε-NFA  ·  alt küme  ·  tablo doldurma  ·  kelime simülasyonu",
                  style="UstAlt.TLabel").pack(anchor="w", pady=(2, 0))

        ttk.Label(ust, text="Düzenli ifade", style="UstEtiket.TLabel").grid(
            row=1, column=0, sticky="w", pady=(14, 0))
        ttk.Label(ust, text="Alfabe", style="UstEtiket.TLabel").grid(
            row=1, column=1, sticky="w", pady=(14, 0), padx=(16, 0))

        self.regex_var = tk.StringVar(value=self._ilk[0])
        self.regex_kutu = ttk.Combobox(ust, textvariable=self.regex_var, values=HAZIR_IFADELER,
                                       font=(KOD, 14), width=28)
        self.regex_kutu.grid(row=2, column=0, pady=(4, 0), sticky="w")
        self.regex_kutu.bind("<Return>", lambda e: self.olustur())
        self.regex_kutu.bind("<<ComboboxSelected>>", lambda e: self.olustur())

        self.alfabe_var = tk.StringVar(value=self._ilk[1])
        a = ttk.Entry(ust, textvariable=self.alfabe_var, font=(KOD, 14), width=8)
        a.grid(row=2, column=1, padx=(16, 0), pady=(4, 0), sticky="w")
        a.bind("<Return>", lambda e: self.olustur())
        ttk.Label(ust, text="boş = ifadedeki harfler", style="UstKucuk.TLabel").grid(
            row=3, column=1, sticky="w", padx=(16, 0))

        ttk.Button(ust, text="Oluştur", style="Accent.TButton", command=self.olustur).grid(
            row=2, column=2, padx=(16, 0), pady=(4, 0))
        ttk.Button(ust, text="ε ekle", width=6,
                   command=lambda: self.regex_kutu.insert("insert", EPS)).grid(
            row=2, column=3, padx=(8, 0), pady=(4, 0))
        self.tuzak_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(ust, text="Tuzak durumunu göster", variable=self.tuzak_var,
                        style="Ust.TCheckbutton", command=self._dfa_ciz).grid(
            row=2, column=4, padx=(20, 0), pady=(4, 0))
        ust.columnconfigure(8, weight=1)

        self.ozet = ttk.Label(self, text="", style="Ozet.TLabel", padding=(24, 12, 24, 6))
        self.ozet.pack(fill="x")

    def _govde(self):
        govde = ttk.PanedWindow(self, orient="horizontal")
        govde.pack(fill="both", expand=True, padx=20, pady=(0, 6))
        self.nb = ttk.Notebook(govde)
        kart = tk.Frame(govde, bg=ZEMIN, highlightbackground=CIZGI, highlightthickness=1)
        sag = ttk.Frame(kart, padding=(18, 16, 18, 12))
        sag.pack(fill="both", expand=True)
        govde.add(self.nb, weight=5)
        govde.add(kart, weight=1)
        self.govde, self.kart = govde, kart
        kart.bind("<Configure>", self._kart_boyutu)
        self.after(250, self._sash_ayarla)

        # 1) ε-NFA
        f1 = ttk.PanedWindow(self.nb, orient="vertical")
        self.nfa_graf = GrafPanel(f1, self, dx=92, dy=86)
        alt1 = ttk.Frame(f1, padding=(0, 6, 0, 0))
        self.nfa_bilgi = ttk.Label(alt1, text="", style="Ara.TLabel")
        self.nfa_bilgi.pack(anchor="w")
        t1, self.nfa_tablo = kaydirmali_tablo(alt1)
        t1.pack(fill="both", expand=True)
        f1.add(self.nfa_graf, weight=3)
        f1.add(alt1, weight=1)
        self.nb.add(f1, text="1. ε-NFA (Thompson)")

        # 2) DFA
        f2 = ttk.PanedWindow(self.nb, orient="vertical")
        self.dfa_graf = GrafPanel(f2, self, dx=150, dy=110)
        alt2 = ttk.Frame(f2, padding=(0, 6, 0, 0))
        self.d0_bilgi = ttk.Label(alt2, text="", style="Ara.TLabel")
        self.d0_bilgi.grid(row=0, column=0, sticky="w")
        ttk.Label(alt2, text="DFA geçiş tablosu", style="Ara.TLabel").grid(
            row=0, column=1, sticky="w", padx=(12, 0))
        ta, self.adim_tablo = kaydirmali_tablo(alt2)
        tb, self.dfa_tablo = kaydirmali_tablo(alt2)
        ta.grid(row=1, column=0, sticky="nsew")
        tb.grid(row=1, column=1, sticky="nsew", padx=(12, 0))
        alt2.columnconfigure(0, weight=1)
        alt2.columnconfigure(1, weight=1)
        alt2.rowconfigure(1, weight=1)
        f2.add(self.dfa_graf, weight=3)
        f2.add(alt2, weight=2)
        self.nb.add(f2, text="2. DFA (Alt küme)")

        # 3) Tablo doldurma
        f3 = ttk.Frame(self.nb, padding=10)
        ust3 = ttk.Frame(f3)
        ust3.pack(fill="x")
        ttk.Button(ust3, text="◀ Önceki tur", command=lambda: self._tur_degis(-1)).pack(side="left")
        ttk.Button(ust3, text="Sonraki tur ▶", command=lambda: self._tur_degis(1)).pack(
            side="left", padx=6)
        self.tur_etiket = ttk.Label(ust3, text="", style="Ara.TLabel")
        self.tur_etiket.pack(side="left", padx=12)
        ic3 = ttk.PanedWindow(f3, orient="horizontal")
        ic3.pack(fill="both", expand=True, pady=(8, 0))
        self.ucgen = tk.Canvas(ic3, bg=ZEMIN, highlightthickness=0, width=int(560 * self.dpi))
        self.ucgen.bind("<Configure>", lambda e: self._ucgen_ciz())
        sag3 = ttk.Frame(ic3, padding=(12, 0, 0, 0))
        ttk.Label(sag3, text="İşaretlenme nedenleri", style="Ara.TLabel").pack(anchor="w")
        kutu = ttk.Frame(sag3)
        kutu.pack(fill="both", expand=True, pady=(6, 0))
        self.nedenler = tk.Text(kutu, wrap="word", font=(YAZI, 12), relief="flat",
                                bg="#f8fafc", fg=MUREKKEP, padx=14, pady=10, height=10,
                                width=34, highlightthickness=1, highlightbackground=CIZGI,
                                cursor="arrow", spacing3=2)
        ys3 = ttk.Scrollbar(kutu, orient="vertical", command=self.nedenler.yview)
        self.nedenler.configure(yscrollcommand=ys3.set)
        ys3.pack(side="right", fill="y")
        self.nedenler.pack(side="left", fill="both", expand=True)
        t = self.nedenler
        t.tag_configure("tur", font=(YAZI, 12, "bold"), foreground="#ffffff", background=MAVI,
                        spacing1=12, spacing3=6, lmargin1=0, lmargin2=0)
        t.tag_configure("cift", font=(KOD, 12, "bold"), foreground=MUREKKEP, spacing1=8)
        t.tag_configure("neden", foreground=ORTA, lmargin1=18, lmargin2=18)
        t.tag_configure("kelime", foreground=MAVI, font=(YAZI, 12, "bold"), lmargin1=18,
                        lmargin2=18)
        t.tag_configure("denk", font=(YAZI, 12, "bold"), foreground=YESIL, background=ACIK_YESIL,
                        spacing1=14, spacing3=6, lmargin1=6, lmargin2=6)
        ic3.add(self.ucgen, weight=3)
        ic3.add(sag3, weight=2)
        self.ic3 = ic3
        self.nb.add(f3, text="3. Tablo doldurma")

        # 4) Minimum DFA
        f4 = ttk.PanedWindow(self.nb, orient="vertical")
        self.min_graf = GrafPanel(f4, self, dx=150, dy=110)
        alt4 = ttk.Frame(f4, padding=(0, 6, 0, 0))
        ttk.Label(alt4, text="Minimum DFA geçiş tablosu", style="Ara.TLabel").pack(anchor="w")
        t4, self.min_tablo = kaydirmali_tablo(alt4)
        t4.pack(fill="both", expand=True)
        f4.add(self.min_graf, weight=3)
        f4.add(alt4, weight=1)
        self.nb.add(f4, text="4. Minimum DFA")

        self.nb.bind("<<NotebookTabChanged>>", lambda e: self._sekme_degisti())
        self._sim_paneli(sag)

    def _sim_paneli(self, sag):
        ttk.Label(sag, text="Kelime simülasyonu", style="Ara.TLabel").pack(anchor="w")
        satir = ttk.Frame(sag)
        satir.pack(fill="x", pady=(6, 4))
        self.kelime_var = tk.StringVar(value="bbcac" if self._ilk[0] == GRUP_REGEX else "")
        k = ttk.Entry(satir, textvariable=self.kelime_var, font=(KOD, 14), width=12)
        k.pack(side="left", fill="x", expand=True)
        k.bind("<Return>", lambda e: self.sim_baslat())
        ttk.Button(satir, text="Dene", style="Accent.TButton", command=self.sim_baslat).pack(side="left", padx=(6, 0))
        ttk.Label(sag, text="Boş kelime için ε yazın veya boş bırakın.",
                  style="Kucuk.TLabel").pack(anchor="w")

        ttk.Label(sag, text="Örnek kelimeler", style="Kucuk.TLabel").pack(anchor="w", pady=(10, 2))
        self.ornek_cerceve = ttk.Frame(sag)
        self.ornek_cerceve.pack(fill="x")

        self.serit = tk.Canvas(sag, bg=ZEMIN, height=int(74 * self.dpi), highlightthickness=0)
        self.serit.pack(fill="x", pady=(14, 6))
        self.serit.bind("<Configure>", lambda e: self._serit_ciz())

        dugmeler = ttk.Frame(sag)
        dugmeler.pack(fill="x")
        for metin, komut in (("⏮", lambda: self.sim_git(0)), ("◀", lambda: self.sim_adim(-1)),
                             ("▶", lambda: self.sim_adim(1)), ("⏭", lambda: self.sim_git(10**9))):
            ttk.Button(dugmeler, text=metin, width=4, command=komut).pack(side="left", padx=(0, 4))
        self.oynat_dugme = ttk.Button(dugmeler, text="Oynat", command=self.oynat)
        self.oynat_dugme.pack(side="left", padx=(6, 0))

        self.adim_etiket = tk.Label(sag, text="", font=(YAZI, 11), bg="#f1f5f9", fg=MUREKKEP,
                                    justify="left", anchor="w", padx=12, pady=10,
                                    wraplength=int(290 * self.dpi))
        self.adim_etiket.pack(fill="x", pady=(14, 8))
        self.sonuc_etiket = tk.Label(sag, text="", font=(YAZI, 26, "bold"), bg=ZEMIN,
                                     padx=18, pady=6)
        self.sonuc_etiket.pack(anchor="w", pady=(4, 0))
        self.sonuc_aciklama = tk.Label(sag, text="", font=(YAZI, 10), bg=ZEMIN, fg="#5b616b",
                                       justify="left", anchor="w", wraplength=int(300 * self.dpi))
        self.sonuc_aciklama.pack(fill="x")

        ttk.Separator(sag).pack(fill="x", pady=14)
        ttk.Label(sag, text="Gösterim", style="Ara.TLabel").pack(anchor="w")
        for metin in ("→  başlangıç durumu",
                      "◎  kabul durumu (çift halka, yeşil)",
                      "◌  tuzak durumu (kesikli, gri)",
                      "●  simülasyonda aktif durum (mor)",
                      "Fare tekerleği: yakınlaştır, sürükle: kaydır"):
            ttk.Label(sag, text=metin, style="Kucuk.TLabel").pack(anchor="w")
        ttk.Button(sag, text="Çizimi sığdır", command=self._sigdir).pack(anchor="w", pady=(8, 0))

    def _kart_boyutu(self, e):
        """Sağ panel genişledikçe/daraldıkça uzun metinler panele sığacak şekilde kaydırılır."""
        wl = max(180, e.width - int(70 * self.dpi))
        for w in (self.adim_etiket, self.sonuc_aciklama):
            w.configure(wraplength=wl)

    def _sash_ayarla(self):
        """Sağ panele en az ~420 px ver (yoksa metinler kesilir)."""
        W = self.govde.winfo_width()
        if W > 1:
            self.govde.sashpos(0, max(int(W * 0.45), W - int(430 * self.dpi)))

    def _alt_cubuk(self):
        self.durum = ttk.Label(self, text="", style="Durum.TLabel", padding=(24, 2, 24, 8))
        self.durum.pack(fill="x")

    def ipucu(self, metin):
        self.durum.configure(text=metin)

    # --- Kurulum --------------------------------------------------------

    def olustur(self):
        self.oynuyor = False
        regex = self.regex_var.get().strip()
        hazir, self._ilk = self._ilk[2], (regex, "", None)
        try:
            if hazir is not None:   # otomat.py'den gelen sonuçlar
                agac, nfa, dfa, isaret, mdfa = hazir
            else:
                agac, nfa, dfa, isaret, mdfa = hepsini_kur(regex, self.alfabe_var.get().strip() or None)
        except RegexHatasi as e:
            self.ozet.configure(text=f"Hata: {e}", style="Hata.TLabel")
            return
        self.sonuc = dict(regex=regex, nfa=nfa, dfa=dfa, isaret=isaret, m=mdfa)
        self.sim = None   # eski ifadenin simülasyonu yeni otomata uygulanmasın
        self.ozet.configure(
            style="Ozet.TLabel",
            text=f"Alfabe {{{', '.join(dfa.alfabe)}}}      ε-NFA: {nfa.durum_sayisi} durum   →   "
                 f"DFA: {dfa.durum_sayisi} durum   →   Minimum DFA: {mdfa.durum_sayisi} durum"
                 f"   (tuzak dahil)")

        self._nfa_kur()
        self._dfa_ciz()
        self._dfa_tablolari()
        maks = max(isaret.values(), default=-1)
        self.tur_son = maks + 1
        self.tur = self.tur_son
        self._ucgen_ciz()
        self._min_tablo()
        self._ornekleri_kur()
        self.sim_baslat()

    def _nfa_kur(self):
        nfa = self.sonuc["nfa"]
        dugumler = [dict(id=i, ad=str(i), kabul=i == nfa.kabul, tuzak=False,
                         ipucu=f"NFA durumu {i}   ε-kapanışı: {kume_yaz(eps_kapanis(nfa, [i]))}")
                    for i in range(nfa.durum_sayisi)]
        kenarlar = {}
        for d in range(nfa.durum_sayisi):
            for s, h in nfa.gecisler[d]:
                kenarlar.setdefault((d, h), []).append(s if s else EPS)
        self.nfa_graf.ayarla(dugumler, kenarlar, nfa.baslangic)

        self.nfa_bilgi.configure(
            text=f"Başlangıç: {nfa.baslangic}    Kabul: {nfa.kabul}    "
                 f"ε-kapanış({nfa.baslangic}) = {kume_yaz(eps_kapanis(nfa, [nfa.baslangic]))}")
        semboller = list(self.sonuc["dfa"].alfabe) + [EPS]
        satirlar = []
        for d in range(nfa.durum_sayisi):
            hucre = []
            for s in semboller:
                hedef = {h for x, h in nfa.gecisler[d] if (x or EPS) == s}
                hucre.append(kume_yaz(hedef) if hedef else "-")
            on = ("→ " if d == nfa.baslangic else "") + ("* " if d == nfa.kabul else "")
            satirlar.append(([on + str(d)] + hucre, "kabul" if d == nfa.kabul else ""))
        tablo_kur(self.nfa_tablo, ["Durum"] + semboller, satirlar)

    def _dfa_modeli(self, dfa, ipucu):
        tuzak = tuzak_durumlari(dfa)
        gizli = set() if self.tuzak_var.get() else tuzak - {dfa.baslangic}
        dugumler = [dict(id=i, ad=dfa.isimler[i], kabul=i in dfa.kabuller, tuzak=i in tuzak,
                         ipucu=ipucu(i))
                    for i in range(dfa.durum_sayisi) if i not in gizli]
        kenarlar = {}
        for i in range(dfa.durum_sayisi):
            for s in dfa.alfabe:
                j = dfa.gecis[i][s]
                if i not in gizli and j not in gizli:
                    kenarlar.setdefault((i, j), []).append(s)
        return dugumler, kenarlar, dfa.baslangic

    def _dfa_ciz(self):
        if not self.sonuc:
            return
        dfa, m = self.sonuc["dfa"], self.sonuc["m"]
        tuz = tuzak_durumlari(dfa)
        self.dfa_graf.ayarla(*self._dfa_modeli(
            dfa, lambda i: f"{dfa.isimler[i]} = NFA kümesi {kume_yaz(dfa.aciklama[i])}"
                           + ("   (tuzak: kabule hiç ulaşamaz)" if i in tuz else "")))
        self.min_graf.ayarla(*self._dfa_modeli(
            m, lambda i: f"{m.isimler[i]} = " + ", ".join(dfa.isimler[x] for x in m.aciklama[i])
                         + (" birleştirildi" if len(m.aciklama[i]) > 1 else "")))
        self._vurgula()

    def _dfa_tablolari(self):
        nfa, dfa = self.sonuc["nfa"], self.sonuc["dfa"]
        self.d0_bilgi.configure(
            text=f"Alt küme adımları:  D0 = ε-kapanış({{{nfa.baslangic}}}) = "
                 f"{kume_yaz(dfa.aciklama[0])}")
        goruldu = {0}
        satirlar = []
        for i in range(dfa.durum_sayisi):
            for s in dfa.alfabe:
                j = dfa.gecis[i][s]
                yeni = j not in goruldu
                goruldu.add(j)
                satirlar.append(([f"D{i}", s, kume_yaz(hareket(nfa, dfa.aciklama[i], s)),
                                  kume_yaz(dfa.aciklama[j]), f"D{j}" + ("  (yeni)" if yeni else "")],
                                 "yeni" if yeni else ""))
        tablo_kur(self.adim_tablo, ["Durum", "Sembol", "hareket", "ε-kapanış", "Sonuç"], satirlar,
                  [70, 70, 150, 260, 110])
        self._dfa_tablo(self.dfa_tablo, dfa,
                        lambda i: kume_yaz(dfa.aciklama[i]), "NFA kümesi")

    def _dfa_tablo(self, agac, dfa, ek, ek_baslik):
        tuz = tuzak_durumlari(dfa)
        satirlar = []
        for i in range(dfa.durum_sayisi):
            on = "→ " if i == dfa.baslangic else ""
            on += "* " if i in dfa.kabuller else ""
            ad = on + dfa.isimler[i] + (" (tuzak)" if i in tuz else "")
            satirlar.append(([ad] + [dfa.isimler[dfa.gecis[i][s]] for s in dfa.alfabe]
                             + ["Evet" if i in dfa.kabuller else "Hayır", ek(i)],
                             "kabul" if i in dfa.kabuller else ("tuzak" if i in tuz else "")))
        tablo_kur(agac, ["Durum"] + list(dfa.alfabe) + ["Kabul mü?", ek_baslik], satirlar,
                  [110] + [55] * len(dfa.alfabe) + [95, 260])

    def _min_tablo(self):
        dfa, m = self.sonuc["dfa"], self.sonuc["m"]
        self._dfa_tablo(self.min_tablo, m,
                        lambda i: ", ".join(dfa.isimler[x] for x in m.aciklama[i]), "Birleştirilen")

    # --- Tablo doldurma ---------------------------------------------------

    def _neden(self, p, q):
        """(açıklama, ayırt eden kelime) döndürür."""
        dfa, isaret = self.sonuc["dfa"], self.sonuc["isaret"]
        ad = dfa.isimler
        r = isaret[(p, q)]
        kelime = ayirt_eden_kelime(dfa, p, q)
        gosterim = EPS if kelime == "" else kelime
        if r == 0:
            kabul = p if p in dfa.kabuller else q
            return f"{ad[kabul]} kabul durumu, diğeri değil", gosterim
        for sembol in dfa.alfabe:
            a, b = dfa.gecis[p][sembol], dfa.gecis[q][sembol]
            k = (min(a, b), max(a, b))
            if a != b and isaret.get(k, r) < r:
                return (f"'{sembol}' okununca ({ad[a]}, {ad[b]}) çiftine gidiyorlar; "
                        f"o çift tur {isaret[k]}'de zaten işaretlenmişti"), gosterim
        return "", gosterim

    def _tur_degis(self, d):
        if self.sonuc:
            self.tur = max(0, min(self.tur_son, self.tur + d))
            self._ucgen_ciz()

    def _ucgen_ciz(self):
        c = self.ucgen
        c.delete("all")
        if not self.sonuc:
            return
        dfa, isaret = self.sonuc["dfa"], self.sonuc["isaret"]
        n, ad, tur = dfa.durum_sayisi, dfa.isimler, self.tur
        son = tur >= self.tur_son

        if son:
            self.tur_etiket.configure(text=f"Son (tur {self.tur_son}): yeni işaret çıkmadı, "
                                           "işaretsiz kalan çiftler denktir")
        elif tur == 0:
            self.tur_etiket.configure(text="Tur 0: kabul olan / olmayan çiftler işaretlenir")
        else:
            self.tur_etiket.configure(text=f"Tur {tur}: gidilen çift işaretliyse bu çift de "
                                           "işaretlenir")

        # Nedenler listesi
        t = self.nedenler
        t.configure(state="normal")
        t.delete("1.0", "end")
        for r in range(0, min(tur, self.tur_son - 1) + 1):
            ciftler = sorted(k for k, v in isaret.items() if v == r)
            if not ciftler:
                continue
            t.insert("end", f" Tur {r} · {len(ciftler)} çift işaretlendi \n", "tur")
            for p, q in ciftler:
                neden, kelime = self._neden(p, q)
                t.insert("end", f"({ad[p]}, {ad[q]})\n", "cift")
                t.insert("end", f"{neden}\n", "neden")
                t.insert("end", "ayıran en kısa kelime: "
                         + ("ε (boş kelime)" if kelime == EPS else kelime) + "\n", "kelime")
        if not t.get("1.0", "end").strip():
            t.insert("end", "Bu turda gösterilecek işaret yok.", "neden")
        if son:
            denk = [(p, q) for p in range(n) for q in range(p + 1, n) if (p, q) not in isaret]
            if denk:
                t.insert("end", " Denk çiftler: " + ", ".join(f"({ad[p]}, {ad[q]})" for p, q in denk)
                         + "  →  tek durumda birleşir \n", "denk")
            else:
                t.insert("end", " Denk çift yok: DFA zaten minimum. \n", "denk")
        t.configure(state="disabled")
        t.yview_moveto(0)

        if n < 2:
            c.create_text(20, 20, anchor="nw", text="Tek durum var, tablo gerekmiyor.",
                          font=(YAZI, 12))
            return
        W, H = c.winfo_width(), c.winfo_height()
        hucre = max(18, min(90 * self.dpi, (W - 90 * self.dpi) / (n - 1), (H - 90 * self.dpi) / (n - 1)))
        x0, y0 = 70 * self.dpi, 20 * self.dpi
        f = (YAZI, -max(9, int(hucre * 0.28)), "bold")
        for q in range(1, n):
            y = y0 + (q - 1) * hucre
            c.create_text(x0 - 10, y + hucre / 2, text=ad[q], anchor="e", font=f)
            for p in range(q):
                x = x0 + p * hucre
                r = isaret.get((p, q))
                if r is not None and r <= tur:
                    dolgu, metin, renk = (ACIK_MAVI, "X₀", MAVI) if r == 0 else \
                        (ACIK_KIRMIZI, f"X{str(r).translate(str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉'))}", KIRMIZI)
                elif r is None and son:
                    dolgu, metin, renk = DENK, "≡", MUREKKEP
                else:
                    dolgu, metin, renk = ZEMIN, "", MUREKKEP
                etk = f"h{p}_{q}"
                c.create_rectangle(x, y, x + hucre, y + hucre, fill=dolgu, outline="#c9ced6",
                                   tags=etk)
                c.create_text(x + hucre / 2, y + hucre / 2, text=metin, fill=renk, font=f, tags=etk)
                if r is not None:
                    neden, kelime = self._neden(p, q)
                    bilgi = (f"({ad[p]}, {ad[q]}) tur {r}: {neden}   "
                             f"· ayıran en kısa kelime: {kelime}")
                else:
                    bilgi = f"({ad[p]}, {ad[q]}) hiç işaretlenmedi: denk"
                c.tag_bind(etk, "<Enter>", lambda e, b=bilgi: self.ipucu(b))
        for p in range(n - 1):
            c.create_text(x0 + p * hucre + hucre / 2, y0 + (n - 1) * hucre + 14 * self.dpi,
                          text=ad[p], font=f)
        c.create_text(x0, y0 + (n - 1) * hucre + 40 * self.dpi, anchor="nw", font=(YAZI, 10),
                      fill="#5b616b", width=max(150, W - x0 - 10),
                      text="X₀: kabul/kabul değil farkı    Xₖ: k. turda işaretlendi    ≡: denk "
                           "(birleşir)    Hücrenin üstüne gelince nedeni aşağıda yazar.")

    # --- Simülasyon -------------------------------------------------------

    def _ornekleri_kur(self):
        for w in self.ornek_cerceve.winfo_children():
            w.destroy()
        if self.sonuc["regex"].replace(" ", "") == GRUP_REGEX:
            kelimeler = GRUP_KELIMELERI
        else:
            kelimeler = self._otomatik_ornekler()
        for i, k in enumerate(kelimeler):
            kabul = self.sonuc["m"].kabul_eder_mi("" if k == EPS else k)
            b = tk.Button(self.ornek_cerceve, text=k, font=(KOD, 11), relief="flat",
                          bg=ACIK_YESIL if kabul else ACIK_KIRMIZI, fg=YESIL if kabul else KIRMIZI,
                          activebackground="#e6e9ee", padx=8, pady=3, cursor="hand2",
                          bd=0, highlightthickness=0,
                          command=lambda k=k: (self.kelime_var.set(k), self.sim_baslat()))
            b.grid(row=i // 4, column=i % 4, sticky="ew", padx=2, pady=2)
        ttk.Label(self.ornek_cerceve, text="yeşil = kabul edilmesi beklenen, kırmızı = red",
                  style="Kucuk.TLabel").grid(row=99, column=0, columnspan=4, sticky="w")

    def _otomatik_ornekler(self):
        """Minimum DFA'dan en kısa kabul ve red kelimelerini bulur."""
        m = self.sonuc["m"]
        kabul, red = [], []
        kuyruk = deque([""])
        islenen = 0
        # 20 000 kelimeyle sınırlı: az kelimeli dillerde / geniş alfabede arayüz donmasın
        while (kuyruk and (len(kabul) < 5 or len(red) < 3) and len(kuyruk[0]) <= 8
               and islenen < 20000):
            islenen += 1
            k = kuyruk.popleft()
            (kabul if m.kabul_eder_mi(k) else red).append(k or EPS)
            for s in m.alfabe:
                kuyruk.append(k + s)
        return kabul[:5] + red[:3]

    def sim_baslat(self):
        if not self.sonuc:
            return
        self.oynuyor = False
        self.oynat_dugme.configure(text="Oynat")
        k = self.kelime_var.get().strip()
        kelime = "" if k == EPS else k
        nfa, dfa, m = self.sonuc["nfa"], self.sonuc["dfa"], self.sonuc["m"]
        yabanci = [ch for ch in kelime if ch not in dfa.alfabe]
        if yabanci:
            self.sim = None
            self._vurgula()
            self._serit_ciz()
            self.adim_etiket.configure(text=f"'{yabanci[0]}' alfabede yok.")
            self._sonuc_goster("RED")
            self.sonuc_aciklama.configure(text="Alfabe dışındaki bir sembol hiçbir zaman "
                                               "kabul edilemez.")
            return
        kumeler = [eps_kapanis(nfa, [nfa.baslangic])]
        for ch in kelime:
            kumeler.append(eps_kapanis(nfa, hareket(nfa, kumeler[-1], ch)))
        self.sim = dict(kelime=kelime, k=0, nfa=kumeler, dfa=dfa.calistir(kelime),
                        m=m.calistir(kelime))
        self._sim_guncelle()

    def sim_git(self, k):
        if self.sim:
            self.sim["k"] = max(0, min(len(self.sim["kelime"]), k))
            self._sim_guncelle()

    def sim_adim(self, d):
        if self.sim:
            self.sim_git(self.sim["k"] + d)

    def _ok(self, e, d):
        if isinstance(e.widget, (tk.Entry, ttk.Entry, ttk.Combobox, tk.Text)):
            return
        self.sim_adim(d)

    def oynat(self):
        if not self.sim:
            return
        if self.oynuyor:
            self.oynuyor = False
            self.oynat_dugme.configure(text="Oynat")
            return
        if self.sim["k"] >= len(self.sim["kelime"]):
            self.sim["k"] = 0
            self._sim_guncelle()
        self.oynuyor = True
        self.oynat_dugme.configure(text="Durdur")
        self.after(800, self._oynat_adim)

    def _oynat_adim(self):
        if not self.oynuyor or not self.sim:
            return
        if self.sim["k"] >= len(self.sim["kelime"]):
            self.oynuyor = False
            self.oynat_dugme.configure(text="Oynat")
            return
        self.sim_adim(1)
        self.after(800, self._oynat_adim)

    def _aktif_sekme(self):
        return self.nb.index(self.nb.select())

    def _sekme_degisti(self):
        if self._aktif_sekme() == 2 and not getattr(self, "_ic3_ayarli", False):
            self._ic3_ayarli = True   # üçgen tablo ve neden listesi arasındaki bölme
            self.after(60, lambda: self.ic3.winfo_width() > 1 and self.ic3.sashpos(
                0, max(int(self.ic3.winfo_width() * 0.4),
                       self.ic3.winfo_width() - int(470 * self.dpi))))
        for g in (self.nfa_graf, self.dfa_graf, self.min_graf):
            g.ciz()
        self._sim_guncelle()

    def _sigdir(self):
        for g in (self.nfa_graf, self.dfa_graf, self.min_graf):
            g.sigdir()

    def _vurgula(self):
        if not self.sim:
            for g in (self.nfa_graf, self.dfa_graf, self.min_graf):
                g.vurgula(set(), set())
            return
        k, kelime = self.sim["k"], self.sim["kelime"]
        nfa = self.sonuc["nfa"]
        S = self.sim["nfa"]
        nk = set()
        if k > 0:
            ch = kelime[k - 1]
            nk = {(u, h) for u in S[k - 1] for s, h in nfa.gecisler[u] if s == ch}
        self.nfa_graf.vurgula(S[k], nk)
        for g, yol in ((self.dfa_graf, self.sim["dfa"]), (self.min_graf, self.sim["m"])):
            g.vurgula({yol[k]}, {(yol[k - 1], yol[k])} if k > 0 else set())

    def _sim_guncelle(self):
        if not self.sim:
            return
        self._vurgula()
        self._serit_ciz()
        k, kelime = self.sim["k"], self.sim["kelime"]
        sekme = self._aktif_sekme()
        if sekme == 0:
            S = self.sim["nfa"]
            on = f"Okunan: '{kelime[k - 1]}'\n" if k else "Başlangıç (ε-kapanış)\n"
            metin = on + f"Aktif NFA durumları: {kume_yaz(S[k])}"
        else:
            dfa = self.sonuc["dfa"] if sekme == 1 else self.sonuc["m"]
            yol = self.sim["dfa"] if sekme == 1 else self.sim["m"]
            if k == 0:
                metin = f"Başlangıç durumu: {dfa.isimler[yol[0]]}"
            else:
                metin = (f"{k}. harf '{kelime[k - 1]}':   {dfa.isimler[yol[k - 1]]}  ─{kelime[k - 1]}→  "
                         f"{dfa.isimler[yol[k]]}")
            metin += f"\nYol: " + " → ".join(dfa.isimler[d] for d in yol[:k + 1])
        self.adim_etiket.configure(text=f"Adım {k} / {len(kelime)}\n" + metin)

        m = self.sonuc["m"]
        if k < len(kelime):
            self._sonuc_goster("okunuyor…")
            self.sonuc_aciklama.configure(text="")
        else:
            son = self.sim["m"][-1]
            if son in m.kabuller:
                self._sonuc_goster("KABUL")
                self.sonuc_aciklama.configure(
                    text=f"Kelime bitti, {m.isimler[son]} bir kabul durumu.")
            else:
                neden = " (tuzak durum)" if son in tuzak_durumlari(m) else ""
                self._sonuc_goster("RED")
                self.sonuc_aciklama.configure(
                    text=f"Kelime bitti, {m.isimler[son]}{neden} kabul durumu değil.")

    def _sonuc_goster(self, metin):
        """Sonuç rozeti: KABUL yeşil, RED gül, okunuyor soluk."""
        renk = {"KABUL": (YESIL, ACIK_YESIL), "RED": (KIRMIZI, ACIK_KIRMIZI)}.get(
            metin, (SOLUK, ZEMIN))
        boyut = 26 if metin in ("KABUL", "RED") else 16
        self.sonuc_etiket.configure(text=metin, fg=renk[0], bg=renk[1],
                                    font=(YAZI, boyut, "bold"))

    def _serit_ciz(self):
        c = self.serit
        c.delete("all")
        if not self.sim:
            return
        kelime, k = self.sim["kelime"], self.sim["k"]
        W = max(c.winfo_width(), 100)
        d = self.dpi
        hucreler = list(kelime) or [EPS]
        g = min(40 * d, (W - 10) / max(1, len(hucreler)))
        y = 26 * d
        f = (KOD, -max(10, int(g * 0.5)), "bold")
        for i, ch in enumerate(hucreler):
            x = 4 + i * g
            okundu = kelime and i < k
            simdiki = kelime and i == k
            c.create_rectangle(x, y, x + g, y + g, fill="#e8ecf4" if okundu else ZEMIN,
                               outline=AKTIF if simdiki else "#c9d2e0", width=2 if simdiki else 1)
            c.create_text(x + g / 2, y + g / 2, text=ch, font=f,
                          fill=SOLUK if okundu or not kelime else MUREKKEP)
        # okuma kafası
        hx = 4 + min(k, len(hucreler)) * g + (g / 2 if k < len(kelime) else 0)
        c.create_polygon(hx - 7 * d, 4 * d, hx + 7 * d, 4 * d, hx, 18 * d, fill=AKTIF, outline="")


def main(regex=None, alfabe=None, hazir=None):
    """otomat.py bu fonksiyonu ifade ve hesaplanmış sonuçlarla çağırır."""
    try:  # Windows'ta bulanık görünmesin
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    app = Uygulama(regex or GRUP_REGEX, alfabe or "", hazir)
    if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[1] == "--ekran-goruntusu":
        app.attributes("-topmost", True)
        # Geliştirme için: her sekmenin ekran görüntüsünü al ve çık
        app.after(1200, lambda: _goruntu_al(app, sys.argv[2]))
    app.mainloop()


def _goruntu_al(app, onek, sekme=0):
    from PIL import ImageGrab
    app.update()
    x, y = app.winfo_rootx(), app.winfo_rooty()
    ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height())).save(
        f"{onek}_{sekme}.png")
    if sekme < 3:
        app.nb.select(sekme + 1)
        app.sim_git(3)
        app.after(600, lambda: _goruntu_al(app, onek, sekme + 1))
    else:
        app.destroy()


if __name__ == "__main__":
    main()
