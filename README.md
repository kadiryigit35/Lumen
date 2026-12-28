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
(**Tercihler → Çeviri**) ayrıca indirilir. YouTube için gereken Deno, `tools\deno.exe` olarak pakette
bulunuyorsa ayrıca kurman gerekmez. Eksikse `winget install DenoLand.Deno` komutuyla kurup Lumen'i yeniden başlat.

### Güncellemeler

Lumen her açılıştan 5 saniye sonra GitHub Releases'teki en son kararlı sürümü arka planda denetler.
Uygulama açık kaldığı sürece son denetimden 12 saat sonra tekrar kontrol eder.
Bu özellik kaynak koddan çalıştırırken de geçerlidir. Otomatik denetimde bağlantı hataları sessizce geçilir.
Yeni sürüm varsa sağ üstte **Yeni sürüm** düğmesi görünür. **Aç → Güncellemeleri denetle** ile
istediğin zaman kontrol edebilir, **Tercihler → Davranış** bölümünden otomatik denetimi kapatabilirsin.

Windows'ta kurulum sihirbazıyla yüklediysen **İndir** seçeneğiyle yeni paketi alabilirsin.
Lumen dosya boyutunu ve SHA-256 değerini GitHub'ın bildirdiği bilgilerle karşılaştırır.
**Lumen'i kapat ve kur** seçeneği açık işlemleri durdurur ve Windows kurulum sihirbazını başlatır.
İndirme ve kurulum ayrı ayrı onay gerektirir. Taşınabilir sürümde ve kaynak koddan çalıştırırken
güncelleme penceresi sürüm sayfasını açar.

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
  okunur/yazılır: `models\nllb-200\`, `data\settings.ini`, `data\streams2.json` (`app/paths.py`). Exe klasörüne yazılamıyorsa
  (ör. Program Files) `%LOCALAPPDATA%\Lumen` kullanılır. Geliştirmede ayarlar kayıt defterinde, `streams2.json` `~/.lumen` altında kalır.
- **DLL araması:** `main.py` sırayla exe klasörünü, gömülü dizini ve `tools\` klasörünü PATH'e ekler; kullanıcı exe'nin yanına kendi
  `libmpv-2.dll` dosyasını koyarak gömülü olanı değiştirebilir.
- **Çeviri araçları:** `build.bat`, FFmpeg ve FFprobe'u proje kökündeki `tools\` klasöründen veya PATH'ten bulup DLL bağımlılıklarıyla birlikte `dist\Lumen\tools` içine alır. İkisini de aynı FFmpeg paketinden kullan.
- **YouTube** için derleme sırasında önce `tools\deno.exe`, sonra PATH kontrol edilir. Deno bulunursa lisansıyla birlikte pakete kopyalanır ve çalıştığı doğrulanır. Bulunamazsa derleme uyarıyla devam eder. Lumen, yt-dlp Python modülünü paketler. mpv'nin ek yedek yolu için `tools\yt-dlp.exe` eklenebilir.
- **İsteğe bağlı araçlar:** GPU ile çeviri için `cuda\` klasörüne cuBLAS 12 / cuDNN 9 DLL'leri konabilir
  (yoksa otomatik CPU).
- **NLLB-200 ve Whisper modellerini Tercihler → Çeviri bölümünden ayrı ayrı indirip kaldırabilirsin.**
  Model dosyaları paketten ayrı tutulur. NLLB-200 yaklaşık 650 MB'tır.
  NLLB-200 modelinin lisansı CC-BY-NC-4.0'dır (ticari olmayan kullanım).
- Ağır işler (çeviri, indirme) aynı exe'nin `--subtrans-worker` bayrağlı ikinci bir süreci olarak çalışır; bitince RAM/VRAM tamamen boşalır.

## Windows kurulum sihirbazı

Inno Setup 6 kuruluysa proje kökünde `build-installer.bat` çalıştır. Kurulum dosyası `release\Lumen-Setup.exe` altında oluşur. Derleyici özel bir konumdaysa `ISCC` ortam değişkenine `ISCC.exe` yolunu ver.

Kurulan sürüm modelleri, ayarları ve oynatma listelerini `%LOCALAPPDATA%\Lumen` altında tutar.

Güncellemeyi dağıtmak için `app/version.py` içindeki sürümü artırıp kurulum paketini yeniden oluştur.
GitHub Releases'te aynı sürüm numarasıyla (örneğin `v1.1.2`) bir taslak oluştur ve
`release\Lumen-Setup.exe` dosyasını adını değiştirmeden ekle. Sürümü ön sürüm olarak işaretlemeden
**Latest** olarak yayımla. Uygulama, herkese açık sürüm bilgilerini GitHub anahtarı kullanmadan okur.

Kurulum, desteklenen dosya türleri için Lumen'i Windows'un **Birlikte aç** listesine ekler.
Mevcut varsayılanların korunur. Örneğin MP3 veya JPG dosyalarını çift tıklayarak Lumen'de açmak için
kurulumun son ekranındaki Windows ayarları seçeneğini işaretle veya **Ayarlar → Uygulamalar →
Varsayılan uygulamalar** bölümünde ilgili uzantı için Lumen'i seç. Taşınabilir sürüm bu kaydı yapmaz.

### İsteğe bağlı kod imzalama

Varsayılan derleme imzasızdır. Kurulum paketini imzalamak için Windows SDK'daki `signtool.exe` PATH'te,
güvenilir bir kod imzalama sertifikası ve özel anahtarı da geçerli kullanıcının sertifika deposunda olmalı.
PowerShell'de `Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert` ile doğru sertifikanın parmak izini bul.

```powershell
$env:LUMEN_SIGN_THUMBPRINT = "SERTIFIKANIN_40_HANELI_PARMAK_IZI"
.\build-installer.bat
```

Bu seçenek Lumen'i, kurulum programını ve kaldırıcıyı zaman damgasıyla imzalar. İmzalama veya
doğrulama başarısız olursa işlem hata verir. Özel anahtarı veya sertifika parolasını projeye ekleme.
[Microsoft SmartScreen](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation)
yeni dosyalarda imza olsa bile uyarı gösterebilir.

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
- İnternet videolarında ileri sarma için 512 MiB, geri sarma için 192 MiB önbellek sınırı kullanılır. Yerel dosyalarda sınırları seçtiğin profil belirler. Bellek kullanımı içeriğe göre değişir.
- Sarma sonrası "görüntü var ses yok" boşluğuna karşı: online videolarda `cache-pause-wait=0.5` ve `audio-buffer=0.5`; ses bekçisi (watchdog) ~2,5 sn içinde sesi yeniden eşitler. Konsolda `WATCHDOG …` satırı basılır.

## Hız / internet videoları
Lumen, YouTube gibi sitelerin bağlantılarını yt-dlp ile çözer.

- Çözülen adresler `streams2.json` dosyasına kaydedilir ve süreleri dolana kadar kullanılır.
- Bağlantı penceresine link yapıştırınca Enter'a basılmadan çözmeye başlanır; listedeki sıradaki link çalarken önceden çözülür.
- YouTube'da görüntü veya ayrı ses akışı açılmazsa Lumen ses ve görüntüyü birlikte taşıyan bir akışı dener. Bu akışın çözünürlüğü daha düşük olabilir.
- Akış oynatma sırasında kesilirse Lumen bağlantıyı yenileyip kaldığın yerden devam etmeyi dener.
- Harici `yt-dlp.exe` bulunursa son seçenek olarak mpv'nin kendi çözücüsü de kullanılabilir. Video açılamazsa **Oynat** ile tekrar deneyebilirsin.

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
