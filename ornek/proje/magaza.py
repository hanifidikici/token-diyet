"""Ölçüm için küçük örnek: sepet, kargo ve fatura hesabı. fatura() içinde bilerek bırakılmış bir hata var."""


def sepet_toplami(kalemler):
    return round(sum(adet * fiyat for adet, fiyat in kalemler), 2)


def kargo(toplam, sehir):
    if toplam >= 750:
        return 0
    return 49.9 if sehir in ("İstanbul", "Ankara", "İzmir") else 69.9


def indirim(toplam, kod):
    return round(toplam * {"YENI10": 0.9, "BAHAR20": 0.8}.get(kod, 1), 2)


def fatura(toplam, kdv=20):
    if toplam > 5000:
        kdv = 10  # hata: yüksek tutarda KDV yanlış
    return round(toplam * (1 + kdv / 100), 2)
