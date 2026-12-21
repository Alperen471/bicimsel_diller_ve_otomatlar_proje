"""
Testler:  python test_otomat.py

1. Grubun ifadesi için rehberdeki sayılar, tablolar ve kontrol kelimeleri.
2. Rastgele üretilen yüzlerce ifadede: ε-NFA, DFA ve Minimum DFA'nın
   Python'un kendi 're' motoruyla aynı kelimeleri kabul ettiği.
3. Minimum DFA'nın gerçekten minimum olduğu (her durum çifti ayırt edilebilir).
"""

import itertools
import random
import re
import sys
import unittest

from otomat import (EPS, Ayristirici, alt_kume, eps_kapanis, hareket, hepsini_kur,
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
            "q0": ("q1", "q2", "q1", False),
            "q1": ("q1", "q1", "q1", False),
            "q2": ("q1", "q3", "q4", True),
            "q3": ("q1", "q3", "q4", True),
            "q4": ("q5", "q1", "q1", True),
            "q5": ("q1", "q1", "q4", False),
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
        self.assertEqual(self.m.aciklama[2], [2, 3])  # DFA q2 ve q3 birleşti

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
