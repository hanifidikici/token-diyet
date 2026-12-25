"""python -m unittest  (repo kökünden; ek paket gerekmez)"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)
import diyet as d  # noqa: E402


class Log(unittest.TestCase):
    def test_basari_satirlari_gider_hata_kalir(self):
        ham = "\n".join([f"test_a.py::test_{i} PASSED [ {i}%]" for i in range(90)] + ["test_a.py::test_x FAILED [100%]", "E   assert 3 == 4", "1 failed, 90 passed in 2.10s"])
        k = d.log_kisalt(ham)
        self.assertNotIn("PASSED", k)
        for s in ("test_x FAILED", "E   assert 3 == 4", "1 failed, 90 passed", "90 geçen test"):
            self.assertIn(s, k)

    def test_her_hata_turu_korunur(self):
        hatalar = ["npm ERR! code ERESOLVE", "TypeError: x is not a function", "warning: unused variable `y`", "src/a.ts(3,5): error TS2322: bad",
                   "Killed", "fatal: not a git repository", "HATA: dosya bulunamadı", "ModuleNotFoundError: No module named 'x'"]
        araya = [f"Downloading paket-{i}" for i in range(50)]
        k = d.log_kisalt("\n".join(x for h in hatalar for x in (*araya, h)))
        for h in hatalar:
            self.assertIn(h, k)
        self.assertNotIn("Downloading", k)

    def test_sifir_hata_onemli_sayilmaz(self):
        self.assertFalse(d.onemli("found 0 vulnerabilities"))
        self.assertTrue(d.onemli("0 warnings, 2 errors"))

    def test_tekrar_eden_hata_uc_kez(self):
        k = d.log_kisalt("\n".join(f"2026-12-25 10:00:{i:02d} ERROR baglanti koptu id={i}" for i in range(40)))
        self.assertEqual(k.count("baglanti koptu"), 4)  # 3 örnek + özet
        self.assertIn("toplam 40 kez", k)

    def test_ansi_ve_ilerleme(self):
        k = d.log_kisalt("\x1b[32m  10%\r  55%\rtamam: 12 dosya\x1b[0m\n[####################] 100%\nbitti")
        self.assertEqual(k.split("\n")[0], "tamam: 12 dosya")
        self.assertNotIn("\x1b", k)
        self.assertNotIn("####", k)

    def test_kutuphane_cerceveleri(self):
        ham = ('Traceback (most recent call last):\n  File "app.py", line 3, in <module>\n    calis()\n'
               + "".join(f'  File "C:\\py\\site-packages\\lib\\m{i}.py", line {i}, in f\n    return g()\n' for i in range(12)) + "ValueError: olmadı")
        k = d.log_kisalt(ham)
        self.assertIn('File "app.py", line 3', k)
        self.assertIn("24 satır kütüphane çerçevesi", k)
        self.assertIn("ValueError: olmadı", k)

    def test_benzer_satirlar(self):
        k = d.log_kisalt("\n".join(f"kayıt {i} işlendi" for i in range(500)))
        self.assertIn("499 benzer satır", k)


class Json(unittest.TestCase):
    def test_tablo_deger_kaybetmez(self):
        kayit = [{"id": i, "ad": f"Kişi, {i}", "adres": {"il": "Van", "no": i * 2}, "tip": "a", "bos": None} for i in range(30)]
        k = d.json_kisalt(json.dumps({"sayfa": 2, "veri": kayit}))
        self.assertIn('"sayfa":2', k)
        self.assertIn("hepsinde: adres.il=Van, tip=a | hep boş: bos", k)
        satir = list(csv.reader(k.split("kayıt]", 1)[1].split("\n")[1:]))
        self.assertEqual(satir[0], ["id", "ad", "adres.no"])
        self.assertEqual([r[1] for r in satir[1:]], [x["ad"] for x in kayit])
        self.assertEqual([int(r[2]) for r in satir[1:]], [x["adres"]["no"] for x in kayit])

    def test_farkli_alanli_kayitlar(self):
        k = d.json_kisalt('[{"a":1},{"b":false},{"a":0,"b":true}]')
        self.assertIn("a,b\n1,\n,false\n0,true", k)


class Diger(unittest.TestCase):
    def test_html(self):
        k = d.html_kisalt("<html><head><style>x{}</style></head><body><nav>menü</nav><h1>Başlık</h1><p>Bir  iki &amp; üç</p><script>a()</script></body></html>")
        self.assertEqual(k, "# Başlık\nBir iki & üç")

    def test_diff_kilit_dosyasi(self):
        ham = ("diff --git a/app.js b/app.js\nindex 1a2b3c4..5d6e7f8 100644\n--- a/app.js\n+++ b/app.js\n@@ -1 +1 @@\n-eski\n+yeni\n"
               "diff --git a/package-lock.json b/package-lock.json\n--- a/package-lock.json\n+++ b/package-lock.json\n" + "+satir\n" * 900 + "-x\n")
        k = d.diff_kisalt(ham)
        self.assertIn("-eski\n+yeni", k)
        self.assertIn("package-lock.json: üretilmiş dosya, +900 -1", k)
        self.assertNotIn("satir\n", k)

    def test_asla_uzatmaz(self):
        for m in ("kısa", '{"a":1}', "tek satır\niki satır"):
            self.assertLessEqual(len(d.kisalt(m, d.tur_bul(m))), len(m))

    def test_komut_cikis_kodu_ham_dosya_ve_rapor(self):
        with tempfile.TemporaryDirectory() as t:
            ort = {**os.environ, "TOKEN_DIYET_EV": t}
            kod = "print('\\n'.join(f'Downloading {i}' for i in range(200)));print('ERROR kötü');raise SystemExit(3)"
            r = subprocess.run([sys.executable, os.path.join(KOK, "diyet.py"), "--", sys.executable, "-X", "utf8", "-c", kod], capture_output=True, text=True, encoding="utf-8", env=ort)
            self.assertEqual(r.returncode, 3)
            self.assertIn("ERROR kötü", r.stdout)
            self.assertIn("200 indirme", r.stdout)
            yol = r.stdout.rsplit("[ham: ", 1)[1].strip()[:-1]
            with open(yol, encoding="utf-8") as f:
                self.assertIn("Downloading 199", f.read())
            r = subprocess.run([sys.executable, os.path.join(KOK, "diyet.py"), "--rapor"], capture_output=True, text=True, encoding="utf-8", env=ort)
            self.assertIn("toplam", r.stdout)


if __name__ == "__main__":
    unittest.main()
