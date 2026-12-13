PUNKT-MESSUNG + EIGENES LIVE-ZEITDIAGRAMM
=========================================

Bu paket var olan Druckpunkt_Live_3_Hoehen_Zeitkurven sürümünün ÜZERİNE kurulur.
Önceki çalışan Druckpunkt-API (s18_web_einfach.py içinde) gereklidir.
Alt taraftaki "LIVE-DIAGNOSTIK" grafiğinin sayısal hesabı / gösterimi değiştirilmez.
Euler + CG, sınır koşulları ve simülasyon formülleri aynen kalır.

YENİ ÖZELLİK
------------
Druckverteilung (Seite 2) ve Druckverlauf (Seite 6) sayfalarının
"Strömungswerte an einem bestimmten Punkt" alanına,
seçilen x,y noktasına özel yeni bir canlı grafik eklenmiştir.
Üç renkli çizgi h=0,5/1,0/1,5 için aynı zamanı gösterir.

Yeni grafik seçimleri:
 - Druck p/(rho*U_ref^2)
 - korrigierte x-Geschwindigkeit u/U_ref
 - korrigierte y-Geschwindigkeit v/U_ref
 - Geschwindigkeitsbetrag / U_ref
 - Wirbelstärke * L_ref/U_ref
 - vorläufige Geschwindigkeiten F/U_ref, G/U_ref (ilk adım sonrası)
 - lokale Divergenz vor CG / nach Korrektur

Rückströmungslänge und Rückströmungsfläche sind keine Punktgrößen:
bunlar alt LIVE-DIAGNOSTIK bölümünde zaten mevcut ve orada kalır.

KURULUM (Windows)
-----------------
1. Sunucu penceresini kapat.
2. İndirdiğin ZIP'i GitHub projenin ANA klasörüne aç.
   'webseite' klasörünün içindeki iki dosya da kendi yerine konmalıdır.
   Aşağıdaki dosyaların üzerine yazılacak:
      s25_druckpunkt.py
      webseite/einzelseite.html
      webseite/steuerung.js
   Yeni dosyalar:
      PATCH_Punktgrafik_s18.py
      Punktgrafik_einbauen.bat
      README_KURULUM.txt
3. Ana klasörde "Punktgrafik_einbauen.bat" dosyasına çift tıkla.
   Önceki günkü 'py' hatası tekrarlanmasın diye önce 'python'
   ve sanal ortam aranır. Komut satırında "FERTIG" görünmeli.
   Alternatif: python PATCH_Punktgrafik_s18.py
4. START_WEBSIMULATION.bat ile programı yeniden başlat.
5. Chrome/Edge sayfada Ctrl+F5 (Almanca klavyede Strg+F5) yap.
6. Seite 2 veya 6: x,y yaz, "Messwerte am Punkt anzeigen" tıkla.
   Yeni nokta grafiğinde ölçüm türünü seç ve simülasyonu başlat.

NOTLAR
------
 - Nokta değişince ÜSTTEKİ noktasal zaman eğrisi yeni noktadan başlar.
   Alttaki küresel LIVE-DIAGNOSTIK zaman serisi KESİLMEZ.
 - Eski alttaki "Druck am gewählten Punkt" seçeneği de çalışmaya devam eder.
 - Gitterzentrum gösterilir: x,y girişine EN YAKIN hücre kullanılır.
 - Engel/hindernis içinde basınç/hız/ω için 0 uydurulmaz, boş kalır.
 - F/G, t=0 anında (Euler adımı olmadan) henüz ölçülemez.
 - Basınç değerleri CG ile zaten hesaplanmıştır; ek CG çözümü çalışmaz.
 - Kurulum orijinal s18_web_einfach.py dosyasını silmez: yalnızca
   var olan iki point history satırını genişletir ve önce otomatik
   s18_web_einfach.py.bak_punktgrafik yedeğini oluşturur.
 - Kurulum ikinci kez çalıştırılırsa yama tekrar uygulanmaz.
 - "FEHLER" görülürse pencereyi kapatmadan hatanın resmini gönder.

KONTROLLER
----------
 Python ve JavaScript sözdizimi kontrol edildi.
 Nokta ölçümü, engel hücresi, normlama ve kurulum yamasının
 idempotent çalışması sahte MAC ağı üzerinde test edildi.
 Tüm gerçek CFD simülasyonu bu ortamda baştan sona çalıştırılmadı.
