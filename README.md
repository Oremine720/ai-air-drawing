<div align="center">

# 🎨 AI Sanal Ressam — AI Air Drawing

**El hareketlerinizle havada çizim yapın.** Bilgisayar görüşü ve yapay zekâ tabanlı el takibi ile webcam karşısında, hiçbir donanıma dokunmadan gerçek zamanlı çizim deneyimi.

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.9-5C3EE8?logo=opencv&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-Hands-00897B?logo=google&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

</div>

---

## 📖 Proje Açıklaması

**AI Sanal Ressam**, kullanıcının webcam karşısında el ve parmak hareketleriyle sanal bir tuval üzerine çizim yapmasını sağlayan gerçek zamanlı bir bilgisayarlı görü uygulamasıdır. Uygulama, [MediaPipe Hands](https://developers.google.com/mediapipe) modeliyle eli 21 noktada algılar, işaret parmağının ucunu takip eder ve OpenCV ile çizilen modern, minimalist bir arayüz sunar.

Projenin amacı; **gerçek zamanlı görüntü işleme**, **el/poz takibi**, **hareket (gesture) tanıma** ve **temiz, modüler yazılım mimarisi** alanlarındaki yetkinlikleri tek bir portföy projesinde sergilemektir.

---

## ✨ Özellikler

| Özellik | Açıklama |
|--------|----------|
| 🖐️ **Gerçek Zamanlı El Takibi** | MediaPipe ile tek veya çift el desteği, 30+ FPS |
| ✏️ **Akıcı Çizim** | EMA tabanlı koordinat yumuşatma ile titremesiz, pürüzsüz çizgiler |
| 🎨 **6 Renk Paleti** | Kırmızı, Mavi, Yeşil, Sarı, Mor, Siyah |
| 🧽 **Silgi Modu** | Başparmak + işaret parmağını birleştirince (pinch) aktifleşir, kalemden geniştir |
| 📏 **3 Kalem Kalınlığı** | İnce / Orta / Kalın |
| 🔷 **Şekil Çizme** | Çizgi, Dikdörtgen, Daire, Üçgen |
| ↩️ **Geri Al / Yinele** | Tam geçmiş yönetimi (undo/redo) |
| 🧹 **Tuvali Temizle** | Anlık bildirim ile birlikte |
| 💾 **PNG / JPG Kaydet** | Çizimler otomatik olarak `drawings/` klasörüne |
| 🌗 **Karanlık / Aydınlık Tema** | Tek dokunuşla tema değişimi |
| 📊 **Bilgi Paneli** | Anlık FPS, aktif renk, aktif araç, kalem kalınlığı ve mod göstergesi |
| 👆 **Dokunmasız Menü** | İşaret + orta parmakla imleç, butona bekleterek (dwell) seçim |

---

## 🛠️ Kullanılan Teknolojiler

- **Python 3.12+**
- **OpenCV** — görüntü yakalama, çizim ve arayüz render
- **MediaPipe Hands** — yapay zekâ tabanlı el/parmak algılama
- **NumPy** — tuval ve maske matris işlemleri
- **Pillow** — görüntü kayıt desteği

---

## 🚀 Kurulum

```bash
# 1) Depoyu klonlayın
git clone https://github.com/Oremine720/ai-air-drawing.git
cd ai-air-drawing

# 2) (Önerilir) Sanal ortam oluşturun
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 3) Bağımlılıkları yükleyin
pip install -r requirements.txt

# 4) Uygulamayı çalıştırın
python main.py
```

> ℹ️ **İlk çalıştırma:** Uygulama, MediaPipe el takip modelini
> (`hand_landmarker.task`, ~7 MB) otomatik olarak `assets/` klasörüne indirir.
> İnternet bağlantısı gereklidir; sonraki çalıştırmalar çevrimdışı çalışır.

### Komut Satırı Seçenekleri

```bash
python main.py --camera 0 --width 1280 --height 720 --max-hands 2
```

| Argüman | Varsayılan | Açıklama |
|---------|-----------|----------|
| `--camera` | `0` | Kullanılacak kamera indeksi |
| `--width` | `1280` | Kamera genişliği |
| `--height` | `720` | Kamera yüksekliği |
| `--max-hands` | `2` | Aynı anda takip edilecek el sayısı |

---

## 🎮 Nasıl Kullanılır?

### El Hareketleri

| Hareket | İşlev |
|---------|-------|
| ☝️ Yalnızca **işaret parmağı** yukarıda | **Çizim** yap |
| ✌️ **İşaret + orta parmak** yukarıda | **Menü imleci** (butonları seç, çizmez) |
| 🤏 **Başparmak + işaret** birleşik (pinch) | **Silgi** modu |
| ✊ Yumruk / diğer | Boşta (çizim durur) |

Menü butonlarını seçmek için **işaret + orta parmağı** kaldırıp imleci ilgili butonun üzerinde kısa süre **bekletin** — dairesel ilerleme dolunca seçim onaylanır.

### Klavye Kısayolları

| Tuş | İşlev | Tuş | İşlev |
|-----|-------|-----|-------|
| `q` / `ESC` | Çıkış | `t` | Tema değiştir |
| `c` | Tuvali temizle | `h` | Yardımı göster/gizle |
| `s` | PNG kaydet | `m` | Aracı değiştir |
| `j` | JPG kaydet | `1`/`2`/`3` | İnce/Orta/Kalın |
| `z` | Geri al | `x` | Yinele |
| `r`/`b`/`g`/`y`/`p`/`k` | Renk: Kırmızı/Mavi/Yeşil/Sarı/Mor/Siyah | | |

---

## 🗂️ Proje Yapısı

```
project/
│
├── main.py                # Uygulama giriş noktası ve ana döngü
├── hand_tracker.py        # MediaPipe Hands sarmalayıcı (el algılama)
├── gesture_controller.py  # El hareketi → komut çözümleme
├── drawing_canvas.py      # Tuval, maske, undo/redo, şekiller, kayıt
├── ui.py                  # Modern OpenCV arayüzü (paletler, butonlar, panel)
├── utils.py               # Yardımcılar (FPS, yumuşatma, dosya işlemleri)
├── assets/                # Statik kaynaklar (ikonlar vb.)
├── drawings/              # Kaydedilen çizimler
├── requirements.txt
└── README.md
```

Mimaride her modül tek bir sorumluluğa sahiptir (Separation of Concerns) ve nesne yönelimli (OOP) tasarım izlenir.

---

## 📸 Ekran Görüntüleri

> Buraya uygulamanın ekran görüntülerini ekleyin.

| Çizim Modu | Renk Paleti | Şekil Çizimi |
|:---:|:---:|:---:|
| _`assets/screenshot_draw.png`_ | _`assets/screenshot_colors.png`_ | _`assets/screenshot_shapes.png`_ |

---

## 🎬 Demo (GIF)

> Buraya uygulamanın çalışan bir GIF demosunu ekleyin.

<div align="center">

_`assets/demo.gif`_

</div>

---

## 🔮 Gelecek Geliştirmeler

- [ ] 🤖 **AI destekli çizim tahmini** — çizilen şekli sınıflandırıp düzgün hâline dönüştürme
- [ ] ✍️ Hareketle gerçek **undo/redo** (swipe jest tanıma)
- [ ] 🖼️ Katman (layer) desteği
- [ ] 🎥 Çizim sürecini video olarak kaydetme
- [ ] 🌈 Özelleştirilebilir renk seçici (HSV palet)
- [ ] 🗣️ Sesli komut entegrasyonu
- [ ] 📱 Web (MediaPipe.js) sürümü

---

## 🧱 Mimari & Kod Kalitesi

- **OOP mimarisi** — her bileşen bağımsız, test edilebilir sınıflar hâlinde
- **PEP8** uyumlu, açıklayıcı Türkçe yorumlar ve docstring'ler
- **Hata yönetimi** — kamera, kayıt ve çalışma zamanı hataları zarifçe ele alınır
- **Performans** — `model_complexity=0`, salt-okunur kare işleme ve maske tabanlı kompozisyon ile 30+ FPS hedefi

---

## 📄 Lisans

Bu proje [MIT Lisansı](LICENSE) ile lisanslanmıştır.

---

<div align="center">

**Geliştiren:** Galip Yakışan — [@Oremine720](https://github.com/Oremine720)
<br>*Burdur MAKÜ · Gölhisar MYO · Bilgisayar Programcılığı*

⭐ Beğendiyseniz yıldız vermeyi unutmayın!

</div>
