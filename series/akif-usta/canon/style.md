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
- Canlandırılmış şəkil yox, həqiqi film səhnəsi. Kamera hərəkət edəndə fiziki olaraq üçölçülü məkanda hərəkət edir: yaxınlaşma, uzaqlaşma, lateral tracking, rakurs və perspektiv dəyişir, ön və arxa plan arasında parallax hiss olunur. Rəqəmsal zoom kamera hərəkəti sayılmır.
- **Kamera hərəkəti məcburi deyil (istifadəçi, 2026-12-30, D-89):** "Bəzən sabit kamera komediya üçün daha effektivdir." Hərəkət də, sabitlik də səbəblidir (replika, baxış, reaksiya, zarafatın vaxtı). Sabit kamerada insanlar nəfəs alır, baxır, tərpənir. Kamera uçmur, bütün texnikalar bir səhnəyə yığılmır.
- **Bir generasiya = mümkün qədər bir fasiləsiz plan (D-89)**, kəsiklər montajda edilir.
- Akifin üzü səhnənin əsas dəyəridir: hər səhnəsində aydın yaxın plan olur, gözləri, yanaqları və bığaltı təbəssümü görünür. Daim uzaqdan, yandan və ya başı aşağı göstərilmir.
- Outroda kameraya baxmaq olar. Outronun kamerası istisnadır (D-72): dialoq zamanı demək olar sabit, sonda pişiyə yavaş yaxınlaşma. Başqa səhnələrdə D-70 və D-89 işləyir.
- Səslər canlıdır: nəfəs, pauza, reaksiya. Mətn oxuyur kimi danışmaq, lazımsız musiqi, əlavə səs və fon danışığı yoxdur.
- **Təbii aktyorluq (istifadəçi, 2026-12-28, D-71):** kiçik, səmimi reaksiyalar, rahat üzlər; şişirdilmiş animasiya hərəkəti yoxdur. Prompt xırda mimika və saniyəlik hərəkət göstərişləri ilə yüklənmir: vəziyyət və personajın istəyi yazılır.
- Yekun montajda klipin öz səsi yox, təsdiqlənmiş orijinal səs yazısı qalır, dodaqlar ona uyğunlaşdırılır.
- Səhnədə sonra lazım olan hər personaj və əşya ilk kadrdan görünür.
- Köhnə kamera sözləri (tripod, static / locked camera, "camera does not move", "no orbit") promptda işlənmir: `references.py` belə səhnəni dayandırır və standartı hər prompta özü əlavə edir (`../references.yaml`, `direction`). Sabit kamera kartda `move: fixed` və səbəblə yazılır, promptdakı sözləri kod seçir (D-89).
- Hər generasiya ayrı-ayrı meyarlarla qiymətləndirilir; uğursuz nəticə avtomatik təsdiqlənmir və təsdiqsiz təkrarlanmır.
- Referans Short analizi: ~13 kadr / 48 san (orta ~3.7 san), çöldə, 2-3 personaj eyni kadrda, çay stəkanı rekvizit, yandırılmış subtitr (açar sözlər sarı).

### Generasiya qaydaları və keyfiyyət yoxlaması (QUALITY CONTROL) — APPROVED, STRICT (istifadəçi, 2026-12-29, D-74; bütün seriyalar üçün)
Wan 2.7 outro klipi rədd edildi: dodaqlar səslə düz gəlmirdi, hərəkət süni və sürüşkən, kamera qeyri-təbii idi, 180 kadrdan 64-ü süni interpolasiya edilmişdi, model istifadəçinin ayrıca təsdiqi olmadan dəyişdirilmişdi.
1. Wan 2.7 istifadə edilmir.
2. Model yalnız istifadəçinin **ayrıca** təsdiqi ilə dəyişir. "Uyğun modeli seç", büdcə və ya keyfiyyət tələbi təsdiq sayılmır. Yeganə icazəli model `../references.yaml` → `model`; `references.py` başqasını bloklayır.
3. Uğursuz generasiya süni kadr interpolasiyası ilə düzəldilmir.
4. Təsdiqlənmiş açılış kadrı (outroda OUTRO_MASTER_START_FRAME) dəyişdirilmir: nə bulanıqlıq, nə rötuş. Dəyişiklik lazımdırsa, əvvəl soruşulur.
5. Akifin orijinal şirin siması və ifadəsi qorunur (D-73).
6. Düzgün Azərbaycan danışığı və düzgün lip-sync məcburidir.
7. Hərəkət modelin öz generasiyasında təbii və axıcı olmalıdır.
8. Təsdiqlənmiş ssenari, dialoq və kamera məntiqi dəyişdirilmir.
9. Native 720p, düzgün lip-sync və təbii animasiya süni görünən 1080p-dən üstündür.

10. Danışmayan personajlar da canlıdır: yüngül nəfəs, göz qırpma, baxış, xırda təbii reaksiya. "Donmuş, canlandırılmış şəkil" görüntüsü olmur (D-75).
11. Kamera yaxınlaşması rəvan, nəzarətli dolly-in-dir, kəskin zoom deyil (D-75).
12. Hər iki personaj 9:16 kadrına rahat sığır, üz və baş kəsilmir (D-75). Bu, açılış kadrı hazırlananda yoxlanılır.
13. Düzəldilən səhnənin əvvəlki klipi video referans kimi verilmir: model onu kamera və kadrı ilə birlikdə olduğu kimi təkrarlayır (outro v8 sınağı).

**Hər klip istifadəçiyə göstərilməzdən əvvəl yoxlanılır** (biri keçmirsə, klip "hazır" adlandırılmır, qüsur açıq yazılır, təkrar üçün icazə istənir):
- Model təsdiqlənmiş modeldir, göndərilən parametrlər təsdiqlənənlərlə eynidir.
- Birinci kadr təsdiqlənmiş açılış kadrı ilə yan-yana müqayisə olunub.
- Akifin üzü MASTER ilə başda, ortada və sonda müqayisə olunub.
- Lip-sync hər replikada kadr-kadr səslə tutuşdurulub (ağız səslə açılır, samitlərdə bağlanır, səs bitəndə dayanır). Bir neçə dayanmış kadra baxmaq yoxlama sayılmır.
- Kamera və bədən hərəkəti hər kadrda ölçülüb: sıçrayış, sürüşmə, təkrarlanan və ya əlavə edilmiş kadr yoxdur.
- Tələffüz və lip-sync üzrə son qərarı istifadəçi verir.

## Prompt qaydaları (testlərdən, pozulmaz)
- **Bir klipdə bir danışan** (istisna yalnız ssenari ilə birlikdə istifadəçinin icazəsi ilə, seriya üzrə). Danışanı ekrandakı mövqe və görünüşlə təsvir et, əlavə et: "the others keep their mouths closed and only listen". Başlanğıc kadrda dinləyənlər mümkünsə yan/arxa.
- **Personaj adları video promptuna yazılmır** (model adı ekrana yazı kimi çıxarır), təsvir istifadə olunur.
- Əsas subyektlər mərkəzi safe-area-da (9:16 Adaptive Crop üçün).
- Kadrda olan hər personaj/avtomobil üçün yalnız APPROVED referanslar.
- ChatGPT-də ardıcıl çoxlu edit görüntünü qarışdırır: yaxşı şəkli stil referansı kimi götürüb yeni çatda yenidən yarat.
- Lokasiya plitələri: dərin fokus, insansız.

## İkili format kompozisiyası (D-41, R-205, R-215; istifadəçi 2026-12-19) — RETIRED

**Artıq tətbiq olunmur:** 2026-12-29-dan format yalnız 16:9-dur (D-84). Tarix üçün saxlanılır.
- Master 16:9, Shorts 9:16 həmin master-dən Adaptive Crop ilə. Ayrıca portrait generasiyası yoxdur.
- Hər Higgsfield promptunda: əsas subyekt(lər) kadrın mərkəzi üçdə birinə yaxın; iki əsas personaj kadrın əks kənarlarına qoyulmur (portrait crop-da ən azı danışan + reaksiya bir-birinə yaxın); headroom saxlanılır; vacib əl, əşya və fiziki komediya mərkəzə yaxın; kənarlarda kritik detal yoxdur.
- 9:16 Higgsfield testi yalnız aktyorluq, stil, işıq və səs referansıdır.
