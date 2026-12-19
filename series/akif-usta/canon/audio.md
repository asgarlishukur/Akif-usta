# Səs və musiqi — APPROVED

## Dialoq
- Danışıq Bakı dili, ədəbi deyil; emosional nidalar. Seymur Neftçala ləhcəsi, sakit.
- Təsdiqlənmiş video yanaşması (2026-12-17): dialoq kadrlarında modelin öz səsi və aktyorluğu saxlanılır; ayrıca lip-sync keçidi edilmir (canlılığı öldürür).
  Sonra səs tembri ElevenLabs speech-to-speech ilə Akif/Seymur səsinə çevrilə bilər.
- ElevenLabs: yalnız `eleven_v3` modeli (istifadəçi multilingual_v2-ni rədd edib); "Creative" (stability 0) süni səslənir, stability ~0.5.

## Musiqi
- Situasiya fon musiqisi (tema mahnısı deyil), bütün video boyu, danışıqdan ~6-13 dB aşağı, boşluqlarda qalxır; səhnə dönüşlərində swell.
- Üslub: saz/ud/akkordeon tonlu qısa əhval-ruhiyyə kuları (söhbət, əsəbi, pıçıltı/plan, xoşbəxt, ürəyəyatan), 2 san crossfade.
- Miks: səslər loudnorm -16 LUFS; musiqi -3 dB + sidechaincompress (threshold 0.05, ratio 3); səssiz kadrlarda brown-noise room tone.

## Səs referansları və düzəlişlər (2026-12-19, D-34, D-36)
- Səs referansları (istifadəçi, 2026-12-19): `AKIF_VOICE` (Akif Usta) və `SEYMUR_VOICE` (Seymur), əvvəlcədən hazırlanmış Azərbaycan dilində MP3, Higgsfield Muse Video 2.0 testində manual yüklənib. APPROVED, amma fayllar private storage-də yoxlanana qədər mövcud sayılmır. Şupçelnik, Aleksandr: PENDING.
- Səhnənin səsi pis olsa bütün səhnə yenidən yaradılmır: yalnız həmin replika dəyişdirilir, video və digər səslər saxlanılır (PROJECT_SPEC §21).

## Multitrack və sinxron (D-44, R-220…R-224; istifadəçi 2026-12-19)
- Məntiqi track-lar: AKIF_VOICE, SEYMUR_VOICE, ALEXANDER_VOICE, CUSTOMER_01, CUSTOMER_02, OTHER_CHARACTERS, ROOM_TONE, AMBIENCE, SFX, MUSIC, ORIGINAL_MIX.
- Generasiyadan gələn bir qarışıq səs `MIXED_AUDIO` kimi qeyd olunur; ayrıca personaj track-ı varmış kimi göstərilmir.
- Müddət sinxronu ≠ zaman xətti sinxronu ≠ vizual fonem-ağız sinxronu. Vizual lip-sync yoxlanmayıbsa: insan baxışı lazımdır.
- Bütün Azərbaycan dialoqu təbii Azərbaycan tələffüzü ilə; türk tələffüzü, robotik ifa yoxdur.
