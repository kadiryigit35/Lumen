<div align="center">

# 🎬 Lumen

**Hafif ve ayarlanabilir medya oynatıcı**

![Platform](https://img.shields.io/badge/platform-Windows%2010%2B%20%7C%20Linux-blue)
![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Qt](https://img.shields.io/badge/UI-PySide6-41CD52?logo=qt&logoColor=white)
![Engine](https://img.shields.io/badge/engine-mpv%20%2F%20FFmpeg-6B2C91)

</div>

Tek motor (mpv/FFmpeg), bilgisayarın gücüne göre ayarlanan **performans profilleri**,
değiştirilebilir renkler ve sade arayüz.

## ✨ Öne çıkanlar

- ⚡ **Performans profilleri:** Hafif, Dengeli, Kaliteli veya Otomatik
- 🎵 **Video, ses ve görsel:** arayüz açılan dosyanın türüne göre değişir
- 🎛️ **Mini oynatıcı** ile müzik kontrollerini veya videoyu küçük bir pencerede tutabilirsin.
- 📝 **Şarkı sözü çıkarma:** yerel dosyalardan Whisper ile SRT (cümle veya 1-3 kelimelik)
- 🌐 **Online video:** YouTube vb. linkler yt-dlp ile uygulama içinde açılır
- 🗣️ **Oto Çeviri:** NLLB-200 ve Whisper ile altyazı veya sesten çeviri
- ✂️ **Klip aracı:** kırpma, hız ve kalite seçimi tek adımda
- 📃 **Oynatma listeleri:** sıra, karıştır, tekrar, kaldığı yerden devam
- 🎨 **Kişiselleştirme:** tema, vurgu rengi ve altyazı görünümü

## ⬇️ İndir (Windows)

**Gereksinim:** Windows 10/11, 64 bit. 32 bit Windows desteklenmez.

**[Lumen-Setup.exe dosyasını son sürümden indir](../../releases/latest)**

Kurulum dosyasıyla Python veya `libmpv-2.dll` kurman gerekmez. Çeviri modelleri uygulama içinden
(**Tercihler → Çeviri**) ayrıca indirilir. YouTube bağlantıları için Deno gerekir: `winget install DenoLand.Deno`

## Kurulum (kaynak koddan)

Windows'ta Python 3.11 (64 bit) ile test edildi. Aşağıdaki komutları yeni bir sanal ortamda çalıştır.
Önce işletim sistemine uygun mpv kitaplığını kur. Klip oluşturma, şarkı sözü çıkarma ve
altyazı işlemleri için FFmpeg ve FFprobe araçlarını PATH'e veya proje kökündeki `tools` klasörüne ekle.

```bash
pip install -r requirements.txt
python main.py                      # boş açılır
python main.py video.mp4            # dosya ile
python main.py "https://youtu.be/…" # link ile
```
- **Windows:** https://github.com/shinchiro/mpv-winbuild-cmake/releases adresinden `mpv-dev-x86_64-…7z`
  dosyasını indir (**v3 olmayan** sürüm: AVX2 gerektirmez, eski işlemcilerde de çalışır), 7-Zip ile aç ve
  içindeki `libmpv-2.dll` dosyasını `main.py` ile aynı klasöre kopyala. Python 64 bit olmalı.
- **Linux:** `sudo apt install libmpv2` (eski sürümlerde `libmpv1`).
- **YouTube vb. linkler için:** `yt-dlp[default]` (requirements içinde) + **Deno** (`winget install DenoLand.Deno`).

## .exe olarak paketleme (Windows)
```bat
build.bat
```
Komut, bağımlılıkları ayrı bir `.venv-build` ortamına kurar ve PyInstaller'ı (`lumen.spec`) çalıştırır. Çıktı `dist\Lumen\Lumen.exe`
(klasörün tamamını zipleyip dağıt). Derlemeden önce `libmpv-2.dll` proje kökünde olmalı.
- **Yollar:** gömülü varlıklar (libmpv-2.dll) `_MEIPASS` (`_internal`) içinden; **model, ayarlar ve kullanıcı verisi exe'nin yanından**
  okunur/yazılır: `models\nllb-200\`, `data\settings.ini`, `data\streams.json` (`app/paths.py`). Exe klasörüne yazılamıyorsa
  (ör. Program Files) `%LOCALAPPDATA%\Lumen` kullanılır. Geliştirmede ayarlar kayıt defterinde, `streams.json` `~/.lumen` altında kalır.
- **DLL araması:** `main.py` sırayla exe klasörünü, gömülü dizini ve `tools\` klasörünü PATH'e ekler; kullanıcı exe'nin yanına kendi
  `libmpv-2.dll` dosyasını koyarak gömülü olanı değiştirebilir.
- **Çeviri araçları:** `build.bat`, FFmpeg ve FFprobe'u proje kökündeki `tools\` klasöründen veya PATH'ten bulup DLL bağımlılıklarıyla birlikte `dist\Lumen\tools` içine alır. İkisini de aynı FFmpeg paketinden kullan.
- **İsteğe bağlı araçlar:** `tools\` klasörüne `yt-dlp.exe` / `deno.exe` (mpv'nin kendi YouTube yolu için) eklenebilir. GPU ile çeviri için `cuda\` klasörüne cuBLAS 12 / cuDNN 9 DLL'leri konabilir
  (yoksa otomatik CPU).
- **NLLB-200 ve Whisper modellerini Tercihler → Çeviri bölümünden ayrı ayrı indirip kaldırabilirsin.**
  Model dosyaları paketten ayrı tutulur. NLLB-200 yaklaşık 650 MB'tır.
  NLLB-200 modelinin lisansı CC-BY-NC-4.0'dır (ticari olmayan kullanım).
- Ağır işler (çeviri, indirme) aynı exe'nin `--subtrans-worker` bayrağlı ikinci bir süreci olarak çalışır; bitince RAM/VRAM tamamen boşalır.

## Windows kurulum sihirbazı

Inno Setup 6 kuruluysa proje kökünde `build-installer.bat` çalıştır. Kurulum dosyası `release\Lumen-Setup.exe` altında oluşur. Derleyici özel bir konumdaysa `ISCC` ortam değişkenine `ISCC.exe` yolunu ver.

Kurulan sürüm modelleri, ayarları ve oynatma listelerini `%LOCALAPPDATA%\Lumen` altında tutar.

Kurulum, desteklenen dosya türleri için Lumen'i Windows'un **Birlikte aç** listesine ekler.
Mevcut varsayılanların korunur. Örneğin MP3 veya JPG dosyalarını çift tıklayarak Lumen'de açmak için
kurulumun son ekranındaki Windows ayarları seçeneğini işaretle veya **Ayarlar → Uygulamalar →
Varsayılan uygulamalar** bölümünde ilgili uzantı için Lumen'i seç. Taşınabilir sürüm bu kaydı yapmaz.

## Linux Mint'te paketleme

`ffmpeg`, `python3-venv`, `libxcb-cursor0` ve Mint sürümünde bulunan `libmpv2` veya `libmpv1` paketini kur.
Linux paketini destekleyeceğin en eski Mint sürümünde üret.

```bash
python3 -m venv .venv-linux
.venv-linux/bin/python -m pip install -r requirements-build.txt
.venv-linux/bin/python -m PyInstaller --noconfirm --clean lumen.spec
./dist/Lumen/Lumen
```

`dist/Lumen` klasörünü bütün olarak dağıt. Hedef makinede mpv kitaplığı, FFmpeg ve X11 ya da XWayland gerekir.

## Desteklenen dosyalar
| Tür | Uzantılar |
|---|---|
| **Video** | mp4, mkv, webm, avi, mov, m4v, ts, flv, wmv, mpg, mpeg, 3gp, ogv |
| **Ses** | mp3, flac, ogg, opus, wav, m4a, aac, wma |
| **Görsel** | jpg, jpeg, png, webp, bmp, gif |

Bir dosya açınca aynı klasördeki aynı türden dosyalar sıraya eklenir (Tercihler'den kapatılabilir).

**Görsellerde:** tekerlekle yakınlaştır, basılı tutup sürükle (sürükleme yalnız Windows'ta), döndür,
sığdır / gerçek boyut. ←/→ önceki ve sonraki görsele geçer.

**Şarkı sözleri** için yerel bir ses veya video açıp **⋯ → Şarkı sözlerini dışa aktar (SRT)** seç.
Lumen seçili ses parçasını kullanır. Kuruluysa Whisper small, aksi halde base çalışır.
İlk taramada en az 10 saniye boş kalan yerler kısa parçalar halinde tekrar işlenir.
Kelime zamanları eksikse metni korumak için ilgili cümle bütün olarak gösterilebilir.
Sonuç bir taslaktır. Özellikle vokalin müziğe karıştığı bölümlerde hatalar, tekrarlar veya boşluklar kalabilir.

## Performans profilleri (Tercihler → Performans)
| Profil | Ne yapar |
|---|---|
| **Hafif** | Hızlı çözümleme, basit ölçekleme, gerekirse kare atlar, küçük önbellek. Online videolar en fazla 480p (H.264 öncelikli) |
| **Dengeli** | Çoğu bilgisayar için. Online videolar en fazla 1080p (H.264 öncelikli) |
| **Kaliteli** | Gelişmiş ölçekleme, ekran yenilemesine eşleme, kare ara değerleme, bantlanma giderme |
| **Otomatik** | İşlemci çekirdeği ve RAM'e bakıp birini seçer (basit bir tahmin; elle değiştirebilirsin) |

Ayrıca "Donanım çözümlemeyi kullan" anahtarı ve online video kalitesi sınırı (360p … En yüksek) var.

## Altyazı
Altyazı düğmesi (CC) menüsünden: aç/kapat, gömülü parça seçme, dosyadan yükleme, gecikme ayarı.
Kısayollar: **V** aç/kapat · **J** sonraki parça · **Z / X** gecikme −/+ 0,1 sn.
Tercihler → Altyazı: boyut, renk, kontur, konum, yazı tipi, kalın, arka plan kutusu, karakter kodlaması
(varsayılan: UTF-8, değilse Türkçe Windows-1254), dil önceliği (Türkçe/İngilizce), aynı adlı dosyayı otomatik yükleme.
Canlı önizleme vardır. Stilli ASS/SSA altyazılarda yazı stili dosyadan gelir.

## Pencere
Sistem çerçevesi yoktur: Lumen kendi başlık çubuğunu çizer (sürükle, çift tıkla büyüt, küçült/büyüt/kapat).
Pencere kenarlarından ve köşelerinden boyutlandırılır. Tercihler ve bağlantı pencereleri de aynı çerçeveyi kullanır
(dosya seçme pencereleri işletim sisteminin kendi penceresidir).

## Tercihler
Temel renkler (Gece, Koyu, Gri, Açık), vurgu rengi (hazır renkler + özel), tam ekranda kontrolleri
gizleme süresi, otomatik sonraki dosya, klasördeki aynı türden dosyaları listeye ekleme.

## Oynatma listesi ve modlar

- **Shift+R** ile karıştırmayı açıp kapatabilirsin. **R** ile tekrar modları arasında geçiş yapabilirsin (kapalı → tüm liste → tek dosya).
- Açık dosya listede kalın ve vurgulu görünür. Dosyaları sürükleyerek sıralayabilir, sağ tıklayarak **Şimdi çal**, **Sıradaki yap** veya **Kaldır** seçeneklerini kullanabilirsin.
- **Kaldığı yerden devam** özelliği videolarda ve en az 10 dakika süren ses dosyalarında çalışır. Daha kısa ses dosyaları baştan çalar. **Son açılanlar** listesine **Aç** menüsünden ulaşabilirsin.

## Oynatma kontrolleri

Video veya ses oynatırken **tek tıkla** oynatabilir ya da duraklatabilir, **çift tıkla** tam ekrana geçebilirsin.
**Fare tekerleği** ses düzeyini %130'a kadar ayarlar. **Orta tık** sesi açıp kapatır. Görsellerde tekerlek yakınlaştırıp uzaklaştırır.
Zaman çubuğunda üzerine gelince süre görünür, sürüklerken görüntü canlı güncellenir; sağdaki süreye tıklayınca kalan süre görünür.

**Daha fazla (⋯) menüsü:** ses parçası, ses gecikmesi, ses dengeleme, en/boy oranı, döndür, ekranı doldur,
parlaklık/kontrast/doygunluk/gama/ton, A-B döngüsü, kare kare ilerleme, bölümler, ekran görüntüsü
(Resimler\Lumen), her zaman üstte, medya bilgisi (codec, donanım çözümleme, atlanan kareler).

## Altyazı düğmesi
Sol tık: altyazıyı aç/kapat. Sağ tık: hızlı ayarlar (parça, gecikme, boyut, renk, konum, arka plan kutusu).

## Playlist ve sıra

**Sıraya ekle** öğeyi manuel sıranın sonuna, **Sıradaki yap** başına koyar. Sırayı sürükleyerek düzenleyebilir
ve Playlistlerim menüsünden kayıtlı bir listenin tamamını ekleyebilirsin. Manuel sıra bitince çalan liste
kaldığı yerden devam eder.

Video veya ses dosyasında ilk 5 saniyeyi geçtiysen **Önceki** düğmesi dosyayı başa sarar.
İlk 5 saniye içinde veya bir görsel açıkken doğrudan önceki dosyaya geçer.

## Oto Çeviri (NLLB-200 ve Whisper)

Çeviriyi başlatmak için altyazı düğmesinin sağ tık menüsünde **Oto Çeviri** altından bir dil seç.
**Tercihler → Çeviri** bölümündeki kaynak seçeneği bu isteği yönlendirir. Sadece ses, sadece altyazı
veya önce altyazı, altyazı yoksa ses seçilebilir.

- Gömülü metin altyazıları FFmpeg ile çıkarılır. Harici SRT, WebVTT, ASS ve SSA dosyaları da kullanılabilir.
- Altyazıdan çeviri için NLLB-200, sesten çeviri için NLLB-200 ve seçili Whisper modeli gerekir. Eksik model varsa Oto Çeviri, Tercihler'den indirmeni ister. İndirme tamamlandıktan sonra çeviriyi menüden başlatabilirsin.
- Birbirine yakın ve yarım kalmış altyazı parçaları, cümle yapısını korumak için aynı çeviri girdisinde birleştirilebilir. Ses ayıklama, zaman çizelgesindeki başlangıç boşluğunu korur.
- Sesten çeviri için **Tüm videoyu çevir** veya **Oynarken canlı çevir** seçeneklerinden birini seçebilirsin. Canlı çeviride Lumen, ilk altyazıların daha hızlı görünmesi için önce 12 saniyelik, ardından 20 saniyelik bir bölümü işler. Sonrasında 30 saniyelik parçalarla devam eder. Hazır altyazıları oynatıcıya ekler ve sıradaki parçaları oynatma konumuna göre önceden hazırlar.
- İlk sesten çeviri isteğinde seçilen mod kaydedilir ve **Tercihler → Çeviri → Ses çevirisi modu** bölümünden değiştirilebilir. Canlı altyazı ilk parça hazır olduğunda görünür. Canlı çeviriyi **Oto Çeviri → Canlı çeviriyi durdur** ile kapatabilirsin.

## Online videoda önbellek ve ileri/geri sarma
- RAM önbelleği (demuxer cache) açıktır: online videolarda en az 512 MiB ileri / 192 MiB geri (profil daha büyükse o), aranabilir önbellek açık.
- Sarma sonrası "görüntü var ses yok" boşluğuna karşı: online videolarda `cache-pause-wait=0.5` ve `audio-buffer=0.5`; ses bekçisi (watchdog) ~2,5 sn içinde sesi yeniden eşitler. Konsolda `WATCHDOG …` satırı basılır.

## Hız / internet videoları
YouTube vb. linkler Lumen içinde (yt-dlp modülüyle) çözülür:
- yt-dlp bir kez yüklenir ve yeniden kullanılır; gereksiz ağ istekleri (HLS/DASH manifestleri, çevrilmiş altyazı) atlanır.
- Çözülen adresler **diske kaydedilir** (`~/.lumen/streams.json`) ve süreleri dolana kadar kullanılır:
  daha önce açtığın bir link yeni oturumda bile anında açılır.
- Bağlantı penceresine link yapıştırınca Enter'a basılmadan çözmeye başlanır; listedeki sıradaki link çalarken önceden çözülür.
- YouTube bir akışı ortada kesebilir (HTTP 403 / erken bitiş). Lumen bunu "video bitti" saymaz:
  adresi yeniden çözer ve kaldığı yerden sürdürür (en çok 2 kez).
- Hepsi başarısız olursa mpv'nin kendi yolu denenir. "Hızlı başlatma" (Tercihler → Performans) ağ videoları için akış analizini kısaltır.

## Kısayollar
Boşluk: oynat/duraklat · ←/→: 5 sn · Shift+←/→: 30 sn · ↑/↓: ses · M: sessiz · F / F11: tam ekran ·
P: liste · PgUp/PgDown (ya da Ctrl+←/→, medya tuşları): önceki/sonraki dosya · Ctrl+O: dosya ·
V/J/Z/X: altyazı · R: tekrar · Shift+R: karıştır · L: A-B döngü · S: ekran görüntüsü · ,/.: kare · [ ]: hız · A: ses parçası · Ctrl+Z/X: ses gecikmesi · T: üstte · I: bilgi · Ctrl+L: bağlantı · Ctrl+V: panodakini aç · Ctrl+,: tercihler

## Tam ekran
Sadece görüntü görünür. Fareyi oynatınca kontroller belirir, ayarlanan süre hareketsiz kalınca kaybolur.
Ses/ilerleme/hız değişimleri video üzerinde kısa bir yazıyla (OSD) gösterilir.

## Yapı
```
main.py                   giriş noktası
app/window.py             ana pencere
app/media.py, modes.py    dosya türleri ve türe göre görünüm
app/mini.py               mini oynatıcı
app/lyrics.py             şarkı sözü önizleme ve SRT dışa aktarma
app/settings_dialog.py    tercihler
app/profiles.py           performans profilleri
app/streams.py            link çözme havuzu (önbellek + önceden çözme)
app/playback.py           karıştır / tekrar mantığı
app/store.py              kaldığı yerden devam, son açılanlar
app/menus.py, dialogs.py  menüler, görüntü ayarı ve bilgi pencereleri
app/ui_chrome.py          özel pencere çerçevesi, başlık çubuğu, çerçevesiz diyalog
app/subtitles.py          altyazı ve mpv stil seçenekleri
app/subtrans/             Altyazı çıkarma, Whisper ile ses tanıma, NLLB çevirisi ve ayrı işçi süreçleri
app/theme.py, config.py   tema ve kayıtlı ayarlar
app/backends/             mpv motoru (ortak arayüz base.py'de)
app/resolver.py           link yardımcıları + yt-dlp tanılaması
```

## Testler

Bağımlılıkları kurduktan sonra proje kökünde `python -m unittest discover -s tests -v` çalıştır.
Bu testler model veya örnek medya indirmeden SRT zamanlamasını, boşlukların yeniden işlenmesini,
dosya listesini ve Windows kurulumundaki uzantıları denetler.

## Bildirimler
Uygulama mesajları ("Bağlantı çözülüyor…", hatalar, tekrar/karıştır değişimi vb.) pencerenin üstünde ortada
geçici bir bildirim olarak görünür. Bildirimi × düğmesiyle kapatabilir veya **Tercihler → Davranış** bölümünden üst bildirimleri devre dışı bırakabilirsin.
Çeviri ilerlemesi altyazı düğmesinin araç ipucunda, model indirme ilerlemesi Çeviri ayarlarında görünür.
Ses/ilerleme/hız gibi oynatma ayarları video üzerinde yazıyla gösterilir.

## Sınırlar
- Python 3 + Qt 6 gerektirdiği için Windows 10 öncesi (7/XP) sistemlerde çalışmaz.
- Linux'ta gömme için X11 gerekir (Wayland'de XWayland; `main.py` otomatik ayarlar).

## Videolar geç açılıyorsa
Medya bilgisi penceresi (`I`) içinde **"Son açılış süresi"** görünür: çözme / dosyayı açma / ilk kare / toplam.
- **çözme** uzunsa: YouTube link çözme (Deno / yt-dlp-ejs). Aynı link ikinci kez anında açılır.
- **dosyayı açma** uzunsa: ağ / sunucu ya da ağ analizi. Tercihler → Performans → "Hızlı başlatma"yı aç/kapat ve karşılaştır.
- **ilk kare** uzunsa: ekran kartı / donanım çözümleme. Tercihler → "Donanım çözümlemeyi kullan"ı dene.

`missing picture in access unit` gibi ffmpeg çözücü uyarıları zararsızdır; hata olarak gösterilmez, Medya bilgisi'nde sayılır.
