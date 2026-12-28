# Səs və musiqi — APPROVED

## Dialoq
- Danışıq Bakı dili, ədəbi deyil; emosional nidalar. Seymur Neftçala ləhcəsi, sakit.
- Təsdiqlənmiş video yanaşması (2026-12-17): dialoq kadrlarında modelin öz səsi və aktyorluğu saxlanılır; ayrıca lip-sync keçidi edilmir (canlılığı öldürür).
  Sonra səs tembri ElevenLabs speech-to-speech ilə Akif/Seymur səsinə çevrilə bilər.
- ElevenLabs: 2026-12-28-dən daimi səslər `eleven_v4` ilə yaradılır (aşağıdakı bölmə); əvvəlki `eleven_v3` qaydasını əvəz edir. multilingual_v2 rədd edilib; "Creative" (stability 0) süni səslənir, stability ~0.5.

## Musiqi
- Situasiya fon musiqisi (tema mahnısı deyil), bütün video boyu, danışıqdan ~6-13 dB aşağı, boşluqlarda qalxır; səhnə dönüşlərində swell.
- Üslub: saz/ud/akkordeon tonlu qısa əhval-ruhiyyə kuları (söhbət, əsəbi, pıçıltı/plan, xoşbəxt, ürəyəyatan), 2 san crossfade.
- Miks: səslər loudnorm -16 LUFS; musiqi -3 dB + sidechaincompress (threshold 0.05, ratio 3); səssiz kadrlarda brown-noise room tone.

## Daimi səslər (istifadəçi təsdiqi 2026-12-28, D-61) — APPROVED
- **Akif:** ElevenLabs səsi "Barış": yaşlı, mehriban, bir az istehzalı dayı səsi; `eleven_v4`, stability 0.5, montajda temp x1.12.
- **Seymur:** ElevenLabs səsi "Tural": yüngül, maraqlı, sadəlövh; `eleven_v4`, stability 0.5, temp dəyişmir.
- Hər ikisi: danışıq axıcı və iti, mətndə "..." yoxdur; aşağı tezliklər kəsilir, səs səviyyəsi bərabərləşdirilir.
- Əvvəlki səslər ("Akif Usta" və Seymurun klonlanmış səsi) rədd edilib: qalın, yavaş, axıcı deyil. Köhnə Higgsfield səs referansları (AKIF_VOICE, SEYMUR_VOICE) yeni videolarda istifadə olunmur.
- Səs ID-ləri və etalon yazılar yalnız private yaddaşdadır.
- [TEST] Hazır dialoq yazısı videoya audio referans kimi verilir, dodaqlar ona uyğunlaşdırılır; nəticə hələ yoxlanmayıb.

## Səs referansları və düzəlişlər (2026-12-19, D-34, D-36)
- Akif və Seymurun səs referansı **APPROVED** (yuxarıdakı bölmə). Şupçelnik və Aleksandrın səs referansı **PENDING**.
- Səhnənin səsi pis olsa bütün səhnə yenidən yaradılmır: yalnız həmin replika dəyişdirilir, video və digər səslər saxlanılır (PROJECT_SPEC §21).
