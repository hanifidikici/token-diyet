# token-diyet

Yapay zekâya giden komut çıktısını, logu, JSON'u, HTML'i ve diff'i kısaltan tek dosyalık bir Python aracı. Hata ve uyarı satırlarını atmaz, ham çıktıyı diskte tutar ve yolunu sona yazar.

## Ne kadar kazandırıyor

`tiktoken` (o200k_base) ile sayıldı, girdiler `ornek/` klasöründe:

| Girdi | Ham | Kısa | Fark |
|---|---|---|---|
| `pytest -v`, 295 test, 1 hata | 7.252 token | 384 token | %95 az |
| 100 kayıtlık JSON | 11.341 token | 3.420 token | %70 az |

Kazanç girdiye bağlı. Zaten kısa olan bir çıktıda hiçbir şey değişmez, araç hiçbir zaman daha uzun metin üretmez.

## Kurulum

Python 3.10 ya da üstü yeterli. `tiktoken` isteğe bağlı: kuruluysa token sayısı gerçek, değilse tahmini olur ve `~` ile gösterilir.

```bash
git clone <bu reponun adresi>
cd token-diyet
pip install tiktoken   # isteğe bağlı
```

## Kullanım

Komutun önüne ekle:

```bash
python diyet.py -- npm test
python diyet.py -- pytest -v
```

Çıkış kodu aynen döner. Kazanç satırı stderr'e yazılır, yapay zekâya giden metne karışmaz.

Boru hattı ya da dosya:

```bash
docker logs api 2>&1 | python diyet.py
python diyet.py ornek/siparisler.json
git diff | python diyet.py
```

Toplam kazanç:

```bash
python diyet.py --rapor
```

### Kodlama asistanınız kendisi kullansın

`CLAUDE.md`, `AGENTS.md` ya da kullandığınız aracın talimat dosyasına şunu ekleyin (yolu kendinize göre değiştirin):

```
Test, derleme, paket kurulumu ve log okuma komutlarını şöyle çalıştır:
python /yol/token-diyet/diyet.py -- <komut>
Çıktının sonunda "[ham: ...]" yolu varsa ve ayrıntı gerekiyorsa o dosyada ara, tamamını okuma.
```

## Ne yapıyor

| Tür | İşlem |
|---|---|
| Log ve komut çıktısı | Geçen testleri, indirme satırlarını ve ilerleme çubuklarını sayıya indirir. Aynı kalıptaki satırları birleştirir, kütüphane içi yığın çerçevelerini kısaltır. |
| JSON | Aynı biçimli kayıtları tabloya çevirir, alan adları her kayıtta tekrar etmez. Hep aynı kalan ve hep boş olan alanları başlıkta bir kez yazar. Değer atmaz. |
| HTML | Betik, stil ve menüyü atar, metni ve başlıkları bırakır. |
| diff | `package-lock.json` gibi üretilmiş dosyaları tek satıra indirir. |

Türü kendisi seçer, `--tur log` gibi elle de verilebilir. Aynı hata üçten çok tekrar ederse ilk üçü ve toplam sayısı kalır.

## Sınırlar

- "Önemli satır" bir desen listesiyle seçilir. Alışılmadık biçimde hata yazan bir araçta satır kaçabilir, bu yüzden ham çıktı hep saklanır.
- Son 30 ham çıktı geçici klasördeki `token-diyet` dizininde durur. İçinde gizli bilgi geçen komutlarda bunu hesaba katın.
- Token sayısı OpenAI'ın sayacıyla ölçülür. Başka modellerde sayı farklı çıkar.

## Testler

```bash
python -m unittest
```

`ornek/proje` ölçüm içindir, içindeki tek hata bilerek bırakıldı.

## Lisans

MIT. Ayrıntı için `LICENSE` dosyasına bakın.
