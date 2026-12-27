# İstehsal qaydaları — APPROVED (istifadəçi, 2026-12-27)

## Seriya uzunluğu
- Hər seriya **50 saniyədir: 48 san hekayə + 2 san standart outro**. Əvvəlki ~80 san uzunluğunu əvəz edir.
- Final zarafat 48 saniyənin içində tamamlanır; outro-da yeni hekayə məlumatı yoxdur (PROPOSED).
- Outro bütün seriyalarda eynidir: bir dəfə hazırlanır, montajda FFmpeg ilə əlavə olunur, hər seriya üçün kredit xərcləmir (APPROVED, D-58). Görünüşü və səsi hələ **PENDING**.

## Video generasiyası
- Yalnız Higgsfield, **MCP vasitəsilə**; generasiyanı Claude başladır.
- Ayrıca ödənişli API istifadə edilmir.
- **Əsas model: Muse Video 2.0, 720p, 16:9** (istifadəçi, 2026-12-27, D-55). Bir klip 4–30 san, 1 kredit/san.
- **Ehtiyat model: Seedance 2.6 Flash, 720p**, 1,5 kredit/san. Testdə türkcə danışdığı üçün Azərbaycan dilində replikalı kadrda istifadə edilmir, yalnız səssiz kadrlar üçün. Ehtiyata keçid də ayrıca təsdiqlədir.
- **Keyfiyyət etalonu:** `golden-reference.md`, GR-01. Hər yeni klip onunla tutuşdurulur.
- Hər generasiyadan **əvvəl**: model, keyfiyyət, müddət və kredit qiyməti göstərilir. İstifadəçi təsdiq etmədən generasiya başlamır.
- Hər generasiyadan **sonra**: faktiki kredit və qalıq bildirilir, nəticə Production Learning Log-a yazılır.
- Uğursuz və ya qeyri-müəyyən generasiya avtomatik təkrarlanmır.

## Sabitlik və ifa qaydaları (istifadəçi, 2026-12-27, D-58)
- Bütün səhnələrdə personajların görünüşü, geyimləri, səsləri, qaraj, avtomobil, rekvizitlər və işıqlandırma sabit qalır.
- Prioritet: təbii Bakı tələffüzü, çevik danışıq tempi, düzgün dodaq sinxronizasiyası.
- Komediya mimikaları və reaksiyalar təbii, lakin ifadəlidir.
- Kadrda bir nəfər danışırsa, digərlərinin ağzı hərəkət etmir. Alınmasa, replika kadrarxası səslə verilir.
- Epizod müştərisinin təsdiqlənmiş ilk klipindəki üzü və səsi həmin epizodun sonrakı kadrları üçün sabit referansdır. Bu, müştərini daimi personaj etmir.
- Hər klip 9:16 Adaptive Crop ilə yoxlanılır: personaj, rekvizit və əsas hərəkət kəsilməməlidir.
- Golden Reference klipi yenidən generasiya edilmir.
- Standart 2 saniyəlik outro ayrıca hazırlanır, təsdiqdən sonra bütün seriyalarda təkrar istifadə olunur. İstehsalı ayrıca təsdiqlədir.

## Kredit planı (D-57, D-59; rəqəmlər `config/credits.yaml`-da)
- Seriya: 56 kredit (ən qısa klip 4 saniyə olduğu üçün 48-dən çoxdur) + təkrarlar üçün 14 = 70. 130% qaydası ilə ən çoxu 72.
- Ay (32 seriya): 1792 + təkrarlar 448 + outro 12 (bir dəfəlik) = 2252 kredit. Paket 3000 kredit/aydır, ehtiyat 748.
- Təkrar payı 25% ilkin təxmindir, ilk tam seriyadan sonra dəqiqləşir. Plan təkrar üçün icazə vermir: hər təkrar ayrıca təsdiqlənir.

## Qorunan sistem
- Telegram idarəetməsi, Cost Controller, Credit Controller, approval və FFmpeg montaj sistemi olduğu kimi qalır.

## Açıq suallar
- Həftəlik uzun videonun uzunluğu: 8 × 48 san = 384 san (6 dəq 24 san), əvvəlki plan ~640 san idi. İstifadəçinin qərarı gözlənilir.
