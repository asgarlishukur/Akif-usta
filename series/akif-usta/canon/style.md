# Vizual üslub və rejissorluq — APPROVED

## Görünüş (Stil v2 + LOOK, 2026-12-17; istifadəçi: "əla alındı")
- Dünya **real görünür**: neytral/soyuq buludlu gün işığı, dayaz dərinlik (shallow DOF), fon güclü bulanıq. Sarı-narıncı sepiya, "köhnə", "qocamoca" ton YOX.
- Personajlar sadə: baş ~1.3x, **normal yetkin bədən** (kukla kimi qısa ayaq yox), hamar dəri, tək rəngli geyim, 2-3 ləkə, kadrda 1-2 rekvizit.
- Dükan dolu və yaşanmış görünür, amma bulanıq; heç vaxt boş və ya rəsm kimi deyil.
- Üzlər həddən artıq real olmamalıdır (Flow testi 1-də çox real alındı).

## Rejissorluq (istifadəçinin öz qaydası + Addendum V2)
- Səbəb → cavab → reaksiya. Hər kəsimin səbəbi var. Two-shot-lar, reaction və insert kadrlar. Planlar ≤ 8 san.
- 180° qaydası, shot-reverse-shot, eyeline match, match on action, J/L-cut, komediya pauzaları (PROJECT_SPEC R-42).
- Lazımsız zoom, süni silkələnmə, səbəbsiz keçid yoxdur.

### Kamera və aktyorluq standartı — APPROVED (istifadəçi, 2026-12-28, D-70; bütün seriyalar üçün)
- Canlandırılmış şəkil yox, həqiqi film səhnəsi. Kamera fiziki olaraq üçölçülü məkanda hərəkət edir: yaxınlaşma, uzaqlaşma, lateral tracking, rakurs və perspektiv dəyişir, ön və arxa plan arasında parallax hiss olunur. Rəqəmsal zoom kamera hərəkəti sayılmır.
- Kamera nə statik qalır, nə də sürətlə uçur. Hərəkət replika, baxış və ya reaksiya ilə motivasiyalıdır və personajdan personaja axıcı keçir. Bütün texnikalar bir səhnəyə yığılmır.
- Akifin üzü səhnənin əsas dəyəridir: hər səhnəsində aydın yaxın plan olur, gözləri, yanaqları və bığaltı təbəssümü görünür. Daim uzaqdan, yandan və ya başı aşağı göstərilmir.
- Outroda kameraya baxmaq olar. Outronun kamerası istisnadır (D-72): dialoq zamanı demək olar sabit, sonda pişiyə yavaş yaxınlaşma. Başqa səhnələrdə D-70 qalır.
- Səslər canlıdır: nəfəs, pauza, reaksiya. Mətn oxuyur kimi danışmaq, lazımsız musiqi, əlavə səs və fon danışığı yoxdur.
- **Təbii aktyorluq (istifadəçi, 2026-12-28, D-71):** kiçik, səmimi reaksiyalar, rahat üzlər; şişirdilmiş animasiya hərəkəti yoxdur. Prompt xırda mimika və saniyəlik hərəkət göstərişləri ilə yüklənmir: vəziyyət və personajın istəyi yazılır.
- Yekun montajda klipin öz səsi yox, təsdiqlənmiş orijinal səs yazısı qalır, dodaqlar ona uyğunlaşdırılır.
- Səhnədə sonra lazım olan hər personaj və əşya ilk kadrdan görünür.
- Köhnə kamera sözləri (tripod, static / locked camera, "camera does not move", "no orbit") promptda işlənmir: `references.py` belə səhnəni dayandırır və standartı hər prompta özü əlavə edir (`../references.yaml`, `direction`).
- Hər generasiya ayrı-ayrı meyarlarla qiymətləndirilir; uğursuz nəticə avtomatik təsdiqlənmir və təsdiqsiz təkrarlanmır.
- Referans Short analizi: ~13 kadr / 48 san (orta ~3.7 san), çöldə, 2-3 personaj eyni kadrda, çay stəkanı rekvizit, yandırılmış subtitr (açar sözlər sarı).

## Prompt qaydaları (testlərdən, pozulmaz)
- **Bir klipdə bir danışan.** Danışanı ekrandakı mövqe və görünüşlə təsvir et, əlavə et: "the others keep their mouths closed and only listen". Başlanğıc kadrda dinləyənlər mümkünsə yan/arxa.
- **Personaj adları video promptuna yazılmır** (model adı ekrana yazı kimi çıxarır), təsvir istifadə olunur.
- Əsas subyektlər mərkəzi safe-area-da (9:16 Adaptive Crop üçün).
- Kadrda olan hər personaj/avtomobil üçün yalnız APPROVED referanslar.
- ChatGPT-də ardıcıl çoxlu edit görüntünü qarışdırır: yaxşı şəkli stil referansı kimi götürüb yeni çatda yenidən yarat.
- Lokasiya plitələri: dərin fokus, insansız.
