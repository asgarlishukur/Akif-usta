# Vizual üslub və rejissorluq — APPROVED

## Görünüş (Stil v2 + LOOK, 2026-12-17; istifadəçi: "əla alındı")
- Dünya **real görünür**: neytral/soyuq buludlu gün işığı, dayaz dərinlik (shallow DOF), fon güclü bulanıq. Sarı-narıncı sepiya, "köhnə", "qocamoca" ton YOX.
- Personajlar sadə: baş ~1.3x, **normal yetkin bədən** (kukla kimi qısa ayaq yox), hamar dəri, tək rəngli geyim, 2-3 ləkə, kadrda 1-2 rekvizit.
- Dükan dolu və yaşanmış görünür, amma bulanıq; heç vaxt boş və ya rəsm kimi deyil.
- Üzlər həddən artıq real olmamalıdır (Flow testi 1-də çox real alındı).

## Rejissorluq (istifadəçinin öz qaydası + Addendum V2)
- Səbəb → cavab → reaksiya. Hər kəsimin səbəbi var. Two-shot-lar, reaction və insert kadrlar. Planlar ≤ 8 san.
- 180° qaydası, shot-reverse-shot, eyeline match, match on action, J/L-cut, komediya pauzaları (PROJECT_SPEC R-42).
- Yavaş push-in yaxşıdır; lazımsız zoom, süni silkələnmə, səbəbsiz keçid yoxdur.
- Referans Short analizi: ~13 kadr / 48 san (orta ~3.7 san), çöldə, 2-3 personaj eyni kadrda, çay stəkanı rekvizit, yandırılmış subtitr (açar sözlər sarı).

## Prompt qaydaları (testlərdən, pozulmaz)
- **Bir klipdə bir danışan.** Danışanı ekrandakı mövqe və görünüşlə təsvir et, əlavə et: "the others keep their mouths closed and only listen". Başlanğıc kadrda dinləyənlər mümkünsə yan/arxa.
- **Personaj adları video promptuna yazılmır** (model adı ekrana yazı kimi çıxarır), təsvir istifadə olunur.
- Əsas subyektlər mərkəzi safe-area-da (9:16 Adaptive Crop üçün).
- Kadrda olan hər personaj/avtomobil üçün yalnız APPROVED referanslar.
- ChatGPT-də ardıcıl çoxlu edit görüntünü qarışdırır: yaxşı şəkli stil referansı kimi götürüb yeni çatda yenidən yarat.
- Lokasiya plitələri: dərin fokus, insansız.

## İkili format kompozisiyası (D-41, R-205, R-215; istifadəçi 2026-12-19)
- Master 16:9, Shorts 9:16 həmin master-dən Adaptive Crop ilə. Ayrıca portrait generasiyası yoxdur.
- Hər Higgsfield promptunda: əsas subyekt(lər) kadrın mərkəzi üçdə birinə yaxın; iki əsas personaj kadrın əks kənarlarına qoyulmur (portrait crop-da ən azı danışan + reaksiya bir-birinə yaxın); headroom saxlanılır; vacib əl, əşya və fiziki komediya mərkəzə yaxın; kənarlarda kritik detal yoxdur.
- 9:16 Higgsfield testi yalnız aktyorluq, stil, işıq və səs referansıdır.
