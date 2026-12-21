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
from collections import deque
from tkinter import ttk

from otomat import EPS, RegexHatasi, eps_kapanis, hareket, hepsini_kur, kume_yaz, tuzak_durumlari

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

ZEMIN = "#ffffff"
MUREKKEP = "#10131a"
SOLUK = "#9aa0aa"
KIRMIZI = "#c1121f"
MAVI = "#0b4f8a"
ACIK_MAVI = "#dbe8f5"
ACIK_KIRMIZI = "#f8dadc"
DENK = "#fff0b3"
TUZAK_ZEMIN = "#f3f4f6"
YAZI = "Segoe UI"
KOD = "Consolas"


# ---------------------------------------------------------------------------
# Graf yerleşimi: soldan sağa katmanlar
#   1. DFS ile geri dönen kenarları bul (döngüleri kır)
#   2. Kalan kenarlarda en uzun yola göre katman (sütun) ata
#   3. Her sütunda düğümleri, öncüllerinin ortalama yüksekliğine göre sırala
# ---------------------------------------------------------------------------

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

    sys.setrecursionlimit(max(1000, 4 * len(dugumler) + 100))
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
        self.c = tk.Canvas(self, bg=ZEMIN, highlightthickness=0)
        ys = ttk.Scrollbar(self, orient="vertical", command=self.c.yview)
        xs = ttk.Scrollbar(self, orient="horizontal", command=self.c.xview)
        self.c.configure(xscrollcommand=xs.set, yscrollcommand=ys.set)
        self.c.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.model = None
        self.vurgu_d, self.vurgu_k = set(), set()
        self.zoom = 1.0
        self.c.bind("<Configure>", lambda e: self.ciz())
        self.c.bind("<MouseWheel>", self.tekerlek)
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

    def tekerlek(self, e):
        self.zoom = max(0.3, min(4.0, self.zoom * (1.12 if e.delta > 0 else 1 / 1.12)))
        self.ciz()

    def sigdir(self):
        self.zoom = 1.0
        self.c.xview_moveto(0)
        self.c.yview_moveto(0)
        self.ciz()

    def ciz(self):
        c = self.c
        c.delete("all")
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

        def etiket(x, y, metin, renk):
            t = c.create_text(x, y, text=metin, fill=renk, font=efont)
            x1, y1, x2, y2 = c.bbox(t)
            r = c.create_rectangle(x1 - 2, y1, x2 + 2, y2, fill=ZEMIN, outline="")
            c.tag_lower(r, t)

        # Kenarlar
        for (u, v), etiketler in kenarlar.items():
            on = (u, v) in self.vurgu_k
            soluk = v in tuzaklar and not on
            renk = KIRMIZI if on else (SOLUK if soluk else MUREKKEP)
            kal = max(1, (3.2 if on else 1.5) * s)
            metin = ",".join(etiketler)
            x, y = P(u)
            if u == v:
                c.create_line(x - 0.55 * R, y - 0.85 * R, x - 1.2 * R, y - 2.8 * R,
                              x + 1.2 * R, y - 2.8 * R, x + 0.55 * R, y - 0.85 * R,
                              smooth=True, arrow="last", arrowshape=ok, width=kal, fill=renk)
                etiket(x, y - 2.45 * R, metin, renk)
                continue
            qx, qy = P(v)
            ddx, ddy = qx - x, qy - y
            L = math.hypot(ddx, ddy) or 1
            Lu = L / s
            ku, kv = katman[u], katman[v]
            aralik = abs(kv - ku)
            # Aradaki sütunlardaki düğümler (yay bunların üstünden/altından geçmeli)
            arada = [P(w)[1] for w in konum
                     if min(ku, kv) <= katman[w] <= max(ku, kv)]
            mx, my = (x + qx) / 2, (y + qy) / 2
            if (u, v) in geri and aralik > 0:
                # geri dönüş oku: aradaki tüm düğümlerin üstünden
                tepe = min(arada) - (42 + 10 * aralik) * s
                cx, cy = mx, 2 * tepe - my
            elif ku < kv and aralik > 1 and (v, u) not in kenarlar:
                # birden çok sütun atlayan ileri ok: aradaki düğümlerin altından
                dip = max(arada) + (42 + 10 * aralik) * s
                cx, cy = mx, 2 * dip - my
            else:
                if (u, v) in geri or (v, u) in kenarlar:
                    bukum = 26
                elif aralik != 1:
                    bukum = 24 + 0.12 * Lu
                else:
                    bukum = 0
                bukum *= s
                nx, ny = -ddy / L, ddx / L
                cx, cy = mx + nx * bukum, my + ny * bukum

            def kirp(px, py):
                ux, uy = cx - px, cy - py
                d = math.hypot(ux, uy) or 1
                return px + ux / d * R, py + uy / d * R

            sx, sy = kirp(x, y)
            ex, ey = kirp(qx, qy)
            c.create_line(sx, sy, cx, cy, ex, ey, smooth=True, arrow="last",
                          arrowshape=ok, width=kal, fill=renk)
            etiket(0.25 * x + 0.5 * cx + 0.25 * qx, 0.25 * y + 0.5 * cy + 0.25 * qy, metin, renk)

        # Düğümler
        for d in dugumler:
            u = d["id"]
            x, y = P(u)
            on = u in self.vurgu_d
            if u == bas:
                c.create_line(x - R - 40 * s, y, x - R, y, arrow="last", arrowshape=ok,
                              width=max(1, 2 * s), fill=MUREKKEP)
            if on:
                dolgu, cizgi, yazi = KIRMIZI, KIRMIZI, ZEMIN
            elif d["tuzak"]:
                dolgu, cizgi, yazi = TUZAK_ZEMIN, SOLUK, SOLUK
            else:
                dolgu, cizgi, yazi = ZEMIN, MAVI if d["kabul"] else MUREKKEP, MUREKKEP
            etiket_adi = f"n{u}"
            ek = {"dash": (4, 3)} if d["tuzak"] and not on else {}
            c.create_oval(x - R, y - R, x + R, y + R, fill=dolgu, outline=cizgi,
                          width=max(1, 2 * s), tags=etiket_adi, **ek)
            if d["kabul"]:
                r2 = R - 5 * s
                c.create_oval(x - r2, y - r2, x + r2, y + r2, outline=ZEMIN if on else MAVI,
                              width=max(1, 1.6 * s), tags=etiket_adi)
            c.create_text(x, y, text=d["ad"], fill=yazi, font=font, tags=etiket_adi)
            c.tag_bind(etiket_adi, "<Enter>", lambda e, t=d["ipucu"]: self.app.ipucu(t))
            c.tag_bind(etiket_adi, "<Leave>", lambda e: self.app.ipucu(""))


# ---------------------------------------------------------------------------
# Ana pencere
# ---------------------------------------------------------------------------

def tablo_kur(agac, sutunlar, satirlar, genislikler=None):
    agac.delete(*agac.get_children())
    agac["columns"] = sutunlar
    agac["show"] = "headings"
    for i, s in enumerate(sutunlar):
        agac.heading(s, text=s)
        g = genislikler[i] if genislikler else 90
        agac.column(s, width=g, minwidth=40, anchor="w" if g > 120 else "center",
                    stretch=g > 120)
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
    agac.tag_configure("kabul", foreground=MAVI, font=(YAZI, 10, "bold"))
    agac.tag_configure("tuzak", foreground=SOLUK)
    agac.tag_configure("yeni", background="#eef4fb")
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
        self.configure(bg=ZEMIN)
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
        if "vista" in st.theme_names():
            st.theme_use("vista")
        st.configure(".", font=(YAZI, 10), background=ZEMIN)
        st.configure("TFrame", background=ZEMIN)
        st.configure("TLabel", background=ZEMIN, foreground=MUREKKEP)
        st.configure("TCheckbutton", background=ZEMIN)
        st.configure("Baslik.TLabel", font=(YAZI, 17, "bold"))
        st.configure("Ozet.TLabel", font=(YAZI, 12), foreground=MAVI)
        st.configure("Hata.TLabel", font=(YAZI, 11), foreground=KIRMIZI)
        st.configure("Ara.TLabel", font=(YAZI, 11, "bold"))
        st.configure("Kucuk.TLabel", font=(YAZI, 9), foreground="#5b616b")
        st.configure("Treeview", font=(KOD, 10), rowheight=int(24 * self.dpi))
        st.configure("Treeview.Heading", font=(YAZI, 10, "bold"))
        st.configure("TNotebook.Tab", font=(YAZI, 11), padding=(14, 6))

    def _ust_cubuk(self):
        ust = ttk.Frame(self, padding=(16, 12, 16, 6))
        ust.pack(fill="x")
        ttk.Label(ust, text="Regex'ten minimum DFA'ya", style="Baslik.TLabel").grid(
            row=0, column=0, columnspan=8, sticky="w")

        ttk.Label(ust, text="Düzenli ifade").grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.regex_var = tk.StringVar(value=self._ilk[0])
        self.regex_kutu = ttk.Combobox(ust, textvariable=self.regex_var, values=HAZIR_IFADELER,
                                       font=(KOD, 14), width=28)
        self.regex_kutu.grid(row=1, column=1, padx=(8, 16), pady=(8, 0))
        self.regex_kutu.bind("<Return>", lambda e: self.olustur())
        self.regex_kutu.bind("<<ComboboxSelected>>", lambda e: self.olustur())

        ttk.Label(ust, text="Alfabe").grid(row=1, column=2, sticky="w", pady=(8, 0))
        self.alfabe_var = tk.StringVar(value=self._ilk[1])
        a = ttk.Entry(ust, textvariable=self.alfabe_var, font=(KOD, 14), width=8)
        a.grid(row=1, column=3, padx=(8, 4), pady=(8, 0))
        a.bind("<Return>", lambda e: self.olustur())
        ttk.Label(ust, text="boş = ifadedeki harfler", style="Kucuk.TLabel").grid(
            row=1, column=4, sticky="w", padx=(0, 16), pady=(8, 0))

        ttk.Button(ust, text="Oluştur", command=self.olustur).grid(row=1, column=5, pady=(8, 0))
        ttk.Button(ust, text="ε ekle", width=6,
                   command=lambda: self.regex_kutu.insert("insert", EPS)).grid(
            row=1, column=6, padx=(6, 0), pady=(8, 0))
        self.tuzak_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(ust, text="Tuzak durumunu göster", variable=self.tuzak_var,
                        command=self._dfa_ciz).grid(row=1, column=7, padx=(16, 0), pady=(8, 0))

        self.ozet = ttk.Label(ust, text="", style="Ozet.TLabel")
        self.ozet.grid(row=2, column=0, columnspan=8, sticky="w", pady=(8, 0))

    def _govde(self):
        govde = ttk.PanedWindow(self, orient="horizontal")
        govde.pack(fill="both", expand=True, padx=12, pady=(0, 4))
        self.nb = ttk.Notebook(govde)
        sag = ttk.Frame(govde, padding=(12, 4, 4, 4))
        govde.add(self.nb, weight=5)
        govde.add(sag, weight=1)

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
        sag3 = ttk.Frame(ic3, width=int(380 * self.dpi))
        ttk.Label(sag3, text="İşaretlenme nedenleri", style="Ara.TLabel").pack(anchor="w")
        self.nedenler = tk.Text(sag3, wrap="word", font=(YAZI, 10), relief="flat",
                                bg="#f7f8fa", padx=10, pady=8, height=10)
        self.nedenler.pack(fill="both", expand=True)
        self.nedenler.tag_configure("baslik", font=(YAZI, 10, "bold"), spacing1=6)
        self.nedenler.tag_configure("denk", font=(YAZI, 10, "bold"), foreground=MAVI, spacing1=8)
        ic3.add(self.ucgen, weight=3)
        ic3.add(sag3, weight=2)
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
        ttk.Button(satir, text="Dene", command=self.sim_baslat).pack(side="left", padx=(6, 0))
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

        self.adim_etiket = tk.Label(sag, text="", font=(YAZI, 11), bg=ZEMIN, fg=MUREKKEP,
                                    justify="left", anchor="w", wraplength=int(300 * self.dpi))
        self.adim_etiket.pack(fill="x", pady=(14, 4))
        self.sonuc_etiket = tk.Label(sag, text="", font=(YAZI, 30, "bold"), bg=ZEMIN)
        self.sonuc_etiket.pack(anchor="w", pady=(4, 0))
        self.sonuc_aciklama = tk.Label(sag, text="", font=(YAZI, 10), bg=ZEMIN, fg="#5b616b",
                                       justify="left", anchor="w", wraplength=int(300 * self.dpi))
        self.sonuc_aciklama.pack(fill="x")

        ttk.Separator(sag).pack(fill="x", pady=14)
        ttk.Label(sag, text="Gösterim", style="Ara.TLabel").pack(anchor="w")
        for metin in ("→  başlangıç durumu",
                      "◎  kabul durumu (çift halka, mavi)",
                      "◌  tuzak durumu (kesikli, gri)",
                      "●  simülasyonda aktif durum (kırmızı)",
                      "Fare tekerleği: yakınlaştır, sürükle: kaydır"):
            ttk.Label(sag, text=metin, style="Kucuk.TLabel").pack(anchor="w")
        ttk.Button(sag, text="Çizimi sığdır", command=self._sigdir).pack(anchor="w", pady=(8, 0))

    def _alt_cubuk(self):
        self.durum = ttk.Label(self, text="", style="Kucuk.TLabel", padding=(16, 2, 16, 6))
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
        dugumler = [dict(id=i, ad=f"q{i}", kabul=i == nfa.kabul, tuzak=False,
                         ipucu=f"NFA durumu q{i}   ε-kapanışı: {kume_yaz(eps_kapanis(nfa, [i]))}")
                    for i in range(nfa.durum_sayisi)]
        kenarlar = {}
        for d in range(nfa.durum_sayisi):
            for s, h in nfa.gecisler[d]:
                kenarlar.setdefault((d, h), []).append(s if s else EPS)
        self.nfa_graf.ayarla(dugumler, kenarlar, nfa.baslangic)

        self.nfa_bilgi.configure(
            text=f"Başlangıç: q{nfa.baslangic}    Kabul: q{nfa.kabul}    "
                 f"ε-kapanış(q{nfa.baslangic}) = {kume_yaz(eps_kapanis(nfa, [nfa.baslangic]))}")
        semboller = list(self.sonuc["dfa"].alfabe) + [EPS]
        satirlar = []
        for d in range(nfa.durum_sayisi):
            hucre = []
            for s in semboller:
                hedef = {h for x, h in nfa.gecisler[d] if (x or EPS) == s}
                hucre.append(kume_yaz(hedef) if hedef else "-")
            on = ("→ " if d == nfa.baslangic else "") + ("* " if d == nfa.kabul else "")
            satirlar.append(([on + f"q{d}"] + hucre, "kabul" if d == nfa.kabul else ""))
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
            text=f"Alt küme adımları:  q0 = ε-kapanış({{q{nfa.baslangic}}}) = "
                 f"{kume_yaz(dfa.aciklama[0])}")
        goruldu = {0}
        satirlar = []
        for i in range(dfa.durum_sayisi):
            for s in dfa.alfabe:
                j = dfa.gecis[i][s]
                yeni = j not in goruldu
                goruldu.add(j)
                satirlar.append(([f"q{i}", s, kume_yaz(hareket(nfa, dfa.aciklama[i], s)),
                                  kume_yaz(dfa.aciklama[j]), f"q{j}" + ("  (yeni)" if yeni else "")],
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
        dfa, isaret = self.sonuc["dfa"], self.sonuc["isaret"]
        r = isaret[(p, q)]
        if r == 0:
            return "biri kabul, diğeri değil"
        for s in dfa.alfabe:
            a, b = dfa.gecis[p][s], dfa.gecis[q][s]
            k = (min(a, b), max(a, b))
            if a != b and isaret.get(k, r) < r:
                return (f"'{s}' ile ({dfa.isimler[a]}, {dfa.isimler[b]}) çiftine gidiyorlar, "
                        f"o çift işaretli")
        return ""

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
            t.insert("end", f"Tur {r}\n", "baslik")
            for p, q in ciftler:
                t.insert("end", f"  ({ad[p]}, {ad[q]})  {self._neden(p, q)}\n")
        if son:
            denk = [(p, q) for p in range(n) for q in range(p + 1, n) if (p, q) not in isaret]
            if denk:
                t.insert("end", "Denk çiftler: " + ", ".join(f"({ad[p]}, {ad[q]})" for p, q in denk)
                         + "  →  tek durumda birleşir\n", "denk")
            else:
                t.insert("end", "Denk çift yok: DFA zaten minimum.\n", "denk")
        t.configure(state="disabled")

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
                    bilgi = f"({ad[p]}, {ad[q]}) tur {r}: {self._neden(p, q)}"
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
                          bg=ACIK_MAVI if kabul else ACIK_KIRMIZI, fg=MAVI if kabul else KIRMIZI,
                          activebackground="#e6e9ee", padx=8, pady=2, cursor="hand2",
                          command=lambda k=k: (self.kelime_var.set(k), self.sim_baslat()))
            b.grid(row=i // 4, column=i % 4, sticky="ew", padx=2, pady=2)
        ttk.Label(self.ornek_cerceve, text="mavi = kabul edilmesi beklenen, kırmızı = red",
                  style="Kucuk.TLabel").grid(row=99, column=0, columnspan=4, sticky="w")

    def _otomatik_ornekler(self):
        """Minimum DFA'dan en kısa kabul ve red kelimelerini bulur."""
        m = self.sonuc["m"]
        kabul, red = [], []
        kuyruk = deque([""])
        while kuyruk and (len(kabul) < 5 or len(red) < 3) and len(kuyruk[0]) <= 8:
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
            self.sonuc_etiket.configure(text="RED", fg=KIRMIZI, font=(YAZI, 30, "bold"))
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
            self.sonuc_etiket.configure(text="okunuyor…", fg=SOLUK, font=(YAZI, 16))
            self.sonuc_aciklama.configure(text="")
        else:
            son = self.sim["m"][-1]
            if son in m.kabuller:
                self.sonuc_etiket.configure(text="KABUL", fg=MAVI, font=(YAZI, 30, "bold"))
                self.sonuc_aciklama.configure(
                    text=f"Kelime bitti, {m.isimler[son]} bir kabul durumu.")
            else:
                neden = " (tuzak durum)" if son in tuzak_durumlari(m) else ""
                self.sonuc_etiket.configure(text="RED", fg=KIRMIZI, font=(YAZI, 30, "bold"))
                self.sonuc_aciklama.configure(
                    text=f"Kelime bitti, {m.isimler[son]}{neden} kabul durumu değil.")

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
            c.create_rectangle(x, y, x + g, y + g, fill="#eceef2" if okundu else ZEMIN,
                               outline=KIRMIZI if simdiki else "#c9ced6", width=2 if simdiki else 1)
            c.create_text(x + g / 2, y + g / 2, text=ch, font=f,
                          fill=SOLUK if okundu or not kelime else MUREKKEP)
        # okuma kafası
        hx = 4 + min(k, len(hucreler)) * g + (g / 2 if k < len(kelime) else 0)
        c.create_polygon(hx - 7 * d, 4 * d, hx + 7 * d, 4 * d, hx, 18 * d, fill=KIRMIZI, outline="")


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
