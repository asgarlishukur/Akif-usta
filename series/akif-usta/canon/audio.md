# Səs və musiqi — APPROVED

## Dialoq
- Danışıq Bakı dili, ədəbi deyil; emosional nidalar. Seymur Neftçala ləhcəsi, sakit.
- Təsdiqlənmiş video yanaşması (2026-12-17): dialoq kadrlarında modelin öz səsi və aktyorluğu saxlanılır; ayrıca lip-sync keçidi edilmir (canlılığı öldürür).
  ElevenLabs ilə tembr çevirmə addımı 2026-12-27-dən istifadə olunmur (ayrıca ödənişli API yoxdur, D-53); səs kimliyi Higgsfield-də səs referansı ilə verilir.
- ElevenLabs: yalnız `eleven_v3` modeli (istifadəçi multilingual_v2-ni rədd edib); "Creative" (stability 0) süni səslənir, stability ~0.5.

## Musiqi
- Situasiya fon musiqisi (tema mahnısı deyil), bütün video boyu, danışıqdan ~6-13 dB aşağı, boşluqlarda qalxır; səhnə dönüşlərində swell.
- Üslub: saz/ud/akkordeon tonlu qısa əhval-ruhiyyə kuları (söhbət, əsəbi, pıçıltı/plan, xoşbəxt, ürəyəyatan), 2 san crossfade.
- Miks: səslər loudnorm -16 LUFS; musiqi -3 dB + sidechaincompress (threshold 0.05, ratio 3); səssiz kadrlarda brown-noise room tone.

## Səs referansları və düzəlişlər (2026-12-19, D-34, D-36)
- Daimi personajların səs referansları **PENDING**: Higgsfield üçün təsdiqlənmiş audio referans kanonda yoxdur (Muse Video 2.0 testində 2 audio referans istifadə olunub, hansılar olduğu kanona yazılmayıb).
- Səhnənin səsi pis olsa bütün səhnə yenidən yaradılmır: yalnız həmin replika dəyişdirilir, video və digər səslər saxlanılır (PROJECT_SPEC §21).
