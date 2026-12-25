import pytest
from magaza import fatura, indirim, kargo, sepet_toplami

SEHIRLER = ["İstanbul", "Ankara", "İzmir", "Bursa", "Adana", "Konya", "Trabzon", "Van", "Edirne", "Mersin"]


@pytest.mark.parametrize("adet", range(1, 13))
@pytest.mark.parametrize("fiyat", [9.9, 24.5, 100, 349.9, 1250, 19.99])
def test_sepet_toplami(adet, fiyat):
    assert sepet_toplami([(adet, fiyat)]) == round(adet * fiyat, 2)


@pytest.mark.parametrize("sehir", SEHIRLER)
@pytest.mark.parametrize("toplam", [50, 200, 400, 600, 749.99, 750, 751, 900, 1500, 4000])
def test_kargo(toplam, sehir):
    beklenen = 0 if toplam >= 750 else 49.9 if sehir in SEHIRLER[:3] else 69.9
    assert kargo(toplam, sehir) == beklenen


@pytest.mark.parametrize("kod,oran", [("YENI10", 0.9), ("BAHAR20", 0.8), ("YOK", 1)])
@pytest.mark.parametrize("toplam", range(100, 2100, 100))
def test_indirim(toplam, kod, oran):
    assert indirim(toplam, kod) == round(toplam * oran, 2)


@pytest.mark.parametrize("toplam", list(range(100, 5000, 82)) + [4999, 5000, 5200])
def test_fatura(toplam):
    assert fatura(toplam) == round(toplam * 1.2, 2)
