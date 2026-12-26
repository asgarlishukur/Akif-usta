# İstehsal qaydaları — APPROVED (istifadəçi, 2026-12-27)

## Seriya uzunluğu
- Hər seriya **50 saniyədir: 48 san hekayə + 2 san standart outro**. Əvvəlki ~80 san uzunluğunu əvəz edir.
- Final zarafat 48 saniyənin içində tamamlanır; outro-da yeni hekayə məlumatı yoxdur (PROPOSED).
- Outro bütün seriyalarda eynidir: bir dəfə hazırlanır, montajda FFmpeg ilə əlavə olunur, hər seriya üçün kredit xərcləmir (PROPOSED). Görünüşü və səsi hələ **PENDING**.

## Video generasiyası
- Yalnız Higgsfield, **MCP vasitəsilə**; generasiyanı Claude başladır.
- Ayrıca ödənişli API istifadə edilmir.
- Hər generasiyadan **əvvəl**: model, keyfiyyət, müddət və kredit qiyməti göstərilir. İstifadəçi təsdiq etmədən generasiya başlamır.
- Hər generasiyadan **sonra**: faktiki kredit və qalıq bildirilir, nəticə Production Learning Log-a yazılır.
- Uğursuz və ya qeyri-müəyyən generasiya avtomatik təkrarlanmır.

## Qorunan sistem
- Telegram idarəetməsi, Cost Controller, Credit Controller, approval və FFmpeg montaj sistemi olduğu kimi qalır.

## Açıq suallar
- Həftəlik uzun videonun uzunluğu: 8 × 48 san = 384 san (6 dəq 24 san), əvvəlki plan ~640 san idi. İstifadəçinin qərarı gözlənilir.
