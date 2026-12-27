# İstehsal qaydaları — APPROVED (istifadəçi, 2026-12-27)

## Seriya uzunluğu
- Hər seriya **50 saniyədir: 48 san hekayə + 2 san standart outro**. Əvvəlki ~80 san uzunluğunu əvəz edir.
- Final zarafat 48 saniyənin içində tamamlanır; outro-da yeni hekayə məlumatı yoxdur (PROPOSED).
- Outro bütün seriyalarda eynidir: bir dəfə hazırlanır, montajda FFmpeg ilə əlavə olunur, hər seriya üçün kredit xərcləmir (PROPOSED). Görünüşü və səsi hələ **PENDING**.

## Video generasiyası
- Yalnız Higgsfield, **MCP vasitəsilə**; generasiyanı Claude başladır.
- Ayrıca ödənişli API istifadə edilmir.
- **Əsas model: Muse Video 2.0, 720p, 16:9** (istifadəçi, 2026-12-27, D-55). Bir klip 4–30 san, 1 kredit/san.
- **Ehtiyat model: Seedance 2.6 Flash, 720p**, 1,5 kredit/san. Testdə türkcə danışdığı üçün Azərbaycan dilində replikalı kadrda istifadə edilmir, yalnız səssiz kadrlar üçün. Ehtiyata keçid də ayrıca təsdiqlədir.
- **Keyfiyyət etalonu:** `golden-reference.md`, GR-01. Hər yeni klip onunla tutuşdurulur.
- Hər generasiyadan **əvvəl**: model, keyfiyyət, müddət və kredit qiyməti göstərilir. İstifadəçi təsdiq etmədən generasiya başlamır.
- Hər generasiyadan **sonra**: faktiki kredit və qalıq bildirilir, nəticə Production Learning Log-a yazılır.
- Uğursuz və ya qeyri-müəyyən generasiya avtomatik təkrarlanmır.

## Kredit planı (D-57; rəqəmlər `config/credits.yaml`-da)
- Seriya: plan 56 kredit, 130% qaydası ilə ən çoxu 72.
- Ay (32 seriya): plan 1792 kredit, bütün seriyalar ehtiyatı işlətsə təxminən 2330. Paket 3000 kredit/aydır.
- Plan 48 saniyədən çoxdur, çünki ən qısa klip 4 saniyədir və montajda kəsilir.

## Qorunan sistem
- Telegram idarəetməsi, Cost Controller, Credit Controller, approval və FFmpeg montaj sistemi olduğu kimi qalır.

## Açıq suallar
- Həftəlik uzun videonun uzunluğu: 8 × 48 san = 384 san (6 dəq 24 san), əvvəlki plan ~640 san idi. İstifadəçinin qərarı gözlənilir.
