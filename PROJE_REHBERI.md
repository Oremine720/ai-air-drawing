<div align="center">

# 🧠 AI Sanal Ressam — Çalışma Mantığı & Proje Rehberi

*Bu projenin perde arkasında neler olduğunu, nasıl çalıştığını ve nasıl inşa edildiğini anlatan kapsamlı rehber.*

</div>

---

## 👋 Geliştirici Hakkında

- **Ad:** Galip Yakışan · GitHub: [@Oremine720](https://github.com/Oremine720)
- **İletişim:** galiporemine@gmail.com
- **Okul:** Burdur Mehmet Akif Ersoy Üniversitesi — Gölhisar Meslek Yüksekokulu
- **Bölüm:** Bilgisayar Programcılığı (2. sınıf öğrencisi)
- **Bu projeyi neden yaptım:** Bilgisayarlı görü (computer vision) ve gerçek zamanlı
  görüntü işleme alanındaki yeteneklerimi somut bir ürünle göstermek; el takibi,
  hareket (gesture) tanıma ve temiz yazılım mimarisi konularında pratik yapmak için
  geliştirdim. Amaç, GitHub portföyümde **etkileyici ve gerçekten çalışan** bir
  proje sergilemek.

> 💡 Bu dosya, projeyi inceleyen birine (işveren, hoca, arkadaş) projenin
> *nasıl düşünüldüğünü* ve *nasıl çalıştığını* anlatmak için yazıldı.

---

## 🎯 Proje Tek Cümlede

> Webcam karşısında **havada el hareketleriyle** çizim yapmanı sağlayan,
> yapay zekâ tabanlı el takibi kullanan, gerçek zamanlı bir masaüstü uygulaması.

Hiçbir fare, kalem veya dokunmatik ekran yok — sadece **kameraya bakan bir el**.

---

## 🔄 Çalışma Mantığı (Adım Adım)

Uygulama, kameradan gelen her bir görüntü karesini (frame) saniyede ~30 kez
aşağıdaki **ardışık hattan (pipeline)** geçirir:

```
┌─────────────┐   ┌──────────────┐   ┌──────────────────┐   ┌─────────────┐   ┌──────────────┐
│  1. KAMERA  │ → │ 2. EL TAKİBİ │ → │ 3. HAREKET       │ → │ 4. TUVAL    │ → │ 5. EKRANA    │
│  (frame al) │   │  (MediaPipe) │   │    ÇÖZÜMLEME     │   │   (çiz/sil) │   │    BAS       │
└─────────────┘   └──────────────┘   └──────────────────┘   └─────────────┘   └──────────────┘
      │                  │                    │                     │                  │
   webcam'den        21 nokta            parmaklara göre        numpy maske       kamera + çizim
   görüntü +         (landmark)          mod belirle:           üzerine çizgi/    + arayüz birleşip
   ayna çevir        tespit et           DRAW/ERASE/SELECT      şekil işle        pencereye gider
```

### 1️⃣ Kameradan Kare Alma
`OpenCV` ile webcam'den görüntü okunur ve **ayna görüntüsü** için yatay çevrilir
(`cv2.flip`). Böylece elini sağa götürdüğünde ekranda da sağa gider — doğal his.

### 2️⃣ El Takibi (Yapay Zekâ)
Kare, **MediaPipe HandLandmarker** modeline verilir. Model, eldeki **21 anahtar
noktayı** (parmak eklemleri, uçlar, bilek) tespit eder ve bunların ekrandaki
piksel koordinatlarını döndürür. Ayrıca elin **sağ mı sol mu** olduğunu söyler.

```
        8   12  16  20      ← parmak uçları (tip)
        │   │   │   │
        7   11  15  19
        │   │   │   │
    4   6   10  14  18      ← orta eklemler (pip)
    │   │   │   │   │
    3   5   9   13  17
     \  │   │  /   /
      \ │   │ /  /
        0  (bilek)
```

> Örneğin **8 numara** işaret parmağının ucudur — çizim hep bu noktayı takip eder.

### 3️⃣ Hareket Çözümleme (Gesture)
Hangi parmakların **açık/kapalı** olduğuna bakılarak elin "ne demek istediği"
yorumlanır. Bir parmağın açık olması, ucunun (tip) alt eklemden (pip) **daha
yukarıda** olmasıyla anlaşılır:

| Görülen El Durumu | Çözümlenen Mod | Ne Olur |
|---|---|---|
| ☝️ Sadece işaret yukarıda | `DRAW` | İşaret ucunu takip ederek çizer |
| ✌️ İşaret + orta yukarıda | `SELECT` | Menü imleci (çizmez, buton seçer) |
| 🤏 Başparmak + işaret bitişik | `ERASE` | Geniş uçla siler |
| ✊ Diğer | `IDLE` | Bekler, hiçbir şey yapmaz |

🤏 **Silgi nasıl algılanır?** Başparmak ucu (4) ile işaret ucu (8) arasındaki
**mesafe** ölçülür; bu mesafe bir eşiğin altına düşerse "çimdik (pinch)" kabul
edilip silgi devreye girer.

### 4️⃣ Tuval İşlemleri
Çizim, kameranın **üstüne ayrı bir katmanda** tutulur. İki yapı vardır:
- **Renk katmanı (canvas):** çizginin rengini taşır
- **Maske (mask):** o pikselde çizim var mı yok mu bilgisini taşır

> 🧽 Bu ikili yapı sayesinde **silmek = maskeyi sıfırlamak** olur; silinen yerden
> kameranın canlı görüntüsü geri görünür. (Beyaza boyamak yerine gerçek saydamlık.)

Aynı katman; **şekil çizimi** (çizgi/dikdörtgen/daire/üçgen), **geri al/yinele**
(her hamlenin anlık görüntüsü saklanır) ve **kaydetme** işlemlerini de yönetir.

### 5️⃣ Ekrana Basma (Render)
Her karede sırasıyla: kamera görüntüsü → çizim katmanı → modern arayüz
(renk paleti, butonlar, FPS paneli, imleç, bildirimler) üst üste bindirilip
pencereye çizilir. Tüm bu döngü **saniyede 30+ kez** tekrarlanır.

---

## 🧩 Yumuşak Çizim Sırrı: Koordinat Filtreleme

Ham parmak koordinatları kameradan **titrek** gelir. Çizgilerin akıcı görünmesi
için **EMA (Üstel Hareketli Ortalama)** filtresi uygulanır:

```
yeni_konum = α × ölçülen + (1 − α) × önceki_konum
```

- Düşük `α` → çok yumuşak ama gecikmeli
- Yüksek `α` → tepkisel ama titrek
- Ayrıca küçük titreşimleri yok eden bir **ölü bölge (deadzone)** vardır.

Bu basit matematik, "el titremesi"ni profesyonel görünen pürüzsüz çizgilere çevirir.

---

## 🏗️ Mimari: Her Dosya Ne Yapar?

Proje **modüler** ve **nesne yönelimli (OOP)** yazıldı — her dosyanın tek bir
sorumluluğu var. Bu, kodu okumayı, test etmeyi ve geliştirmeyi kolaylaştırır.

```
project/
│
├── main.py                # 🎬 Orkestra şefi: ana döngü, her şeyi birleştirir
├── hand_tracker.py        # 🖐️ MediaPipe'ı sarar, eli 21 noktada bulur
├── gesture_controller.py  # 🧭 Parmakları "komuta" çevirir + imleç yumuşatma
├── drawing_canvas.py      # 🎨 Tuval, maske, undo/redo, şekiller, kayıt
├── ui.py                  # 💅 Modern arayüz: paletler, butonlar, panel, tema
├── utils.py               # 🔧 Yardımcılar: FPS, filtre, dosya, sabitler
├── assets/                # 📦 Otomatik inen model dosyası burada
└── drawings/              # 💾 Kaydettiğin çizimler buraya gelir
```

| Modül | Sınıf | Sorumluluk |
|-------|-------|-----------|
| `hand_tracker.py` | `HandTracker`, `Hand` | El algılama, parmak açık/kapalı tespiti |
| `gesture_controller.py` | `GestureController` | Hareket → mod (DRAW/ERASE/SELECT) |
| `drawing_canvas.py` | `DrawingCanvas` | Çizim, silme, şekil, geçmiş, kayıt |
| `ui.py` | `UI`, `Button` | Görsel arayüz ve dokunmasız menü |
| `utils.py` | `FPSCounter`, `PointSmoother` | Tekrar kullanılabilir yardımcılar |
| `main.py` | `AirDrawingApp` | Hepsini bağlayan ana uygulama |

> Bu ayrım sayesinde örneğin "yeni bir şekil eklemek" istesem sadece
> `drawing_canvas.py`'a; "yeni bir hareket" eklemek istesem sadece
> `gesture_controller.py`'a dokunmam yeter.

---

## ⚙️ Kullanılan Teknolojiler ve Neden

| Teknoloji | Neden Kullanıldı |
|-----------|------------------|
| **Python 3.12** | Hızlı geliştirme, zengin CV ekosistemi |
| **OpenCV** | Kamera erişimi, çizim ve arayüz render'ı |
| **MediaPipe (Tasks API)** | Yapay zekâ tabanlı, hızlı ve doğru el takibi |
| **NumPy** | Tuval/maske matris işlemleri (çok hızlı) |
| **Pillow** | Görüntü kayıt desteği |

---

## 🛠️ Bu Projede Çözdüğüm Sorunlar (Öğrendiklerim)

> _Portföy açısından en değerli kısım: sadece "yaptım" değil, "şu sorunla
> karşılaştım, şöyle çözdüm" demek._

1. **MediaPipe API değişimi** 🔧
   MediaPipe'ın yeni sürümünde eski `mp.solutions.hands` API'si kaldırılmıştı ve
   `AttributeError` alıyordum. Çözüm olarak güncel **Tasks API (`HandLandmarker`)**
   üzerine geçtim ve gerekli modeli ilk çalıştırmada **otomatik indiren** bir yapı
   yazdım. *(Öğrendiğim: kütüphaneler değişir; geleceğe dönük API seçmek önemli.)*

2. **Titrek çizgiler** ✏️
   Ham koordinatlar titriyordu; **EMA filtresi + ölü bölge** ekleyerek akıcı
   çizim sağladım.

3. **Gerçek silme** 🧽
   "Beyaza boyamak" yerine **maske tabanlı** bir yapı kurarak silinen yerden
   kameranın geri görünmesini sağladım.

4. **Dokunmasız menü** 👆
   Klavye/fare olmadan buton seçebilmek için **"üzerinde bekleyince seçilen"
   (dwell)** bir etkileşim ve dairesel ilerleme göstergesi tasarladım.

5. **Performans** ⚡
   `model_complexity` ve maske tabanlı birleştirme ile **30+ FPS** hedefini tuttum.

---

## 🎮 Hızlı Kullanım

| Hareket / Tuş | İşlev |
|---------------|-------|
| ☝️ İşaret parmağı | Çiz |
| ✌️ İşaret + orta | Menü seç (butonun üzerinde bekle) |
| 🤏 Başparmak + işaret | Sil |
| `r/b/g/y/p/k` | Renk: Kırmızı/Mavi/Yeşil/Sarı/Mor/Siyah |
| `1/2/3` | İnce / Orta / Kalın |
| `m` | Araç değiştir · `t` Tema · `c` Temizle |
| `z` / `x` | Geri al / Yinele |
| `s` / `j` | PNG / JPG kaydet |
| `h` | Yardım · `q`/`ESC` Çıkış |

---

## 🚀 Çalıştırma

```bash
pip install -r requirements.txt
python main.py
```

İlk çalıştırmada el takip modeli (`hand_landmarker.task`) otomatik iner.

---

<div align="center">

*Bu rehber, projenin teknik derinliğini ve geliştirme sürecini anlatmak için hazırlanmıştır.*

⭐ **Geliştiren:** Galip Yakışan — [@Oremine720](https://github.com/Oremine720)

*Burdur MAKÜ · Gölhisar MYO · Bilgisayar Programcılığı*

</div>
