"""Yapay zekâya giden çıktıyı kısaltır: komut çıktısı, log, JSON, HTML, diff.

  python diyet.py -- npm test                komutu çalıştırır, çıktının kısasını basar (çıkış kodu aynen döner)
  komut 2>&1 | python diyet.py               boru hattı
  python diyet.py veri.json                  dosyayı kısaltır (tür: uzantıdan ya da içerikten)
  python diyet.py --rapor                    bugüne kadar ne kadar kazandın

Hata ve uyarı satırları hiç atılmaz. Bir şey kısaltıldıysa ham çıktı diske yazılır ve yolu en sona eklenir.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from html.parser import HTMLParser

EV = os.environ.get("TOKEN_DIYET_EV") or os.path.join(os.path.expanduser("~"), ".token-diyet")
HAM_SAKLA = 30  # son kaç ham çıktı diskte dursun

# ---- token sayımı ----
_kod = None


def token(metin: str) -> int:
    """tiktoken kuruluysa gerçek sayım (o200k_base), değilse kaba tahmin."""
    global _kod
    if _kod is None:
        try:
            import tiktoken
            _kod = tiktoken.get_encoding("o200k_base")
        except Exception:
            _kod = False
    if _kod:
        return len(_kod.encode(metin, disallowed_special=()))
    return round(sum(max(1, len(p) / 4) for p in re.findall(r"\w+|[^\w\s]", metin)))


def sayim_kesin() -> bool:
    token("")
    return bool(_kod)


# ---- log / komut çıktısı ----
ANSI = re.compile(r"\x1b(\[[0-9;?]*[ -/]*[@-~]|\][^\x07\x1b]*(\x07|\x1b\\)|[@-Z\\-_])")
ONEMLI = re.compile(r"\b(errors?|err!|fail(ed|ure|ures|ing)?|exceptions?|traceback|warn(ing|ings)?|fatal|panic|critical|assert\w*|denied|not found|"
                    r"cannot|can't|could ?n[o']t|undefined|unresolved|unhandled|segfault|killed|timed? ?out|deprecated|vulnerabilit\w+|"
                    r"hata\w*|uyarı\w*|başarısız|bulunamadı)\b|^E\s|^\s*>\s|^\s*\^+\s*$|[✗✘×❌]|\w+(Error|Exception)\b", re.I)
OZET = re.compile(r"^\s*=+ .* =+\s*$|\b\d+ (passed|failed|skipped|tests?|suites?|packages?|vulnerabilities|warnings?|errors?)\b|^(tests?|test suites?|snapshots?|time|ran all|"
                  r"successfully|build|finished|total|found|ok|added|removed|changed)\b", re.I)
SIFIR_SORUN = re.compile(r"\b(0|no) (errors?|failures?|failed|warnings?|vulnerabilities|issues?|problems?)\b", re.I)
RUTIN = [  # (ad, desen): tek tek bilgi taşımayan başarı ve ilerleme satırları
    ("geçen test", re.compile(r"(\bPASS(ED)?\b|^\s*(✓|✔|√|ok \d+)|\.\.\. ?ok$)", re.I)),
    ("indirme / önbellek", re.compile(r"^\s*(downloading|downloaded|collecting|fetching|fetched|using cached|requirement already satisfied|obtaining|"
                                      r"preparing metadata|getting requirements|installing build|get:\d+|npm (http|sill|verb|info|timing)|progress:|resolving|pulling|extracting)\b", re.I)),
    ("derleme adımı", re.compile(r"^\s*(compiling|building|bundling|transforming|linking|copying|creating|writing|generating|\[\d+/\d+\])\b", re.I)),
    ("ilerleme çubuğu", re.compile(r"(\d{1,3}%\s*[|\[]|[█▓▒░━╸─]{4,}|[#=]{6,}>?|^\s*\d{1,3}%)")),
]
SABLON = [(re.compile(p, re.I), y) for p, y in [
    (r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d)?([.,]\d+)?(z|[+-]\d\d:?\d\d)?", "<zaman>"), (r"\b\d\d:\d\d:\d\d([.,]\d+)?\b", "<zaman>"),
    (r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", "<uuid>"), (r"\b(0x)?[0-9a-f]{7,64}\b", "<hex>"),
    (r"\d+([.,]\d+)*", "<n>")]]
CERCEVE = re.compile(r'^\s*(File ".*(site-packages|dist-packages|[\\/]lib[\\/]python|importlib|<frozen).*"|at .*(node_modules|node:internal|internal/).*)', re.I)


def sablon(satir: str) -> str:
    for d, y in SABLON:
        satir = d.sub(y, satir)
    return satir.strip()


def onemli(satir: str) -> bool:
    return bool(ONEMLI.search(satir)) and not (SIFIR_SORUN.search(satir) and not re.search(r"\b[1-9]\d* (errors?|fail)", satir, re.I))


def log_kisalt(metin: str) -> str:
    metin = ANSI.sub("", metin).replace("\r\n", "\n")
    satirlar = [s.rsplit("\r", 1)[-1].rstrip() for s in metin.split("\n")]  # \r ile kendini yenileyen satırın son hâli
    out: list[str] = []
    rutin: Counter = Counter()
    hata_sayisi: Counter = Counter()
    i, n = 0, len(satirlar)
    while i < n:
        s = satirlar[i]
        if not s.strip():
            if out and out[-1] != "":
                out.append("")
            i += 1
            continue
        if CERCEVE.match(s):  # kütüphane içi yığın çerçeveleri (Python'da altındaki kod satırıyla)
            k = 0
            while i < n and (CERCEVE.match(satirlar[i]) or (k and satirlar[i].startswith("    ") and not satirlar[i].lstrip().startswith(("File ", "at ")))):
                k += 1
                i += 1
            out.append(f"    … {k} satır kütüphane çerçevesi")
            continue
        if onemli(s):
            t = sablon(s)
            hata_sayisi[t] += 1
            if hata_sayisi[t] <= 3:
                out.append(s)
            i += 1
            continue
        if not OZET.search(s):
            ad = next((a for a, d in RUTIN if d.search(s)), None)
            if ad:
                rutin[ad] += 1
                i += 1
                continue
        t, j = sablon(s), i + 1
        while j < n and satirlar[j].strip() and sablon(satirlar[j]) == t and not onemli(satirlar[j]):
            j += 1
        out.append(s)
        if j - i == 2:
            out.append(satirlar[i + 1])
        elif j - i > 2:
            out.append(f"  … {j - i - 1} benzer satır")
        i = j
    ek = [f"{k} {ad}" for ad, k in rutin.most_common()]
    ek += [f"“{t[:70]}” toplam {k} kez" for t, k in hata_sayisi.items() if k > 3]
    govde = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()
    return (govde + ("\n\n[kısaltıldı: " + ", ".join(ek) + "]" if ek else "")).strip()


# ---- JSON ----
def _bos(v) -> bool:
    return v is None or v == "" or v == [] or v == {}


def _duz(o: dict, on: str = "") -> dict:
    d = {}
    for k, v in o.items():
        if isinstance(v, dict) and v:
            d.update(_duz(v, f"{on}{k}."))
        else:
            d[on + str(k)] = v
    return d


def _hucre(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    return "" if v is None else str(v)


def _tablo(ad: str, liste: list[dict]) -> str:
    satir = [_duz(o) for o in liste]
    sutun = list(dict.fromkeys(k for o in satir for k in o))
    dolu = [k for k in sutun if any(not _bos(o.get(k)) for o in satir)]
    sabit = {k: satir[0].get(k) for k in dolu if len(satir) > 1 and all(k in o and o[k] == satir[0].get(k) for o in satir)}
    dolu = [k for k in dolu if k not in sabit]
    b = io.StringIO()
    w = csv.writer(b, lineterminator="\n")
    w.writerow(dolu)
    for o in satir:
        w.writerow([_hucre(o.get(k)) for k in dolu])
    bas = f"{ad} [{len(liste)} kayıt]"
    if sabit:
        bas += " hepsinde: " + ", ".join(f"{k}={_hucre(v)}" for k, v in sabit.items())
    bos = [k for k in sutun if k not in dolu and k not in sabit]
    if bos:
        bas += " | hep boş: " + ", ".join(bos)
    return bas + "\n" + b.getvalue().rstrip("\n")


def json_kisalt(metin: str) -> str:
    """Aynı biçimli kayıt listelerini tabloya çevirir: alan adları her kayıtta tekrar etmez. Değer atmaz."""
    veri = json.loads(metin)
    tablolar: list[str] = []

    def gez(v, yol):
        if isinstance(v, list) and len(v) > 1 and all(isinstance(x, dict) and x for x in v):
            tablolar.append(_tablo(yol or "kök", v))
            return f"<tablo {yol or 'kök'}>"
        if isinstance(v, dict):
            return {k: gez(x, f"{yol}.{k}" if yol else str(k)) for k, x in v.items() if not _bos(x)}
        return v

    govde = gez(veri, "")
    parca = [] if isinstance(govde, str) and tablolar else [json.dumps(govde, ensure_ascii=False, separators=(",", ":"))]
    return "\n\n".join(parca + tablolar)


# ---- HTML ----
class _Metin(HTMLParser):
    ATLA = {"script", "style", "noscript", "svg", "nav", "footer", "header", "aside", "form", "iframe", "template"}
    BLOK = {"p", "div", "li", "tr", "br", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "pre", "blockquote", "table", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.derin = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.ATLA:
            self.derin += 1
        elif not self.derin and tag in self.BLOK:
            self.out.append("\n" + ("#" * int(tag[1]) + " " if re.fullmatch(r"h[1-6]", tag) else "- " if tag == "li" else ""))
        elif not self.derin and tag in ("td", "th"):
            self.out.append(" | ")

    def handle_endtag(self, tag):
        if tag in self.ATLA:
            self.derin = max(0, self.derin - 1)
        elif not self.derin and tag in self.BLOK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.derin:
            self.out.append(re.sub(r"\s+", " ", data))


def html_kisalt(metin: str) -> str:
    p = _Metin()
    p.feed(metin)
    s = re.sub(r"[ \t]*\n[ \t]*", "\n", "".join(p.out))
    return re.sub(r"\n{2,}", "\n", s).strip()


# ---- diff ----
KILIT = re.compile(r"(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|Cargo\.lock|composer\.lock|Gemfile\.lock|go\.sum|\.min\.(js|css)|\.map|\.snap)$")


def diff_kisalt(metin: str) -> str:
    out = []
    for blok in re.split(r"(?m)^(?=diff --git )", metin):
        m = re.match(r"diff --git a/(\S+) b/(\S+)", blok)
        if m and KILIT.search(m[2]):
            art = len(re.findall(r"(?m)^\+(?!\+\+)", blok))
            eks = len(re.findall(r"(?m)^-(?!--)", blok))
            out.append(f"diff {m[2]}: üretilmiş dosya, +{art} -{eks} satır (atlandı)\n")
        else:
            out.append(re.sub(r"(?m)^(index [0-9a-f]+\.\.[0-9a-f]+.*|similarity index .*)\n", "", blok))
    return "".join(out).strip()


# ---- tür seçimi ----
TURLER = {"log": log_kisalt, "json": json_kisalt, "html": html_kisalt, "diff": diff_kisalt}


def tur_bul(metin: str, ad: str = "") -> str:
    uz = os.path.splitext(ad)[1].lower()
    if uz in (".json", ".html", ".htm", ".diff", ".patch"):
        return {".htm": "html", ".patch": "diff"}.get(uz, uz[1:])
    bas = metin.lstrip()[:400]
    if bas[:1] in "[{":
        try:
            json.loads(metin)
            return "json"
        except ValueError:
            pass
    if re.match(r"(<!doctype html|<html)", bas, re.I):
        return "html"
    return "diff" if bas.startswith("diff --git ") else "log"


def kisalt(metin: str, tur: str) -> str:
    """Kısaltma işe yaramadıysa metnin kendisini döndürür: hiçbir zaman daha uzun çıktı vermez."""
    yeni = TURLER[tur](metin)
    return yeni if len(yeni) < len(metin) else metin.strip()


# ---- ham çıktı ve kayıt ----
def ham_yaz(metin: str) -> str:
    d = os.path.join(tempfile.gettempdir(), "token-diyet")
    os.makedirs(d, exist_ok=True)
    yol = os.path.join(d, time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid()}.txt")
    with open(yol, "w", encoding="utf-8") as f:
        f.write(metin)
    eski = sorted(x for x in os.listdir(d) if re.fullmatch(r"\d{8}-\d{6}-\d+\.txt", x))[:-HAM_SAKLA]
    for x in eski:  # yalnız bu aracın adlandırdığı eski dosyalar
        try:
            os.remove(os.path.join(d, x))
        except OSError:
            pass
    return yol


def kaydet(once: int, sonra: int, tur: str) -> None:
    try:
        os.makedirs(EV, exist_ok=True)
        with open(os.path.join(EV, "kayit.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": int(time.time()), "tur": tur, "once": once, "sonra": sonra}) + "\n")
    except OSError:
        pass  # kayıt tutulamazsa iş durmasın


def bin(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def rapor() -> int:
    try:
        with open(os.path.join(EV, "kayit.jsonl"), encoding="utf-8") as f:
            k = [json.loads(s) for s in f if s.strip()]
    except OSError:
        k = []
    if not k:
        print("Henüz kayıt yok.")
        return 0
    for tur in sorted({x["tur"] for x in k}) + [None]:
        s = [x for x in k if tur in (None, x["tur"])]
        o, y = sum(x["once"] for x in s), sum(x["sonra"] for x in s)
        print(f"{tur or 'toplam':<8}{len(s):>5} kez  {bin(o):>12} -> {bin(y):>10} token  %{100 * (o - y) / o if o else 0:.0f} az")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    komut = None
    if "--" in argv:
        i = argv.index("--")
        argv, komut = argv[:i], argv[i + 1:]
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Yapay zekâya giden çıktıyı kısaltır.", usage="diyet.py [seçenekler] [dosya | -- komut ...]")
    ap.add_argument("dosya", nargs="?", help="kısaltılacak dosya (verilmezse standart girdi)")
    ap.add_argument("--tur", choices=sorted(TURLER), help="türü elle seç")
    ap.add_argument("--rapor", action="store_true", help="toplam kazancı göster")
    ap.add_argument("--sessiz", action="store_true", help="kazanç satırını yazma")
    a = ap.parse_args(argv)
    if a.rapor:
        return rapor()

    kod, ad = 0, ""
    if komut:
        # Windows'ta npm, npx gibi .cmd dosyaları kabuk ister
        cagri = subprocess.list2cmdline(komut) if os.name == "nt" else komut
        r = subprocess.run(cagri, shell=os.name == "nt", stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        ham, kod = r.stdout.decode("utf-8", "replace"), r.returncode
    elif a.dosya:
        ad = a.dosya
        with open(a.dosya, encoding="utf-8-sig", errors="replace") as f:
            ham = f.read()
    elif not sys.stdin.isatty():
        ham = sys.stdin.buffer.read().decode("utf-8", "replace")
    else:
        ap.print_help()
        return 2

    tur = a.tur or tur_bul(ham, ad)
    kisa = kisalt(ham, tur)
    if len(kisa) < len(ham.strip()):
        kisa += f"\n[ham: {ad or ham_yaz(ham)}]"
    print(kisa)
    once, sonra = token(ham), token(kisa)
    kaydet(once, sonra, tur)
    if not a.sessiz and once:
        yaklasik = "" if sayim_kesin() else "~"
        print(f"{yaklasik}{bin(once)} -> {yaklasik}{bin(sonra)} token (%{100 * (once - sonra) / once:.0f} az)", file=sys.stderr)
    return kod


if __name__ == "__main__":
    sys.exit(main())
