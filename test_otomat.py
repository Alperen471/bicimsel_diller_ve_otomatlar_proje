"""
Testler:  python test_otomat.py

1. Grubun ifadesi için rehberdeki sayılar, tablolar ve kontrol kelimeleri.
2. Rastgele üretilen yüzlerce ifadede: ε-NFA, DFA ve Minimum DFA'nın
   Python'un kendi 're' motoruyla aynı kelimeleri kabul ettiği.
3. Minimum DFA'nın gerçekten minimum olduğu (her durum çifti ayırt edilebilir).
"""

import itertools
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest

from otomat import (EPS, Ayristirici, alt_kume, ayirt_eden_kelime, eps_kapanis, hareket, hepsini_kur,
                    tablo_doldur, RegexHatasi)


def nfa_kabul(nfa, kelime):
    K = eps_kapanis(nfa, [nfa.baslangic])
    for ch in kelime:
        K = eps_kapanis(nfa, hareket(nfa, K, ch))
    return nfa.kabul in K


def tum_kelimeler(alfabe, en_uzun):
    for n in range(en_uzun + 1):
        for t in itertools.product(alfabe, repeat=n):
            yield "".join(t)


def rastgele_regex(rnd, alfabe, derinlik):
    if derinlik == 0 or rnd.random() < 0.25:
        return rnd.choice(alfabe + [EPS]) if rnd.random() < 0.1 else rnd.choice(alfabe)
    tur = rnd.choice(["cat", "cat", "alt", "star", "plus", "opt"])
    if tur == "cat":
        return rastgele_regex(rnd, alfabe, derinlik - 1) + rastgele_regex(rnd, alfabe, derinlik - 1)
    if tur == "alt":
        return ("(" + rastgele_regex(rnd, alfabe, derinlik - 1) + "|"
                + rastgele_regex(rnd, alfabe, derinlik - 1) + ")")
    op = {"star": "*", "plus": "+", "opt": "?"}[tur]
    return "(" + rastgele_regex(rnd, alfabe, derinlik - 1) + ")" + op


def moore_sayisi(dfa):
    """Tablo doldurmadan bağımsız minimum durum sayısı (Moore bölme yöntemi)."""
    sinif = {i: i in dfa.kabuller for i in range(dfa.durum_sayisi)}
    while True:
        imza = {i: (sinif[i], tuple(sinif[dfa.gecis[i][s]] for s in dfa.alfabe)) for i in sinif}
        numara = {}
        yeni = {i: numara.setdefault(imza[i], len(numara)) for i in sinif}
        if len(numara) == len(set(sinif.values())):
            return len(numara)
        sinif = yeni


def esdeger_mi(a, b):
    """İki DFA'nın çarpımında BFS: kabul farkı yaratan çift var mı?"""
    gorulen = {(a.baslangic, b.baslangic)}
    yigin = list(gorulen)
    while yigin:
        x, y = yigin.pop()
        if (x in a.kabuller) != (y in b.kabuller):
            return False
        for s in a.alfabe:
            cift = (a.gecis[x][s], b.gecis[y][s])
            if cift not in gorulen:
                gorulen.add(cift)
                yigin.append(cift)
    return True


def python_re(regex):
    # ε'u Python'da boş grup ile ifade et
    return re.compile(regex.replace(EPS, "()"))


class GrupIfadesi(unittest.TestCase):
    def setUp(self):
        _, self.nfa, self.dfa, _, self.m = hepsini_kur("b+(b|(ca)*c)?")

    def test_durum_sayilari(self):
        self.assertEqual(self.nfa.durum_sayisi, 18)
        self.assertEqual(self.dfa.durum_sayisi, 6)
        self.assertEqual(self.m.durum_sayisi, 5)

    def test_dfa_tablosu(self):
        beklenen = {
            "D0": ("D1", "D2", "D1", False),
            "D1": ("D1", "D1", "D1", False),
            "D2": ("D1", "D3", "D4", True),
            "D3": ("D1", "D3", "D4", True),
            "D4": ("D5", "D1", "D1", True),
            "D5": ("D1", "D1", "D4", False),
        }
        self._tablo_karsilastir(self.dfa, beklenen)

    def test_min_dfa_tablosu(self):
        beklenen = {
            "q0": ("q1", "q2", "q1", False),
            "q1": ("q1", "q1", "q1", False),
            "q2": ("q1", "q2", "q3", True),
            "q3": ("q4", "q1", "q1", True),
            "q4": ("q1", "q1", "q3", False),
        }
        self._tablo_karsilastir(self.m, beklenen)
        self.assertEqual(self.m.aciklama[2], [2, 3])  # D2 ve D3 birleşti

    def _tablo_karsilastir(self, dfa, beklenen):
        for i, ad in enumerate(dfa.isimler):
            a, b, c, kabul = beklenen[ad]
            g = dfa.gecis[i]
            self.assertEqual((dfa.isimler[g["a"]], dfa.isimler[g["b"]], dfa.isimler[g["c"]]),
                             (a, b, c), ad)
            self.assertEqual(i in dfa.kabuller, kabul, ad)

    def test_kontrol_kelimeleri(self):
        for k, s in [("", False), ("b", True), ("bbb", True), ("bc", True),
                     ("bbcac", True), ("c", False), ("bca", False), ("bcb", False)]:
            self.assertEqual(self.m.kabul_eder_mi(k), s, k or EPS)

    def test_b_secenegi_gereksiz(self):
        # Rehber: b+((ca)*c)? aynı dildir -> minimum DFA'lar aynı boyutta ve aynı kelimeleri kabul eder
        m2 = hepsini_kur("b+((ca)*c)?")[4]
        self.assertEqual(m2.durum_sayisi, self.m.durum_sayisi)
        for k in tum_kelimeler("abc", 7):
            self.assertEqual(m2.kabul_eder_mi(k), self.m.kabul_eder_mi(k), k)


class RastgeleIfadeler(unittest.TestCase):
    def test_python_re_ile_ayni(self):
        rnd = random.Random(305)
        for _ in range(400):
            alfabe = rnd.choice([["a", "b"], ["a", "b", "c"], ["0", "1"]])
            regex = rastgele_regex(rnd, alfabe, rnd.randint(1, 4))
            _, nfa, dfa, isaret, m = hepsini_kur(regex, "".join(alfabe))
            ref = python_re(regex)
            for k in tum_kelimeler(alfabe, 6 if len(alfabe) == 2 else 5):
                beklenen = ref.fullmatch(k) is not None
                with self.subTest(regex=regex, kelime=k or EPS):
                    self.assertEqual(nfa_kabul(nfa, k), beklenen)
                    self.assertEqual(dfa.kabul_eder_mi(k), beklenen)
                    self.assertEqual(m.kabul_eder_mi(k), beklenen)
            # Minimum DFA'da artık denk çift kalmamalı
            self.assertEqual(len(tablo_doldur(m)), m.durum_sayisi * (m.durum_sayisi - 1) // 2,
                             regex)
            self.assertLessEqual(m.durum_sayisi, dfa.durum_sayisi)


class BagimsizDogrulama(unittest.TestCase):
    """Minimizasyon, kendi tablo doldurmasından bağımsız yöntemlerle denetlenir."""

    def test_moore_ve_urun_bfs(self):
        rnd = random.Random(7)
        for _ in range(300):
            alfabe = rnd.choice([["a"], ["a", "b"], ["a", "b", "c"]])
            regex = rastgele_regex(rnd, alfabe, rnd.randint(1, 6))
            _, _, dfa, _, m = hepsini_kur(regex, "".join(alfabe))
            self.assertEqual(m.durum_sayisi, moore_sayisi(dfa), regex)
            self.assertTrue(esdeger_mi(dfa, m), regex)

    def test_grup_ifadesi_moore(self):
        _, _, dfa, _, m = hepsini_kur("b+(b|(ca)*c)?")
        self.assertEqual(moore_sayisi(dfa), 5)
        self.assertTrue(esdeger_mi(dfa, m))


class AyirtEdenKelime(unittest.TestCase):
    def test_grup_ifadesi(self):
        _, _, dfa, isaret, _ = hepsini_kur("b+(b|(ca)*c)?")
        self.assertEqual(ayirt_eden_kelime(dfa, 2, 3), None)     # D2 ≡ D3
        self.assertEqual(ayirt_eden_kelime(dfa, 0, 2), "")       # biri kabul
        self.assertEqual(ayirt_eden_kelime(dfa, 1, 5), "c")      # tuzak / D5

    def test_her_isaretli_cift_gercekten_ayrilir(self):
        rnd = random.Random(11)
        for _ in range(100):
            alfabe = rnd.choice([["a", "b"], ["a", "b", "c"]])
            regex = rastgele_regex(rnd, alfabe, rnd.randint(1, 5))
            _, _, dfa, isaret, _ = hepsini_kur(regex, "".join(alfabe))
            n = dfa.durum_sayisi
            for p in range(n):
                for q in range(p + 1, n):
                    w = ayirt_eden_kelime(dfa, p, q)
                    if (p, q) in isaret:
                        self.assertIsNotNone(w, regex)
                        self.assertNotEqual(self._son(dfa, p, w) in dfa.kabuller,
                                            self._son(dfa, q, w) in dfa.kabuller, regex)
                    else:
                        self.assertIsNone(w, regex)

    @staticmethod
    def _son(dfa, d, kelime):
        for ch in kelime:
            d = dfa.gecis[d][ch]
        return d


class SozdizimKosegeleri(unittest.TestCase):
    def test_gecerli(self):
        # (ifade, kabul edilen, reddedilen)
        durumlar = [
            ("a**", ["", "a", "aaa"], ["b"]),
            ("a+?", ["", "a", "aa"], ["b"]),
            ("a||b", ["", "a", "b"], ["ab"]),
            ("(a|)*", ["", "a", "aaa"], ["b"]),
            ("((a))", ["a"], ["", "aa"]),
            ("a b", ["ab"], ["a", "b"]),          # boşluklar yok sayılır
            ("εa", ["a"], ["", "aa"]),
            ("(a|b)*abb", ["abb", "aabb", "babb"], ["", "ab", "abba"]),
        ]
        for regex, kabul, red in durumlar:
            m = hepsini_kur(regex, "ab")[4]
            for k in kabul:
                self.assertTrue(m.kabul_eder_mi(k), f"{regex} {k!r}")
            for k in red:
                self.assertFalse(m.kabul_eder_mi(k), f"{regex} {k!r}")

    def test_gecersiz(self):
        for r in ["(", ")", "a(", "?a", "+", "a.b", "[ab]", "a{2}", "a\\b", "", "   "]:
            with self.assertRaises(RegexHatasi, msg=repr(r)):
                hepsini_kur(r, "ab")

    def test_sadece_epsilon_alfabe_ister(self):
        with self.assertRaises(RegexHatasi):
            hepsini_kur("ε")
        self.assertTrue(hepsini_kur("ε", "a")[4].kabul_eder_mi(""))

    def test_cok_uzun_ifade_temiz_hata_verir(self):
        for r in ["a" * 20000, "(" * 20000 + "a" + ")" * 20000]:
            try:
                hepsini_kur(r)
            except RegexHatasi:
                pass  # temiz hata kabul; çökmemesi yeter

    def test_orta_uzunlukta_ifade_calisir(self):
        m = hepsini_kur("a" * 500)[4]
        self.assertTrue(m.kabul_eder_mi("a" * 500))
        self.assertFalse(m.kabul_eder_mi("a" * 499))


class Komutsatiri(unittest.TestCase):
    KLASOR = os.path.dirname(os.path.abspath(__file__))

    def calistir(self, *argv):
        return subprocess.run([sys.executable, os.path.join(self.KLASOR, "otomat.py"), *argv],
                              capture_output=True, text=True, encoding="utf-8")

    def test_kelime_simulasyonu(self):
        r = self.calistir("b+(b|(ca)*c)?", "--arayuzsuz", "-q", "-w", "ε", "bbcac", "bca")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ε            RED", r.stdout)
        self.assertIn("bbcac        KABUL", r.stdout)
        self.assertIn("bca          RED", r.stdout)
        self.assertIn("ε-NFA 18 durum, DFA 6 durum, Minimum DFA 5 durum", r.stdout)

    def test_hata_cikis_kodu(self):
        r = self.calistir("(ab", "--arayuzsuz")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Hata", r.stdout)

    def test_alfabe_eksikse_hata(self):
        r = self.calistir("abc", "-A", "ab", "--arayuzsuz", "-q")
        self.assertEqual(r.returncode, 1)

    def test_dot_dosyalari(self):
        with tempfile.TemporaryDirectory() as d:
            onek = os.path.join(d, "o")
            r = self.calistir("a+", "--arayuzsuz", "-q", "--dot", onek, "-w", "a")
            self.assertEqual(r.returncode, 0, r.stderr)
            for ek in ("nfa", "dfa", "min_dfa"):
                with open(f"{onek}_{ek}.dot", encoding="utf-8") as f:
                    self.assertTrue(f.read().startswith("digraph"))


class Arayuz(unittest.TestCase):
    """tkinter yoksa (ör. Homebrew Python) atlanır."""

    @classmethod
    def setUpClass(cls):
        try:
            import tkinter
            import arayuz
        except Exception as e:  # ImportError ya da ekran yok
            raise unittest.SkipTest(f"arayüz denenemiyor: {e}")
        cls.arayuz = arayuz

    def test_otomatik_ornekler_sinirli(self):
        import tkinter
        try:
            app = self.arayuz.Uygulama("abcdefghij", "", None)
        except tkinter.TclError as e:   # ekran yok
            self.skipTest(f"ekran yok: {e}")
        app.withdraw()
        app.olustur()   # after(50) ile gelecek olanı beklemeden
        import time
        t = time.time()
        app._otomatik_ornekler()
        self.assertLess(time.time() - t, 2.0)
        app.destroy()

    def test_cizimde_cakisma_yok(self):
        """Ok etiketleri düğümlere / birbirine çarpmaz, oklar başka düğümden geçmez."""
        import math
        import tkinter
        import time
        try:
            app = self.arayuz.Uygulama("b+(b|(ca)*c)?", "", None)
        except tkinter.TclError as e:
            self.skipTest(f"ekran yok: {e}")
        app.attributes("-alpha", 0)
        bitis = time.time() + 0.6
        while time.time() < bitis:
            app.update()
        for regex in ["b+(b|(ca)*c)?", "(a|b)*abb", "a*b*c*", "(ab|ba)+", "a(b|c)*a"]:
            app.regex_var.set(regex)
            app.olustur()
            for sekme, graf in ((0, app.nfa_graf), (1, app.dfa_graf), (3, app.min_graf)):
                app.nb.select(sekme)
                app.update()
                son = graf.son
                self.assertIsNotNone(son, regex)
                R = son["R"]
                for kenar, k in son["etiketler"]:
                    for u, (x, y) in son["dugumler"].items():
                        en_x, en_y = min(max(x, k[0]), k[2]), min(max(y, k[1]), k[3])
                        self.assertGreaterEqual(math.hypot(x - en_x, y - en_y), R,
                                                f"{regex} etiket {kenar} düğüm {u}")
                for (u, v), noktalar in son["egriler"].items():
                    for w, (x, y) in son["dugumler"].items():
                        if w in (u, v):
                            continue
                        for px, py in noktalar[2:-2]:
                            self.assertGreaterEqual(math.hypot(px - x, py - y), R,
                                                    f"{regex} ok {(u, v)} düğüm {w}")
        app.destroy()

    def test_nedenler_listesi_kelime_gosterir(self):
        import tkinter
        try:
            app = self.arayuz.Uygulama("b+(b|(ca)*c)?", "", None)
        except tkinter.TclError as e:
            self.skipTest(f"ekran yok: {e}")
        app.withdraw()
        app.olustur()
        metin = app.nedenler.get("1.0", "end")
        self.assertIn("ayıran en kısa kelime", metin)
        self.assertIn("Denk çiftler: (D2, D3)", metin)
        app.destroy()

    def test_ifade_degisince_eski_simulasyon_sizmaz(self):
        import tkinter
        try:
            app = self.arayuz.Uygulama("b+(b|(ca)*c)?", "", None)
        except tkinter.TclError as e:
            self.skipTest(f"ekran yok: {e}")
        app.withdraw()
        app.olustur()
        app.kelime_var.set("bbcac")
        app.sim_baslat()
        app.sim_git(5)                       # simülasyonda ilerle
        app.regex_var.set("a")               # sonra ifadeyi değiştir (eskiden IndexError)
        app.olustur()
        self.assertEqual(app.sonuc["dfa"].alfabe, ["a"])
        app.destroy()


class Hatalar(unittest.TestCase):
    def test_gecersiz_ifadeler(self):
        for r in ["(ab", "a)", "*a", "a|*", "a#b"]:
            with self.assertRaises(RegexHatasi, msg=r):
                hepsini_kur(r)

    def test_alfabede_olmayan_sembol(self):
        m = hepsini_kur("ab*")[4]
        self.assertFalse(m.kabul_eder_mi("ac"))

    def test_bos_secenek(self):
        m = hepsini_kur("a(b|)")[4]
        self.assertTrue(m.kabul_eder_mi("a"))
        self.assertTrue(m.kabul_eder_mi("ab"))
        self.assertFalse(m.kabul_eder_mi("abb"))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    unittest.main(verbosity=2)
