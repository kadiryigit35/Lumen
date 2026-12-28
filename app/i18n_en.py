"""Türkçe kaynak ¦ İngilizce. Her satır bir anahtar; {} değişken kısım."""

TABLE = r"""
Aç¦Open
GitHub'da yeni sürümleri otomatik denetle¦Automatically check GitHub for new versions
Güncellemeleri denetle¦Check for updates
Güncellemeler denetleniyor…¦Checking for updates…
Yeni sürüm {}¦Update {}
Yeni sürümü incele¦View the new version
Lumen güncellemesi¦Lumen update
Lumen {} güncel.¦Lumen {} is up to date.
GitHub'dan sürüm bilgisi alınamadı. Daha sonra tekrar dene.¦Couldn't check GitHub for updates. Try again later.
Sürüm notları¦Release notes
Daha sonra¦Later
GitHub'dan {} MiB indirilecek. Kurulum için tekrar onay istenecek.¦Download {} MiB from GitHub. You'll be asked again before installing.
Bu sürümün indirme seçeneklerini GitHub'da görebilirsin.¦See download options for this version on GitHub.
GitHub'da aç¦View on GitHub
Kurulum dosyası GitHub'dan indiriliyor…¦Downloading the installer from GitHub…
Dosya doğrulandı. Kurulum Lumen'i kapatır ve devam eden işlemleri durdurur.¦File verified. Setup will close Lumen and stop any active tasks.
Lumen'i kapat ve kur¦Close Lumen and install
Güncelleme tamamlanamadı. Sürüm notlarından GitHub sayfasını açabilirsin.¦Couldn't complete the update. Open the GitHub page using Release notes.
Oynatma listesi (P)¦Playlist (P)
Tercihler (Ctrl+,)¦Preferences (Ctrl+,)
Küçült¦Minimize
Büyüt / Geri al¦Maximize / Restore
Kapat¦Close
Tıkla: kalan süreyi göster / toplam süreyi göster¦Click to switch between remaining and total time
Oynat / Duraklat (Boşluk)¦Play / Pause (Space)
Önceki dosya (PgUp)¦Previous file (PgUp)
Sonraki dosya (PgDown)¦Next file (PgDown)
Durdur¦Stop
Karıştır (Shift+R)¦Shuffle (Shift+R)
Tekrar (R)¦Repeat (R)
Oynatma hızı ( [ ] tuşları )¦Playback speed ( [ ] keys )
Altyazı aç/kapat (V) — sağ tık: hızlı ayarlar¦Toggle subtitles (V) — right-click: quick settings
Daha fazla: ses, görüntü, bölümler, ekran görüntüsü…¦More: audio, video, chapters, screenshot…
Sessiz (M)¦Mute (M)
Tam ekran (F)¦Fullscreen (F)
{} sn geri (←)¦Back {} s (←)
{} sn ileri (→)¦Forward {} s (→)
Şimdi çalıyor: {}¦Now playing: {}
Sonraki: {}¦Next: {}
Tekrar: kapalı¦Repeat: off
Tekrar: tüm liste¦Repeat: whole list
Tekrar: bu dosya¦Repeat: this file
{} (R)¦{} (R)
Karıştır: açık (Shift+R)¦Shuffle: on (Shift+R)
Karıştır: kapalı (Shift+R)¦Shuffle: off (Shift+R)
Karıştır: açık¦Shuffle: on
Karıştır: kapalı¦Shuffle: off
Medya dosyaları¦Media files
Tüm dosyalar¦All files
Altyazı¦Subtitles
Görseller¦Images
Video aç¦Open video
Dosya aç¦Open file
Listeye ekle¦Add to list
Altyazı seç¦Choose subtitle
Oynatma motoru (libmpv) bulunamadı.¦Playback engine (libmpv) not found.
1) İndirme sayfasını aç, 'mpv-dev-x86_64-…7z' dosyasını indir¦1) Open the download page and get 'mpv-dev-x86_64-…7z'
   (v3 OLMAYAN olanı; eski bilgisayarlarda da çalışır).¦   (the NON-v3 one; it also runs on older PCs).
2) 7-Zip ile aç ve içindeki libmpv-2.dll dosyasını şu klasöre kopyala:¦2) Extract with 7-Zip and copy libmpv-2.dll into this folder:
3) Lumen'i yeniden başlat.¦3) Restart Lumen.
Python'un 64 bit olması gerekir.¦Python must be 64-bit.
Kurulum: sudo apt install libmpv2  (eski sürümlerde libmpv1)¦Install: sudo apt install libmpv2  (libmpv1 on older releases)
İndirme sayfasını aç¦Open download page
Bu video özel; oynatılamaz.¦This video is private and can't be played.
Bu video bulunduğun bölgede izlenemiyor (bölge kısıtlaması).¦This video isn't available in your region.
Bu video yaş sınırlı: izlemek için YouTube girişi (tarayıcı çerezi) gerekiyor.¦This video is age-restricted: a YouTube sign-in (browser cookie) is required.
YouTube doğrulama istiyor. Bağlantıyı tarayıcıda kontrol et.¦YouTube requires verification. Check the link in your browser.
YouTube akışı bulunamadı. Lumen ve Deno'nun güncel olduğunu kontrol et.¦No YouTube stream found. Check that Lumen and Deno are up to date.
Sunucu erişimi reddetti (bağlantının süresi dolmuş olabilir).¦The server refused access (the link may have expired).
Bağlantı koptu ya da sunucuya ulaşılamıyor.¦Connection lost or server unreachable.
Profil: {}¦Profile: {}
Dosya bulunamadı: {}¦File not found: {}
Dosya bulunamadı¦File not found
Kaldığın yerden devam: {}¦Resuming at {}
Yükleniyor…¦Loading…
{} konumu yükleniyor…¦Buffering at {}…
Seçilen konum yüklenemedi.¦Could not load the selected position.
Bağlantı çözülüyor…¦Resolving link…
Medya açılamadı.¦Could not open the media.
YouTube ses veya görüntü akışı açılamadı.¦Could not open the YouTube audio or video stream.
YouTube görüntü akışı bulunamadı.¦No video stream found on YouTube.
Bağlantı zaman aşımına uğradı.¦Connection timed out.
Bağlantı aç¦Open link
Listeye bağlantı ekle¦Add link to list
Panoda geçerli bir bağlantı ya da dosya yolu yok.¦No valid link or file path in the clipboard.
Klasör: {}¦Folder: {}
Şimdi çal¦Play now
Sıraya ekle¦Add to queue
Sıradaki yap¦Play next
Playliste ekle¦Add to playlist
Listeden kaldır¦Remove from list
Sırada / listede sonraki dosya yok.¦No next file in the queue or list.
Listede önceki dosya yok.¦No previous file in the list.
çözme {} sn · dosyayı açma {} sn · ilk kare {} sn · toplam {} sn¦resolve {} s · open {} s · first frame {} s · total {} s
Akış beklenmedik şekilde bitti¦Stream ended unexpectedly
Bağlantı sorunu¦Connection problem
{} — bağlantı yenileniyor…¦{} — refreshing link…
Altyazı stili güncellendi¦Subtitle style updated
Altyazı kapalı¦Subtitles off
Altyazı parçası: {}¦Subtitle track: {}
Altyazı: açık¦Subtitles: on
Altyazı: kapalı¦Subtitles: off
Gömülü altyazı yok¦No embedded subtitles
Altyazı: {}¦Subtitle: {}
kapalı¦off
açık¦on
Altyazı gecikmesi sıfırlandı¦Subtitle delay reset
Altyazı gecikmesi: {} sn¦Subtitle delay: {} s
Önce bir video aç.¦Open a video first.
Altyazı yüklendi: {}¦Subtitle loaded: {}
Altyazı yüklenemedi.¦Could not load the subtitle.
Seçili ses parçası bulunamadı.¦Selected audio track not found.
Whisper base veya small¦Whisper base or small
Oto Çeviri¦Auto Translate
Önce Tercihler → Çeviri bölümünden şu modelleri indirmelisiniz:¦First download these models in Preferences → Translation:
Canlı çeviri için sarılabilir bir video gerekir. Modu Tercihler → Çeviri'den değiştirebilirsin.¦Live translation needs a seekable video. Change the mode in Preferences → Translation.
Sesten çeviri¦Translate from audio
Video sesi nasıl çevrilsin?¦How should the audio be translated?
Tüm videoyu çevir¦Translate the whole video
Oynarken canlı çevir¦Translate live while playing
Canlı çeviri için ileri ve geri sarılabilen bir video gerekir.¦Live translation needs a video you can seek.
Canlı ses çevirisi¦Live audio translation
Arka planda ek güç tüketir. Kasma veya donma olursa Oto Çeviri menüsünden canlı çeviriyi durdur. İlk altyazı, ilk ses parçası hazır olduğunda görünür.¦Uses extra power in the background. If playback stutters, stop live translation from the Auto Translate menu. The first subtitle appears once the first audio chunk is ready.
Bu ayarı Tercihler → Çeviri bölümünden değiştirebilirsin.¦You can change this in Preferences → Translation.
Altyazı, tüm video işlendiğinde görünür.¦The subtitle appears when the whole video has been processed.
Harici ses kaynağı bulunamadı.¦External audio source not found.
Canlı altyazı yükleniyor…¦Loading live subtitles…
Çeviri ({}) · Canlı¦Translation ({}) · Live
Çeviri ({})¦Translation ({})
Canlı altyazı yüklenemedi.¦Could not load live subtitles.
Canlı çeviri etkin¦Live translation active
Canlı altyazı yüklendi.¦Live subtitles loaded.
Harici altyazı bulundu, indiriliyor: {}¦External subtitle found, downloading: {}
Gömülü altyazı çıkarılıyor: {}¦Extracting embedded subtitle: {}
Aktif altyazı URL'si alındı, indiriliyor…¦Got the active subtitle URL, downloading…
Altyazı bulundu (listeden), indiriliyor…¦Subtitle found (from list), downloading…
Videodaki altyazı ({}) metin değil grafik/resim (PGS) tabanlıdır. NLLB-200 çevirisi için metin (SRT) gerekir. Lütfen bir .srt dosyasını pencereye sürükleyip bırakın.¦The subtitle in this video ({}) is image-based (PGS), not text. NLLB-200 needs text (SRT). Please drag and drop an .srt file onto the window.
Altyazı akışları taranıyor (ffprobe)…¦Scanning subtitle streams (ffprobe)…
Altyazı çevriliyor… Uzun videolarda bu işlem biraz zaman alabilir.¦Translating subtitles… This may take a while for long videos.
Canlı çeviri · %{}¦Live translation · {}%
Oto Çeviri · %{}¦Auto Translate · {}%
Çeviri altyazısı yüklendi.¦Translated subtitle loaded.
Çeviri altyazısı yüklenemedi.¦Could not load the translated subtitle.
Model indirildi.¦Model downloaded.
Ses parçası: {}¦Audio track: {}
Tek ses parçası var¦Only one audio track
Ses: {}%¦Volume: {}%
Ses: {}¦Audio: {}
Ses gecikmesi sıfırlandı¦Audio delay reset
Ses gecikmesi: {} ms¦Audio delay: {} ms
Ses dengeleme: {}¦Volume normalization: {}
En/boy oranı: {}¦Aspect ratio: {}
otomatik¦auto
Döndür: {}°¦Rotate: {}°
Ekranı doldur: {}¦Fill screen: {}
Son açılış süresi:  {}¦Last open time:  {}
A-B döngüsü: {} → {}¦A-B loop: {} → {}
A noktası: {}  (B için tekrar bas)¦Point A: {}  (press again for B)
A-B döngüsü kapalı¦A-B loop off
Ekran görüntüsü kaydedildi: {}¦Screenshot saved: {}
Her zaman üstte: {}¦Always on top: {}
Sessiz¦Muted
Hız: {}×¦Speed: {}×
Bir medya dosyası sürükleyip bırak¦Drag and drop a media file
Ctrl+O  dosya aç    ·    Ctrl+V  bağlantı yapıştır¦Ctrl+O  open file    ·    Ctrl+V  paste link
Bildirimi kapat¦Dismiss notification
Video bağlantısı:¦Video link:
Tamam¦OK
İptal¦Cancel
Uygula¦Apply
Parlaklık¦Brightness
Kontrast¦Contrast
Doygunluk¦Saturation
Gama¦Gamma
Ton¦Hue
Görüntü ayarları¦Picture settings
Sıfırla¦Reset
Medya bilgisi¦Media info
Döndür (yalnızca görünüm)¦Rotate (view only)
Sığdır / Gerçek boyut¦Fit / Actual size
Medya bilgisi (I)¦Media info (I)
Pencereye sığdır¦Fit to window
Yakınlaştırma: %{}¦Zoom: {}%
Gerçek boyut¦Actual size
Şu an oynatılan bir medya yok (yükleme başarısız olduysa mpv hiçbir şey çözmemiştir).¦No media is playing (if loading failed, mpv decoded nothing).
Şu an oynatılan bir medya yok.¦No media is playing.
Başlık:  {}¦Title:  {}
Kaynak:  {}¦Source:  {}
Kapsayıcı:  {}¦Container:  {}
Video codec:  {}¦Video codec:  {}
Çözünürlük:  {}¦Resolution:  {}
Kare hızı (dosya):  {}¦Frame rate (file):  {}
Gerçek gösterim hızı:  {} kare/sn¦Actual display rate:  {} fps
Donanım çözümleme:  {}¦Hardware decoding:  {}
Donanım çözümleme ayarı:  {}¦Hardware decoding setting:  {}
okunamadı¦unreadable
kapalı (yazılım çözme)¦off (software decoding)
kapalı (yazılım çözme) — ayar açık, ama bu codec / ekran kartı donanımla çözülemiyor olabilir¦off (software decoding) — enabled, but this codec / GPU may not support it
açık ({})¦on ({})
Atlanan kare (çözücü / ekran):  {}¦Dropped frames (decoder / display):  {}
Geciken kare (ekran):  {}¦Delayed frames (display):  {}
Ses-görüntü farkı:  {}¦A/V difference:  {}
Ses codec:  {}¦Audio codec:  {}
Video bit hızı:  {} kb/sn¦Video bitrate:  {} kb/s
Çözücü uyarıları (genelde zararsız):  {}¦Decoder warnings (usually harmless):  {}
Önbellekteki süre:  {} sn¦Buffered:  {} s
İndirme hızı:  {} MB/sn¦Download speed:  {} MB/s
Önbellek:  doluyor — oynatma ağı bekliyor¦Cache:  filling — waiting for the network
Görüntü çıkışı / ekran eşleme:  {}¦Video output / sync:  {}
Ölçekleme / ara değerleme:  {}¦Scaling / interpolation:  {}
Çevriliyor %p%¦Translating %p%
Canlı çeviriyi durdur¦Stop live translation
Çeviriyi iptal et¦Cancel translation
Dosya aç…¦Open file…
Bağlantı aç…¦Open link…
Panodan yapıştır ve aç¦Paste from clipboard and open
Playlist'i kaydet…¦Save playlist…
Playlist yükle¦Load playlist
Son açılanlar¦Recent
Listeyi temizle¦Clear list
Altyazı açık¦Subtitles on
Kapalı¦Off
(bu videoda gömülü altyazı yok)¦(no embedded subtitles)
Altyazı dosyası yükle…¦Load subtitle file…
Oto Çeviri (yerel / akış)¦Auto Translate (local / stream)
Gecikme: {} sn¦Delay: {} s
Gecikme: {} ms¦Delay: {} ms
Daha erken göster¦Show earlier
Daha geç göster¦Show later
Gecikmeyi sıfırla¦Reset delay
Boyut¦Size
Renk¦Color
Konum¦Position
Arka plan kutusu¦Background box
Tüm altyazı ayarları…¦All subtitle settings…
Ses¦Audio
(ses parçası yok)¦(no audio tracks)
Sesi daha erken¦Audio earlier
Sesi daha geç¦Audio later
Ses dengeleme (seviyeyi eşitle)¦Normalize volume
Altyazı aç / kapat¦Toggle subtitles
Sonraki altyazı parçası¦Next subtitle track
Oto Çeviri (NLLB-200)¦Auto Translate (NLLB-200)
Görüntü¦Video
En/boy oranı¦Aspect ratio
Otomatik¦Automatic
Döndür (şimdi {}°)¦Rotate (now {}°)
Ekranı doldur (kenarları kırp)¦Fill screen (crop edges)
Parlaklık / kontrast…¦Brightness / contrast…
Oynatma¦Playback
A-B döngüsü¦A-B loop
Bir kare ileri¦Step one frame forward
Bir kare geri¦Step one frame back
Hızı sıfırla¦Reset speed
Bölümler¦Chapters
Bölüm {}¦Chapter {}
Ekran görüntüsü al¦Take screenshot
Klip al / kırp…¦Clip / trim…
Her zaman üstte¦Always on top
Medya bilgisi…¦Media info…
⚙  Tercihler (Ayarlar)…¦⚙  Preferences (Settings)…
Otomatik (önerilen)¦Automatic (recommended)
Hafif¦Light
Dengeli¦Balanced
Kaliteli¦Quality
Profil otomatik seçilir.¦The profile is chosen automatically.
Hafifletilmiş çözümleme, basit ölçekleme, gerekirse kare atlayarak akıcılığı korur. Online videolar en fazla 480p (H.264 öncelikli).¦Lighter decoding, simple scaling, drops frames if needed to stay smooth. Online videos up to 480p (H.264 preferred).
Kalite ve hız dengesi. Online videolar en fazla 1080p (H.264 öncelikli).¦A balance of quality and speed. Online videos up to 1080p (H.264 preferred).
Yüksek kaliteli ölçekleme, ekran yenilemesine eşleme, kare ara değerleme (akıcı hareket) ve renk bantlanması giderme. Online videolarda sınır yok.¦High-quality scaling, display sync, frame interpolation (smooth motion) and debanding. No limit for online videos.
Bu bilgisayar: {} işlemci çekirdeği, {} GB RAM → {}¦This computer: {} CPU cores, {} GB RAM → {}
Küçük¦Small
Normal¦Normal
Büyük¦Large
Çok büyük¦Very large
Beyaz¦White
Sarı¦Yellow
Açık yeşil¦Light green
Turkuaz¦Turquoise
Yok¦None
İnce¦Thin
Kalın¦Thick
Altta¦Bottom
Biraz yukarıda¦Slightly higher
Yukarıda¦Higher
Otomatik (UTF-8, değilse Türkçe)¦Automatic (UTF-8, else Turkish)
Türkçe (Windows-1254)¦Turkish (Windows-1254)
Türkçe (ISO-8859-9)¦Turkish (ISO-8859-9)
Türkçe öncelikli¦Prefer Turkish
İngilizce öncelikli¦Prefer English
Türkçe¦Turkish
İngilizce¦English
Almanca¦German
Fransızca¦French
İspanyolca¦Spanish
Rusça¦Russian
Arapça¦Arabic
Japonca¦Japanese
Korece¦Korean
İtalyanca¦Italian
Portekizce¦Portuguese
Çince (sadeleştirilmiş)¦Chinese (simplified)
Felemenkçe¦Dutch
Lehçe¦Polish
Ukraynaca¦Ukrainian
Parça {}¦Track {}
{} (harici)¦{} (external)
{} — {}¦{} — {}
Sıra¦Queue
Playlistlerim¦My playlists
Sırada¦Up next
Sırada · {}¦Up next · {}
Sırayı temizle¦Clear queue
Sıraya dosya ekle…¦Add files to queue…
Sıraya bağlantı ekle…¦Add link to queue…
Çalan listeye dosya ekle…¦Add files to current list…
Çalan listeye bağlantı ekle…¦Add link to current list…
Sıraya / listeye ekle¦Add to queue / list
Çalan listeyi playlist olarak kaydet¦Save current list as playlist
Çalan listeyi temizle¦Clear current list
Henüz kayıtlı playlist yok.¦No saved playlists yet.
Sıra sekmesindeki yer imi düğmesiyle¦Use the bookmark button on the Queue tab
listenizi kaydedin.¦to save your list.
Yüklemek için çift tıkla · sağ tık: düzenle, kapak, sil¦Double-click to load · right-click: edit, cover, delete
Çalma listesi¦Playlist
Playlist: {}¦Playlist: {}
{} öğe sonraki olarak ayarlandı.¦{} item(s) set to play next.
{} öğe sıraya eklendi.¦{} item(s) added to the queue.
Sıradan kaldır¦Remove from queue
Sıraya ekle¦Add to queue
Sıraya bağlantı ekle¦Add link to queue
{} öğe¦{} item(s)
Yükle ve oynat¦Load and play
Playlisti sıraya ekle¦Add playlist to queue
Düzenle…¦Edit…
Kapak fotoğrafını değiştir…¦Change cover image…
Kapak fotoğrafı ekle…¦Add cover image…
Kapağı kaldır¦Remove cover
Yeniden adlandır…¦Rename…
Sil¦Delete
Playlist okunamadı: {}¦Could not read playlist: {}
geçersiz playlist biçimi¦invalid playlist format
Playlist boş: {}¦Playlist is empty: {}
Yeniden adlandır¦Rename
Yeni ad:¦New name:
Bu adda bir playlist zaten var.¦A playlist with this name already exists.
Yeniden adlandırılamadı: {}¦Rename failed: {}
Playlist'i sil¦Delete playlist
“{}” silinsin mi?¦Delete “{}”?
Vazgeç¦Cancel
Silinemedi: {}¦Delete failed: {}
Playlist'i düzenle¦Edit playlist
Kapak fotoğrafı¦Cover image
Fotoğraf seç…¦Choose image…
Playlist adı:¦Playlist name:
Sürükleyerek sırala · çift tıkla: başlığı değiştir¦Drag to reorder · double-click to rename
Dosya ekle…¦Add files…
Bağlantı ekle…¦Add link…
Öğe ekle¦Add item
Seçilenleri listeden çıkar¦Remove selected
Kaydet¦Save
Dosya bulunamadı:¦File not found:
Playlist'e ekle¦Add to playlist
Playlist'e bağlantı ekle¦Add link to playlist
Kapak fotoğrafı seç¦Choose cover image
Görsel okunamadı.¦Could not read the image.
Geçerli bir ad gir.¦Enter a valid name.
Liste boş olamaz.¦The list can't be empty.
Playlist güncellendi: {}¦Playlist updated: {}
Playlist kaydedilemedi: {}¦Could not save playlist: {}
Kapak fotoğrafı kaydedilemedi.¦Could not save the cover image.
Yeni playlist oluştur…¦New playlist…
“{}” playlistinde zaten var.¦Already in “{}”.
{} öğe “{}” playlistine eklendi ({} tanesi zaten vardı)¦Added {} item(s) to “{}” ({} already there)
{} öğe “{}” playlistine eklendi¦Added {} item(s) to “{}”
Yeni playlist¦New playlist
Oluştur¦Create
Geçerli bir playlist adı gir.¦Enter a valid playlist name.
Yeni playlist oluşturuldu: {} ({} öğe)¦Playlist created: {} ({} items)
Kaydedilecek bir liste yok.¦There is no list to save.
Playlist'i kaydet¦Save playlist
“{}” zaten kayıtlı. Üzerine yazılsın mı?¦“{}” already exists. Overwrite?
Üzerine yaz¦Overwrite
Playlist kaydedildi: {} ({} öğe)¦Playlist saved: {} ({} items)
(kayıtlı playlist yok)¦(no saved playlists)
Dosyadan yükle…¦Load from file…
Playlist yüklendi: {} ({} öğe)¦Playlist loaded: {} ({} items)
{}: {}. Sırada / listede oynatılabilir başka medya yok.¦{}: {}. Nothing else playable in the queue or list.
⚠ {}: {} — sonraki medyaya geçildi¦⚠ {}: {} — skipped to the next item
Orijinal kopya (çok hızlı)¦Original copy (very fast)
Yeniden kodlamaz; kesim en yakın anahtar kareye oturur. Hız değişince kullanılamaz.¦No re-encoding; cuts snap to the nearest keyframe. Unavailable when speed changes.
Kayıpsız¦Lossless
CRF 0 — çok büyük dosya.¦CRF 0 — very large file.
Yüksek kalite¦High quality
Küçük dosya¦Small file
Normal (1×)¦Normal (1×)
Ağır çekim — {}¦Slow motion — {}
Hızlı çekim — {}¦Fast motion — {}
Klip aracı bu dosyada kullanılamıyor.¦The clip tool can't be used on this file.
Ses (*{})¦Audio (*{})
Klip al¦Clip
Şarkı sözlerini dışa aktar (SRT)…¦Export lyrics (SRT)…
Şarkı sözleri¦Lyrics
Zaman damgası¦Timestamps
Cümle cümle¦By sentence
3 kelimelik¦3 words
2 kelimelik¦2 words
Kelime kelime¦Word by word
Sözler taslaktır; kaydetmeden önce kontrol et. Gruplamayı değiştirmek elle yaptığın düzeltmeleri sıfırlar.¦The lyrics are a draft; check them before saving. Changing the grouping discards your manual edits.
SRT olarak kaydet…¦Save as SRT…
SRT olarak kaydet¦Save as SRT
Kaydedildi: {}¦Saved: {}
Söz algılanamadı.¦No lyrics were detected.
Sözler çıkarılıyor… {} / {}¦Extracting lyrics… {} / {}
Uzun boşluklar yeniden dinleniyor…¦Checking long gaps for missed lyrics…
Sözler çıkarıldı.¦Lyrics extracted.
Bu özellik orta ve üstü bilgisayarlar içindir; işlem sürerken bilgisayar yavaşlayabilir. Şarkılarda sözler konuşmaya göre daha hatalı çıkar.¦This feature is meant for mid-range or better computers; your computer may slow down while it runs. Lyrics in songs come out less accurately than speech.
Bu özellik için Whisper small modelini indirmeniz gerekiyor (yaklaşık 485 MB). Onaylıyor musunuz?¦This feature needs the Whisper small model (about 485 MB). Download it?
Model indiriliyor. Bitince sözleri yeniden dışa aktar.¦Downloading the model. Export the lyrics again when it finishes.
Kapat (K)¦Close (K)
Başlangıç¦Start
Bitiş¦End
Hız¦Speed
Klibin hızı: normal, ağır çekim ya da hızlı çekim¦Clip speed: normal, slow or fast motion
Kalite¦Quality
Sesi kaldır¦Remove audio
Klasörde göster¦Show in folder
Önizle¦Preview
Seçili aralığı, seçili hızda oynatıcıda döngü halinde oynat (kaydetmeden kontrol et)¦Loop the selection in the player at the chosen speed (check before saving)
Videoyu indir¦Download video
Videonun tamamını yeniden kodlamadan doğrudan dosyaya indir (Stremio / yt-dlp / doğrudan bağlantılar)¦Download the whole video without re-encoding (Stremio / yt-dlp / direct links)
Klibi kaydet…¦Save clip…
Klibi kaydet¦Save clip
Örnek: 83.5  ya da  1:23.5  — Enter ile uygula¦Example: 83.5 or 1:23.5 — press Enter to apply
−0,1 sn  (Shift: −1 sn)¦−0.1 s  (Shift: −1 s)
+0,1 sn  (Shift: +1 sn)¦+0.1 s  (Shift: +1 s)
Şimdiki konum¦Current position
Oynatıcının şu anki karesini başlangıç noktası yap¦Use the current frame as the start point
Oynatıcının şu anki karesini bitiş noktası yap¦Use the current frame as the end point
Süre geçersiz. Örnek: 83.5  ya da  1:23.5¦Invalid time. Example: 83.5 or 1:23.5
Oynatıcıda başka bir video açık; bu panel o video için değil.¦A different video is open; this panel doesn't apply to it.
Başlangıç: {}¦Start: {}
Bitiş: {}¦End: {}
Seçili {} sn  →  çıktı {} sn  ·  toplam {}¦Selected {} s  →  output {} s  ·  total {}
Seçili {} sn  ·  toplam {}¦Selected {} s  ·  total {}
Önizlemeyi durdur¦Stop preview
Bitiş, başlangıçtan en az 0,1 sn sonra olmalı.¦End must be at least 0.1 s after start.
Video süresi henüz bilinmiyor; yüklenince tekrar dene.¦Duration not known yet; try again once loaded.
Çıktı, kaynak dosyanın üzerine yazılamaz. Başka bir ad seç.¦The output can't overwrite the source file. Choose another name.
Klip hazırlanıyor… (tek FFmpeg işlemi)¦Preparing clip… (single FFmpeg pass)
İptal et¦Cancel
Kaydedildi: {}¦Saved: {}
Klip kaydedildi: {}¦Clip saved: {}
Klip iptal edildi.¦Clip cancelled.
Klip oluşturulamadı: {}¦Could not create clip: {}
FFmpeg çıkış kodu {}¦FFmpeg exit code {}
FFmpeg başlatılamadı: {}¦Could not start FFmpeg: {}
Klip hazırlanıyor… Kapatırsan işlem iptal olur (paneldeki ✕).¦Preparing clip… Closing the panel (✕) cancels it.
Canlı yayından / süresi bilinmeyen videodan klip alınamaz.¦Can't clip a live stream or a video of unknown length.
ffmpeg / ffprobe bulunamadı. İkisini Lumen'in yanındaki 'tools' klasörüne koy ya da PATH'e ekle.¦ffmpeg / ffprobe not found. Put both in the 'tools' folder next to Lumen or add them to PATH.
Bu bağlantıdan doğrudan klip alınamıyor (video henüz çözülmemiş olabilir).¦Can't clip directly from this link (it may not be resolved yet).
Tercihler¦Preferences
Profile göre¦Follow profile
En yüksek¦Highest
2 sn¦2 s
3,5 sn¦3.5 s
5 sn¦5 s
8 sn¦8 s
10 sn¦10 s
15 sn¦15 s
20 sn¦20 s
30 sn¦30 s
Sadece sesten çevir¦Always translate from audio
Önce altyazı, altyazı yoksa ses¦Subtitles first, audio if none
Sadece altyazıdan çevir¦Translate from subtitles only
Otomatik (kurulu modeller arasından seç)¦Automatic (pick from installed models)
Hafif — base (~145 MB, hızlı)¦Light — base (~145 MB, fast)
Daha doğru — small (~485 MB)¦More accurate — small (~485 MB)
Performans profili¦Performance profile
Donanım çözümlemeyi kullan (ekran kartı)¦Use hardware decoding (GPU)
Video takılıyor, bozuluyor ya da çöküyorsa bunu kapatmayı dene.¦Try turning this off if video stutters, glitches or crashes.
Hızlı başlatma (internet videoları için kısa analiz)¦Fast start (short analysis for online videos)
Videolar daha çabuk açılır; nadir bir akışta ses/görüntü geç algılanırsa kapat.¦Videos open faster; turn off if a rare stream detects audio/video late.
Online video kalitesi (YouTube vb.)¦Online video quality (YouTube etc.)
Performans¦Performance
Temel renkler¦Base colors
Vurgu rengi¦Accent color
Özel renk…¦Custom color…
Renkler Tamam'a basınca uygulanır.¦Colors apply when you press OK or Apply.
Görünüm¦Appearance
Gece¦Night
Koyu¦Dark
Gri¦Gray
Açık¦Light
Mor¦Purple
Mavi¦Blue
Yeşil¦Green
Turuncu¦Orange
Kırmızı¦Red
Pembe¦Pink
Örnek altyazı metni¦Sample subtitle text
Türkçe: ğ ü ş ı ö ç İ¦Turkish: ğ ü ş ı ö ç İ
Varsayılan¦Default
Kalın yazı¦Bold text
Arka plan kutusu (kontur yerine)¦Background box (instead of outline)
Videoyla aynı adlı altyazı dosyasını otomatik yükle¦Auto-load the subtitle file with the same name as the video
Tam ekranda kontrol paneli açılınca altyazıyı panelin üstüne kaydır¦In fullscreen, move subtitles above the control panel when it shows
Kontur¦Outline
Yazı tipi¦Font
Karakter kodlaması¦Text encoding
Dil önceliği¦Language priority
Stilli (ASS/SSA) altyazılarda yazı stili dosyanın kendisinden gelir. Türkçe karakterler bozuk görünüyorsa kodlamayı değiştir.¦Styled (ASS/SSA) subtitles use their own style. If Turkish characters look broken, change the encoding.
Kontrolleri otomatik gizle¦Auto-hide controls
Fare bu kadar süre hareketsiz kalınca üst ve alt çubuklar kaybolur; fare kımıldayınca geri gelir.¦Top and bottom bars hide after the mouse is idle this long and return when it moves.
Pencere modunda da gizle (kapalıysa yalnızca tam ekranda)¦Also hide in windowed mode (otherwise fullscreen only)
Oynatma bitince listedeki sonrakine geç¦Play the next item when playback ends
Dosya açınca aynı klasördeki aynı türden dosyaları listeye ekle¦When opening a file, add files of the same type from its folder
Kaldığı yerden sürdür¦Resume where you left off
Ekranın üstünde bildirim göster¦Show notifications at the top
Davranış¦Behavior
Fare ve tıklama hareketleri¦Mouse and click gestures
Fare tekerleği ile ses seviyesini değiştir¦Change volume with the mouse wheel
Tek tıklama: oynat / duraklat¦Single click: play / pause
Çift tıklama (orta bölge): tam ekrana geç / tam ekrandan çık¦Double-click (center): enter / exit fullscreen
Çift tıklama (sol / sağ bölge): geri / ileri sar¦Double-click (left / right): seek back / forward
Sarma süresi¦Seek step
Video alanı üçe bölünür: soldaki üçte bir geri, sağdaki üçte bir ileri sarar, ortası tam ekrandır. Çift tıklama özelliklerinden biri açıkken tek tıklama çift tıklamayı ayırt etmek için kısa bir an bekler.¦The video is split in three: left seeks back, right seeks forward, center toggles fullscreen. With a double-click gesture on, a single click waits briefly to tell them apart.
Hareketler¦Gestures
Çeviri modelleri¦Translation models
NLLB-200 · çeviri¦NLLB-200 · translation
Whisper base · ses tanıma¦Whisper base · speech recognition
Whisper small · ses tanıma¦Whisper small · speech recognition
İndir¦Download
Kaldır¦Remove
Oto Çeviri kaynağı¦Auto Translate source
Oynarken canlı çevir¦Translate live while playing
İlk kullanımda seçilir¦Chosen on first use
Hedef dil¦Target language
Ses tanıma modeli¦Speech model
Ses çevirisi modu¦Audio translation mode
Canlı çeviri arka planda güç tüketir. Takılma olursa tüm video moduna geçebilirsin.¦Live translation uses power in the background. Switch to whole-video mode if it stutters.
Çeviri¦Translation
Çeviri servisi kullanılamıyor.¦Translation service unavailable.
Model indiriliyor…¦Downloading model…
Model indiriliyor… {}¦Downloading model… {}
Kurulu · {}¦Installed · {}
Kurulu değil. İndirme boyutu {}.¦Not installed. Download size {}.
yaklaşık {}¦about {}
Hata: {}¦Error: {}
{} diskten silinsin mi?¦Delete {} from disk?
Efektler¦Effects
Dil¦Language
Açılış animasyonu¦Startup animation
Genel arayüz animasyonları¦General UI animations
Düğme ışıltısı (glow)¦Button glow
Işıltı şiddeti¦Glow strength
Düğme animasyonları (basma / dalga)¦Button animations (press / ripple)
Panel animasyonları (liste, pencereler, klip çekmecesi)¦Panel animations (playlist, dialogs, clip drawer)
Kar animasyonları¦Snow animations
Animasyon hızı¦Animation speed
Hareketi azalt (tüm hareketli efektleri durdurur)¦Reduce motion (stops all moving effects)
Mevcut Sade Görünüme Sıfırla / Tüm Efektleri Kapat¦Reset to Plain Look / Turn Off All Effects
Renk modu¦Color mode
Basit¦Simple
Gelişmiş¦Advanced
Üst bar¦Top bar
Kenar çubuğu¦Sidebar
Oynatıcı paneli¦Player panel
Arka plan¦Background
Düğmeler¦Buttons
Kenarlıklar¦Borders
Aktif durumlar¦Active states
Metin¦Text
Vurgu¦Accent
Altyazı rengi¦Subtitle color
Seç…¦Pick…
Bölge renklerini sıfırla¦Reset region colors
Listede video bulunamadı¦No video found in the list
Akış adresi bulunamadı¦Stream address not found
Altyazı hazırlanıyor…¦Preparing subtitle…
Ses ayıklanıyor…¦Extracting audio…
Ses tanıma başlatılıyor…¦Starting speech recognition…
Ses tanıma süreci durdu, CPU ile yeniden deneniyor…¦Speech recognition stopped, retrying on CPU…
Ses tanıma süreci beklenmedik şekilde sonlandı (ayrıntı: {}).¦Speech recognition ended unexpectedly (details: {}).
Ses ayıklanamadı: {}¦Audio extraction failed: {}
videoda ses akışı bulunamadı ya da ses boş¦no audio stream found, or the audio is empty
ffmpeg başlatılamadı: {}¦Could not start ffmpeg: {}
Çeviri süreci başlatılıyor…¦Starting translation…
Çeviri süreci beklenmedik şekilde sonlandı (ayrıntı: {}).¦Translation ended unexpectedly (details: {}).
Beklenmeyen hata: {}¦Unexpected error: {}
Modül yüklenemedi: {}¦Could not load module: {}
Önce Tercihler → Çeviri bölümünden NLLB-200 modelini indirmelisiniz.¦First download the NLLB-200 model in Preferences → Translation.
Önce Tercihler → Çeviri bölümünden {} indirmelisiniz.¦First download {} in Preferences → Translation.
bir Whisper modeli¦a Whisper model
Altyazı kaydedilemedi: {}¦Could not save subtitle: {}
Kaynak zaten hedef dilde.¦Source is already in the target language.
Canlı altyazı güncellenemedi: {}¦Could not update live subtitles: {}
İndirme süreci beklenmedik şekilde sonlandı (ayrıntı: {}).¦Download ended unexpectedly (details: {}).
huggingface_hub yüklenemedi: {}¦Could not load huggingface_hub: {}
Sunucuya bağlanılıyor…¦Connecting to server…
Model indirilemedi: {}¦Model download failed: {}
İndirilen model eksik görünüyor; lütfen tekrar deneyin.¦The downloaded model looks incomplete; please try again.
Model hazır.¦Model ready.
Bu videoda ayıklanabilir gömülü altyazı akışı bulunamadı (altyazı görüntüye gömülü olabilir).¦No extractable embedded subtitle stream (it may be burned into the picture).
{} bulunamadı. Lumen'in yanındaki tools klasörüne koyun veya PATH'e ekleyin.¦{} not found. Put it in the tools folder next to Lumen or add it to PATH.
ffprobe zaman aşımına uğradı.¦ffprobe timed out.
Video okunamadı: {}¦Could not read video: {}
Altyazı çıkarma zaman aşımına uğradı.¦Subtitle extraction timed out.
Altyazı çıkarılamadı: {}¦Subtitle extraction failed: {}
boş çıktı¦empty output
Altyazı parçalı bir akış listesi (HLS/DASH); tek dosya olarak indirilemez.¦The subtitle is a segmented playlist (HLS/DASH) and can't be downloaded as one file.
Altyazı indirilemedi: {}¦Subtitle download failed: {}
Altyazı dosyası çok büyük.¦Subtitle file is too large.
Sıkıştırılmış altyazı açılamadı.¦Could not decompress the subtitle.
Altyazı biçimi tanınmadı ya da içinde satır yok.¦Unknown subtitle format, or no lines in it.
faster-whisper yüklü değil ({}). Kurulum: pip install faster-whisper¦faster-whisper is not installed ({}). Install: pip install faster-whisper
Ses tanıma modeli ({}) indiriliyor…¦Downloading speech model ({})…
Ses tanıma modeli ({}) indiriliyor… {}¦Downloading speech model ({})… {}
Ses tanıma modeli indirilemedi: {}¦Speech model download failed: {}
İndirilen ses tanıma modeli eksik görünüyor; lütfen tekrar deneyin.¦The downloaded speech model looks incomplete; please try again.
Ses tanıma modeli hazır.¦Speech model ready.
Ses tanıma hazırlanıyor ({})…¦Preparing speech recognition ({})…
Ses tanıma modeli yükleniyor ({})…¦Loading speech model ({})…
Ses toplu işleme için hazırlanıyor ({})…¦Preparing audio for batch processing ({})…
Konuşma yazıya dökülüyor ({})… {}¦Transcribing ({})… {}
GPU kullanılamadı, CPU ile devam ediliyor…¦GPU unavailable, continuing on CPU…
Toplu ses tanıma başarısız, tekli işleme deneniyor…¦Batch recognition failed, trying single mode…
Ses tanıma başarısız: {}¦Speech recognition failed: {}
Videoda konuşma algılanamadı (ses boş ya da yalnızca müzik olabilir).¦No speech detected (audio may be empty or music only).
Konuşulan dil ('{}') çeviri motoru tarafından desteklenmiyor.¦The spoken language ('{}') isn't supported by the translator.
Konuşma yazıya döküldü.¦Transcription complete.
Kısayollar¦Shortcuts
Kutuya tıkla ve yeni tuşa bas. Başka eylemde kullanılan tuş oradan kaldırılır.¦Click a box and press a new key. A key used by another action is removed from it.
Varsayılan kısayollara dön¦Restore default shortcuts
“{}” programa ayrılmış, atanamaz.¦“{}” is reserved by the app and can't be assigned.
“{}” tuşu kullanılıyordu: “{}” eyleminden alındı.¦“{}” was already in use: removed from “{}”.
Oynat / duraklat¦Play / pause
Geri sar¦Seek back
İleri sar¦Seek forward
30 sn geri¦Back 30 s
30 sn ileri¦Forward 30 s
Sesi artır¦Volume up
Sesi azalt¦Volume down
Önceki dosya¦Previous file
Sonraki dosya¦Next file
Tam ekran¦Fullscreen
Oynatma listesi¦Playlist
Tekrar modu¦Repeat mode
Karıştır¦Shuffle
Sonraki altyazı¦Next subtitle
Altyazı −0.1 sn¦Subtitles −0.1 s
Altyazı +0.1 sn¦Subtitles +0.1 s
Altyazı −0.5 sn¦Subtitles −0.5 s
Altyazı +0.5 sn¦Subtitles +0.5 s
Altyazı gecikmesini sıfırla¦Reset subtitle delay
Gecikme panelini aç / kapat¦Toggle delay panel
Ses −100 ms¦Audio −100 ms
Ses +100 ms¦Audio +100 ms
Sonraki ses parçası¦Next audio track
Kare ileri¦Frame forward
Kare geri¦Frame back
Yavaşlat¦Slow down
Hızlandır¦Speed up
Normal hız¦Normal speed
Ekran görüntüsü¦Screenshot
Klip aracı¦Clip tool
Saydamlık (kasarsa kapat)¦Transparency (turn off if it lags)
Kontrol paneli yarı saydam¦Semi-transparent control panel
Altyazı gecikme paneli yarı saydam¦Semi-transparent subtitle delay panel
Mini oynatıcı yarı saydam¦Semi-transparent mini player
Mini oynatıcı¦Mini player
Sabitle (her zaman üstte)¦Pin (always on top)
Ana pencereye dön¦Back to main window
Altyazı gecikmesi¦Subtitle delay
{} / {}: ∓0.1 sn¦{} / {}: ∓0.1 s
{} / {}: ∓0.5 sn¦{} / {}: ∓0.5 s
{}: sıfırla · {}: aç / kapat¦{}: reset · {}: show / hide
{} sn¦{} s
Altyazı zaten hedef dilde görünüyor.¦The subtitle already appears to be in the target language.
Çevrilecek metin bulunamadı.¦No text to translate was found.
Çeviri modeli (NLLB-200) kurulu değil. Tercihler → Çeviri bölümünden indirin.¦The translation model (NLLB-200) is not installed. Download it in Preferences → Translation.
Çeviri modeli hazırlanıyor…¦Preparing the translation model…
Çeviri başladı ({})…¦Translation started ({})…
Çevriliyor… {}¦Translating… {}
Altyazı dosyası yazılıyor…¦Writing the subtitle file…
Tamamlandı.¦Done.
"""
