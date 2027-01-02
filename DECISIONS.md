# DECISIONS: AKİF USTA

Təsdiqlənmiş qərarlar. Yeni qərar köhnəsini əvəz edəndə köhnəsi silinmir, "əvəz olunub" qeydi alır.
Status: ✅ təsdiqlənib · 🟡 təklif, istifadəçi təsdiqi gözlənilir · ⛔ əvəz olunub

| ID | Tarix | Qərar | Status |
|---|---|---|---|
| D-01 | 2026-12-17 | Addendum V2 master spec-in ayrılmaz hissəsidir; ziddiyyətdə V2 üstündür. Sonrakı qərarlar V2-dən də üstündür. | ✅ |
| D-02 | 2026-12-17 | Layihə adı "Akif Usta Studio". | ⛔ D-03 ilə əvəz olunub |
| D-03 | 2026-12-18 | Layihə adı sadəcə **AKİF USTA**. Repo `akif-usta`. | ✅ |
| D-04 | 2026-12-18 | Tamamilə yeni Telegram bot, görünən adı **"Akif Usta"**. | ✅ |
| D-05 | 2026-12-18 | Büdcə: aylıq plan 250 AZN, sərt maksimum 300 AZN, Flow abunəliyi ~170 AZN sabit, aylıq dəyişən 80 AZN, həftəlik dəyişən 20 AZN, 80 saniyəlik hissə 2,50 AZN. Hamısı konfiqurasiya edilə bilər. | ✅ |
| D-06 | 2026-12-18 | 250 AZN-ə qədər mərhələ limitləri daxilində avtomatik; 250-300 AZN yalnız manual təsdiqlə; 300 AZN heç bir təsdiqlə keçilmir. Mərhələ üzrə 130% qaydası ayrıca qüvvədədir, limitdən **əvvəl** dayanılır. | ✅ |
| D-07 | 2026-12-18 | Adaptive Crop: 16:9 master-dən səhnəyə uyğun 9:16 / 4:5 / 10:9 / 16:9, təkrar AI generasiyası yoxdur. | ✅ |
| D-08 | 2026-12-18 | Cloudflare D1 qəbul edildi, şərtlə: transaction, atomic rezerv, concurrency və checkpoint testlərlə sübut edilməlidir. | ✅ |
| D-09 | 2026-12-18 | Repo private. | ⛔ D-25 ilə əvəz olunub |
| D-10 | 2026-12-18 | Video generasiyası **həmişə manual Google Flow**. Kart/API aktiv olsa belə istifadəçinin ayrıca qərarı olmadan ödənişli video API-yə keçilmir. | ⛔ D-30 ilə əvəz olunub |
| D-11 | 2026-12-18 | "Pulsuz" mərhələlər yalnız development və mock testlərə aiddir. Real API testlərinin xərci əvvəlcədən göstərilir. | ✅ |
| D-12 | 2026-12-18 | Ən vacib 3 prioritet: xərc nəzarəti; əlavə xərcsiz resume; insan çəkilişi kimi təbii və axıcı video. | ✅ |
| D-13 | 2026-12-18 | Flow planı: Google AI Ultra $100, 10 000 kredit/ay (~170 AZN; Azərbaycan qiyməti istifadəçi tərəfindən yoxlanılır). | ⛔ D-30 ilə əvəz olunub |
| D-14 | 2026-12-18 | Flow üçün ayrıca **Credit Controller**. AZN büdcəsi və kredit büdcəsi fərqli göstəricilərdir. | ✅ |
| D-15 | 2026-12-18 | Rəsmi kredit qiymətləri: Veo 3.1 Lite 720p = 5 kr/8 san (Ultra); Omni Flash 1.2 360p = 1 kr/san, 720p = 3 kr/san; 360p→1080p upscale (≤10 san) = 0. 4 həftə = 480 generasiya (320 + 50%). | ⛔ D-30 ilə əvəz olunub |
| D-16 | 2026-12-18 | İlkin keyfiyyət testi: Veo Lite 720p vs Omni 360p + 1080p upscale. Model seçimi kadr üzrə konfiqurasiya edilir (sadə → ucuz, dialoq/emosional → keyfiyyətli). | ⛔ D-30 ilə əvəz olunub (kadr üzrə model seçimi qaydası qüvvədə qalır) |
| D-17 | 2026-12-18 | Cost Controller, Credit Controller, checkpoint, idempotency, resume ilk development mərhələsindən arxitekturaya daxildir. | ✅ |
| D-18 | 2026-12-18 | Əsas keyfiyyət kriteriyaları: Adaptive Crop, personajların vizual sabitliyi, insan çəkilişinə bənzər axıcılıq. | ✅ |
| D-19 | 2026-12-18 | Production kodu Phase 0 planı və yekun sənədlər təsdiqlənənə qədər yazılmır. | ✅ |
| D-20 | 2026-12-17 | Stil v2: Akif (boz kepka, boz saqqal, çəhrayı-qırmızı iş dəsmalı, eynək/qələm/saat yoxdur), Seymur (buruq saç, böyük qulaqlar, göy kombinezon, ağ futbolka). Dükan dolu və canlı, fon bulanıq. | ✅ |
| D-21 | 2026-12-17 | Bir klipdə bir danışan; personaj adları video promptuna yazılmır. | ✅ (testlərdən) |
| D-22 | 2026-12-17 | Hər ödənişli generasiyadan sonra xərclənən məbləğ istifadəçiyə bildirilir. | ✅ |
| D-23 | 2026-12-15 | Nəşr: həftədə 6 Shorts + bazar günü uzun video (Shorts + bonus, 8+ dəq). V2-də 2 eksklüziv hissə əlavə olunub. | ✅ |
| D-24 | 2026-12-17 | YouTube AI disclosure (`containsSyntheticMedia`) gizlədilmir; `clear_ai_flag.py` köçürülmür. | ✅ (V2 §8-dən) |
| D-25 | 2026-12-18 | Repo `asgarlishukur/Akif-usta` **public** qalır: GitHub Actions standart runner-ləri limitsiz pulsuzdur. Şərtlər: açarlar yalnız GitHub/Worker Secrets-də; şəkil və videolar yalnız private R2-də; public loglara şəxsi məlumat, link və xərc detalı yazılmır (bunlar yalnız Telegram-a). | ✅ |
| D-26 | 2026-12-18 | Claude layihəni avtonom qurur: kod, DB, Cloudflare, bot, workflow-lar, testlər, xəta düzəlişi, commit/push, deploy, sənədlər. İstifadəçi yalnız hesab, API key, biznes qərarı və əlavə xərc təsdiqi verir. Pulsuz development üçün təsdiq istənmir. İdarəetmə interfeysi Telegram-dır. | ✅ |
| D-27 | 2026-12-18 | Git: Claude birbaşa `main`-ə push edir, hər push CI-dan (testlər) keçməlidir. CI qırmızıdırsa Claude dərhal düzəldir. | ✅ |
| D-28 | 2026-12-18 | Daxili açarlar (Runner HMAC, Telegram webhook secret) `CLOUDFLARE_API_TOKEN`-dən törədilir, istifadəçi ayrıca açar yaratmır. | ✅ |
| D-29 | 2026-12-18 | İstifadəçinin bütün yaradıcı məlumatları daimi kanondur: `series/akif-usta/canon/`. Claude onu avtonom yeniləyir, hər ssenari/promptdan əvvəl oxuyur, APPROVED kanonu icazəsiz dəyişmir. | ✅ |
| D-30 | 2026-12-19 | Video generasiyası **yalnız Higgsfield** ilə, istifadəçi tərəfindən manual, Claude-un hazırladığı paketlərlə. Google Flow bütün istehsal, qayda və planlardan çıxarılıb. Kreditlər üçün Credit Controller (D-14) Higgsfield kreditlərinə aiddir. Büdcə (D-05, D-06) və təsdiq qaydaları dəyişmir. | ✅ |
| D-31 | 2026-12-19 | Rejissor bilik bazası (Director Knowledge V2.2, MIT "cinematic-director" skill-indən uyğunlaşdırılıb) təsdiqləndi: motivasiyalı kamera azadlığı, hər epizod fərqli görünür, 14 komediya mexanizmi, retention, əvvəl post-prodaksiya sonra pullu düzəliş, Production Learning Log. Fayl private project files-dadır, repo-da deyil. | ✅ |
| D-32 | 2026-12-19 | Ssenarist bilik bazası (Screenwriter Knowledge V2, MIT "screenwriting-skills" paketindən uyğunlaşdırılıb) APPROVED: bütün metodlar yaradıcı alətdir, məcburi qayda deyil. Personajlar inkişaf edə bilər (Seymur peşəkarlaşır, səmimiyyətini itirmir; Akif həmişə qalib gəlmir; Akif Seymurun atasını yalnız hörmət və məhəbbətlə xatırlaya bilər, heç vaxt alçaltmaq/manipulyasiya üçün yox; Şupçelnik müstəqil personajdır). Yeni bioqrafik məlumat və nümunə təkliflər kanona yalnız istifadəçinin təsdiqi ilə girir. Production Learning Log 4 reyestr saxlayır (Episode, Joke, Character Development History, Idea Bank). 10 meyarlı redaksiya qiyməti janra görə tətbiq edilir, uyğun olmayan meyar N/A. | ✅ |
| D-33 | 2026-12-19 | Son 2 epizodun əsas komediya mexanizmini və əsas kamera fəndini təkrarlamamaq qaydası **GUIDELINE**-dır (Director Knowledge B3, C1): məqsəd təsadüfi təkrarın qarşısını almaqdır; qəsdən təkrar (callback, çoxhissəli hekayə) icazəlidir. | ✅ |
| P-01 | 2026-12-18 | Control Worker TypeScript-də (Telegram webhook, Gateway, Cost/Credit Controller, D1-in yeganə yazıçısı); Job Runner Python-da (Actions). | ✅ texniki qərar (D-26) |
| P-02 | 2026-12-18 | R2-də ayrıca `akif-usta` bucket (əsas kanalın bucket-indən ayrı). | ✅ texniki default (D-26), istifadəçi dəyişə bilər |
| P-03 | 2026-12-18 | Təsdiqdən sonra seçilməyən dublar R2-dən 14 gün sonra silinir. | ✅ texniki default (D-26), istifadəçi dəyişə bilər |
| P-04 | 2026-12-18 | Gündəlik pulsuz Flow kreditləri büdcəyə daxil edilmir, bonus kimi izlənir. | ⛔ D-30 ilə əvəz olunub |
| P-05 | 2026-12-18 | AZN/USD kursu konfiqda sabit (1,70), ayda bir yoxlanılır. | ✅ texniki default (D-26), istifadəçi dəyişə bilər |

## Gözlənilən

- Köhnə Master Specification: gələndə hər tələb PROJECT_SPEC.md ilə tutuşdurulacaq, fərqlər burada `D-xx` kimi qeyd olunacaq.

## 2026-12-19: seçici bərpa və personaj kimliyi

| ID | Tarix | Qərar | Status |
|---|---|---|---|
| D-34 | 2026-12-19 | Dörd daimi personaj: AKIF_USTA (167 sm), SEYMUR (179 sm, Akifdən dəqiq 12 sm uzun), SHUPCHELNIK, ALEXANDER_DMITRIEV. Müştərilər və digər fon personajları epizod üzrə müvəqqətidir; daimi olmaq yalnız istifadəçinin açıq təsdiqi ilə. Çatışmayan səs/görüntü referansları `PENDING`. | ✅ |
| D-35 | 2026-12-19 | Aleksandrın əsl adı **Aleksandr Dmitriev**; "Bryukin Dramovich" yerlilərin onu səhv çağırdığı adlardandır (İvan, Andrey, Saşa zarafatının davamı). İstifadəçi "əsl ad + ləqəb" variantını seçdi; hansının əsl ad olduğu Claude-un şərhidir, istifadəçi tərsini istəsə dəyişir. | ✅ |
| D-36 | 2026-12-19 | Seçici bərpa və dağıdıcı olmayan redaktə (PROJECT_SPEC §21): heç vaxt avtomatik tam bərpa yoxdur, pulsuz lokal FFmpeg üsulu əvvəl, video yalnız səs problemi üçün əvəz edilmir, səhnə versiyaları (`EP01_SC03_V0n`) və pulsuz geri qayıtma. | ✅ |
| D-37 | 2026-12-19 | Higgsfield Muse Video 2.0 testi (9:16, 10 san, 720p, 3 vizual + 2 audio referans, 10 kredit) müşahidə olunan benchmark kimi qəbul edildi, qiymət qaydası deyil. Higgsfield-in yalnız-səs, danışan əvəzi, API, səs klonu, lokal redaktə imkanları yoxlanılana qədər `UNVERIFIED`. Mode B (audio-first) hazırlanıb, söndürülüb. | ✅ |
| D-38 | 2026-12-19 | Daimi səs referansları: `AKIF_VOICE` → AKIF_USTA, `SEYMUR_VOICE` → SEYMUR (Azərbaycan dilində MP3, Higgsfield-ə manual yüklənib). Fayllar storage-də yoxlanana qədər "mövcud deyil": süni səs üçün istifadə olunmur. | ✅ |
| D-39 | 2026-12-19 | Deploy hələlik yalnız manual (`deploy-worker` → Run workflow, istifadəçinin "deploy et" sözü ilə). Token və açarlar yalnız GitHub Secrets-ə, söhbətə yazılmır. Sahibin chat id-si botda `/start` ilə avtomatik təyin olunur. | ✅ |

## 2026-12-19 (21:02): zero-cost development və format

| ID | Tarix | Qərar | Status |
|---|---|---|---|
| D-40 | 2026-12-19 | **ZERO-COST DEVELOPMENT MODE** (R-200…R-203): ödənişli əməliyyat, real AI generasiyası, abunə, production deploy, kredit sərfi yoxdur. Bloklanan mərhələ layihəni dayandırmır. Yeni PR-lər istifadəçinin təsdiqi ilə birləşdirilir (D-27-ni bu hissədə əvəz edir). | ✅ |
| D-41 | 2026-12-19 | Format: master 16:9, Shorts 9:16, Adaptive Crop məcburi, ayrıca portrait generasiyası default söndürülüb, orijinal master-lər toxunulmaz. 9:16 Higgsfield testi yalnız stil/aktyorluq/səs referansıdır. Format bir ayrıca təsdiqlənən 16:9 test + crop yoxlamasından sonra kilidlənir (`config/format.yaml`). | ✅ (kilid testdən sonra) |
| D-42 | 2026-12-19 | Həftəlik model: 6 × 80 san Shorts + 2 × 80 san eksklüziv + ~640 san tam epizod (səkkiz hissədən). | ✅ |
| D-43 | 2026-12-19 | Smart Adaptive Crop lokal və pulsuz (FFmpeg + OpenCV/MediaPipe yalnız lisenziya uyğundursa); stilizə personajlar və pişik üçün detektor fərz edilmir, manual keyframe fallback məcburidir. | ✅ |
| D-44 | 2026-12-19 | Multitrack audio: 11 məntiqi track, `MIXED_AUDIO` dürüst qeyd, üç növ sinxron fərqləndirilir, vizual lip-sync yoxlanmayıbsa `HUMAN_REVIEW_REQUIRED`. Demucs opsional fallback. | ✅ |
| D-45 | 2026-12-19 | Müştərilər epizod üzrə müvəqqəti, epizod daxilində continuity məcburi; `ALEXANDER_VOICE` PENDING; dialoq təbii Azərbaycan tələffüzü ilə. | ✅ |
| D-46 | 2026-12-19 | Telegram: bir pin edilmiş status mesajı, köhnə düymələr vəziyyət dəyişəndə dərhal etibarsız (state version), idempotent callback-lər. | ✅ |
| D-47 | 2026-12-19 | R2 adapteri yazılır, aktivləşdirmə yalnız ayrıca xərc hesabatı və istifadəçi təsdiqi ilə. | ✅ |
| D-48 | 2026-12-19 | Higgsfield generasiyası manual qalır; hər səhnə promptu bir kopyalanan mesaj; Muse Video 2.0 10 kredit/10 san tarixi müşahidədir. | ✅ |
| D-49 | 2026-12-19 | Cost Controller: faktiki/təxmini/promo kreditlər ayrıca, uğursuz ödənişli generasiyalar izlənir; sərt limit admin təsdiqi, retry, paralel iş və ya fallback ilə keçilmir. | ✅ |

## 2026-12-28: daimi səslər

| ID | Tarix | Qərar | Status |
|---|---|---|---|
| D-61 | 2026-12-28 | Daimi ElevenLabs səsləri (`eleven_v4`): Akif = "Barış", Seymur = "Tural". Əvvəlki "Akif Usta" və klonlanmış Seymur səsi rədd edilib. Təfərrüat: `canon/audio.md`. Səs ID-ləri repo-da saxlanmır. | ✅ |

## 2026-12-28: master referanslar

| ID | Tarix | Qərar | Status |
|---|---|---|---|
| D-62 | 2026-12-28 | Higgsfield əvvəlki çatı xatırlamır və referansı özü əlavə etmir. Ona görə hər video sorğusu `runner/akif/regen/references.py` ilə qurulur: personaj, maşın, məkan bucağı və səs referansları `series/<id>/references.yaml`-dan avtomatik əlavə olunur. Referans təsdiqlənməyibsə və ya çatmırsa, səhnə dayanır, əvəzlənmir. Modul provider-i çağırmır, kredit xərcləmir. | ✅ |
| D-63 | 2026-12-28 | Yağlı Döngənin planı göz səviyyəsindəki şəkillərə görədir: Akifin sağında Əli Usta, Stalova ön-sağda, ağac ortada. Yuxarıdan görünüş köhnə plan sayılır və istifadə olunmur. | ✅ istifadəçi "B" seçdi |
| D-64 | 2026-12-28 | Əlövsət (Əli) beşinci daimi personajdır (kod ELOVSET), avtomobili qara VAZ-2107, 77 XO 012. | ✅ istifadəçinin master sənədi |
| D-65 | 2026-12-28 | GOLDEN_REFERENCE_01 (75222.mp4) Akif və Seymurun 10 saniyəlik klipidir. Xarakter, mimika və üslub etalonudur; otağı və köhnə səsləri etalon deyil, ona görə sorğuya yalnız səssiz nüsxəsi və yalnız istəyəndə əlavə olunur. | ✅ istifadəçi kartda seçdi · video referans kimi təsiri [TEST] |
| D-66 | 2026-12-28 | Akifin rəsmi yaşı **48**-dir (əvvəl 54). Görünüşü təsdiqlənmiş referanslara uyğun qalır. | ✅ istifadəçi |

## 2026-12-28: universal outro

| ID | Tarix | Qərar | Status |
|---|---|---|---|
| D-67 | 2026-12-28 | Bütün seriyaların sonunda bir universal outro olur: Akif, Seymur və Şupçelnik qarajın qarşısında, Şupçelnikin "Miyauuu!"su və onun üzündə bağlanan Iris Out. Iris Out FFmpeg ilə edilir, kredit xərcləmir. Akifin bic təbəssümü ayrıca etalondur (GR-04, `AKIF_SMILE_01`). | ✅ istifadəçinin tapşırığı |
| D-68 | 2026-12-28 | Outronun ssenarisi təsdiqləndi: "Usta, bağlayaq?" / "Patrondan soruş." / "Miyauuu!" + Şupçelnikin göz vurması (imza hərəkəti). Iris Out canlı video üzərində, hər kadrda axıcı. | ✅ istifadəçi |
| D-69 | 2026-12-28 | Outronun uzunluğu 2 əvəzinə 6 saniyə; generasiya da 6 saniyədir. Əlavə səs (qıfıl çıqqıltısı) yoxdur. Hazır outro təsdiqlənənə qədər `series/<id>/outro.yaml` statusu `PENDING`-dir və heç bir seriyaya əlavə oluna bilmir. | ✅ istifadəçi |
| D-70 | 2026-12-28 | Bütün serial üçün daimi kamera və aktyorluq standartı (`canon/style.md`): kamera üçölçülü məkanda fiziki və motivasiyalı hərəkət edir, statik və uçan kamera yoxdur; Akifin üzü aydın yaxın planda görünür; səslər canlıdır. Əvvəlki "kilidli kadr", tripod, "kamera tərpənmir", "no orbit" göstərişləri ləğv olunur. `references.py` standartı hər prompta əlavə edir və köhnə sözləri bloklayır. | ✅ istifadəçi |
| D-71 | 2026-12-28 | Outronun birinci klipi **təsdiqlənmədi** (aktyorluq süni, "Patrondan soruş" türk tələffüzü ilə). Daimi qaydalar: təbii, sakit aktyorluq; qısa prompt, xırda mimika və saniyəlik göstərişlər yoxdur; montajda təsdiqlənmiş orijinal səs qalır; personaj və əşyalar ilk kadrdan görünür. Outro `PENDING` qalır. Səs sınağından sonra istifadəçi "Patrondan soruş"un 5-ci variantını seçdi (Akifin təsdiqlənmiş səsi, şən ton). | ✅ istifadəçi |
| D-72 | 2026-12-29 | Yeni universal outro konsepti: emalatxanada Akif ("Kanala abunə ol!"), Seymur ("Davamını qaçırma!") və Akifin qucağında Şupçelnik ("Miyauu"). Bir fasiləsiz plan, 6 saniyə, Iris Out yoxdur. Kamera dialoqda demək olar sabitdir: bu, D-70-dən yalnız bu outro üçün istisnadır (`camera_exceptions`). D-67 və D-69-un konsepti ləğv olunur. | ✅ istifadəçinin brifi |
| D-73 | 2026-12-29 | Akifin yeganə düzgün üz referansı MASTER şəklin yuxarı-sol pozasıdır (`akif/master_face`). Generasiya olunmuş kliplərin kadrları üz referansı kimi istifadə edilmir. Outro üçün açılış kadrı (OUTRO_MASTER_START_FRAME) və səslər təsdiqlənib. Wan 2.7 hissəsi D-74 ilə ləğv olundu. | ✅ istifadəçi |
| D-74 | 2026-12-29 | Wan 2.7 outro klipi **rədd edildi** (lip-sync, süni hərəkət, interpolasiya, icazəsiz model dəyişikliyi). STRICT qaydalar və keyfiyyət yoxlaması `canon/style.md`-dədir: Wan 2.7 yoxdur; model yalnız istifadəçinin ayrıca təsdiqi ilə dəyişir (yeganə model `muse_video_2_0`, `references.py` başqasını bloklayır); süni kadr interpolasiyası yoxdur; təsdiqlənmiş açılış kadrı dəyişdirilmir; düzgün lip-sync və təbii hərəkət 1080p-dən üstündür. Outro `PENDING` qalır. | ✅ istifadəçi |
| D-75 | 2026-12-29 | Outronun Muse variantı əsas götürülür; yalnız bunlar düzəlir: danışmayanlar canlı olur, kəskin yaxınlaşma rəvan dolly-in ilə əvəz edilir, hər iki personaj 9:16 kadrına rahat sığır. Üzlər, geyim, dialoq, səslər, zamanlama, ardıcıllıq və final dəyişmir. Yalnız Muse Video 2.0, bir klip, avtomatik təkrar yoxdur. Qaydalar `canon/style.md`-də bütün seriyalar üçün yazılıb. Outro `PENDING` qalır. | ✅ istifadəçi |
| D-76 | 2026-12-29 | Sonuncu outro klipi **GOLDEN OUTRO MASTER** kimi təsdiqləndi (16:9 klip olduğu kimi, 9:16 ondan kəsilib, səs eynidir). Bütün seriyaların sonuna yalnız hazır fayl qoşulur, yenidən generasiya yoxdur. `akif.outro`: təsdiqlənmiş outro yenidən qurulmur, mövcud faylın və master qovluğunun üzərinə yazılmır, dəyişmiş fayl qoşulmur (görüntü və səsin sha256-sı). D-74 və D-75-dəki `PENDING` statusu bağlanır; onların generasiya qaydaları qalır. | ✅ istifadəçi |
| D-77 | 2026-12-29 | Təsdiqlənmiş səslər **GOLDEN VOICE REFERENCE** oldu: Akif ("Barış"), Seymur ("Tural") və yalnız "Plyonka" epizodu üçün müştəri ("İbrahim"). Cüzi fərqlər hələlik qəbul edilir. Digər personajlar üçün yalnız Azərbaycan səsləri. Deyiliş: "dalni", "arjinal". Etalon fayllar private storage-dədir, `canon/audio.md`. | ✅ istifadəçi |
| D-78 | 2026-12-29 | Seriyalar vahid zəncirlə hazırlanır (`akif.episode`, `docs/EPISODE_PIPELINE.md`): istifadəçi yalnız ssenarini və hazır videonu təsdiqləyir, kredit limiti hər seriya üçün ayrıca verilir. Uğursuz klip limit daxilində bir dəfə, dəyişdirilmiş sorğu ilə təkrarlanır. Aylıq 300 AZN limitinə bütün xidmətlər daxildir. YouTube-da avtomatik yayım yoxdur. | ✅ istifadəçi |
| D-79 | 2026-12-29 | Seriya istehsalının statusu Telegram-a birbaşa Claude sessiyasından gedir (`akif.telegram_status`): bir pin edilmiş mesaj yerində yenilənir, yeni mərhələdə qısa bildiriş gəlir (istifadəçi: "Faceless YouTube-dakı kimi"). Cloudflare Worker bunun üçün lazım deyil. Token yalnız sessiyanın özəl faylındadır. | ✅ |
| D-80 | 2026-12-29 | Serialın daimi musiqisi **SERIES_MUSIC_01**: sitkom üslubunda qısa orijinal keçid səsləri və danışığın altında çox zəif fon (`canon/audio.md`). Hazır fayllar private storage-dədir, hər seriyada pulsuz istifadə olunur. Əvvəlki saz/ud üslubunu əvəz edir. | ✅ istifadəçi |
| D-81 | 2026-12-29 | İstifadəçinin bütün istehsal kommentləri bir daimi standartda toplandı: `canon/production-standard.md`, bütün gələcək seriyalar üçün məcburidir. Seriya: 48 saniyə hekayə + mövcud 6 saniyəlik outro (istifadəçi: "Outro yaxshidi"). Hədəf 55, maksimum 71 kredit, limit hər seriya üçün ayrıca təsdiqlənir. | ✅ istifadəçinin tapşırığı |
| D-82 | 2026-12-29 | "Kirvə" ssenarisi və istehsalı təsdiqləndi: hədəf 55, maksimum 71 kredit. Yalnız bu seriya üçün bir klipdə bir neçə danışana icazə var, səslər və dodaqlar qarışmamaq şərti ilə. | ✅ istifadəçi |
| D-83 | 2026-12-29 | İstehsal zamanı hər 5 dəqiqədən bir yoxlama Telegram-a yazılır (`akif.telegram_watch`): hər şey qaydasındadırsa sadə mesaj gəlir və əvvəlki sadə mesaj silinir; problem, həll və mərhələ mesajları silinmir. Problem tapılanda istehsal sessiyası onu düzəldir və davam edir; kredit limiti və təkrar qaydaları dəyişmir. | ✅ istifadəçi |
| D-84 | 2026-12-29 | Yeni ssenari standartı: seriya **90 saniyə, outro daxil** (84 saniyə hekayə + toxunulmayan 6 saniyəlik outro), format **yalnız 16:9**. Hekayə sözlə yox, hadisə, reaksiya və pauza ilə zənginləşir; əsas maşın zarafatından əlavə 2-3 kiçik situasiya; flashforward hook qalır (`canon/production-standard.md` §4). D-81-in 48 saniyəsini, D-41 və D-42-nin 9:16 və 80 saniyə hissəsini əvəz edir. 55/71 kredit limiti yeni uzunluğa keçmir, ayrıca təsdiq lazımdır. Mövcud ssenarilər yenidən yazılır; təsdiqə qədər generasiya yoxdur. | ✅ istifadəçinin tapşırığı |
| D-85 | 2026-12-29 | 90 saniyəlik ssenarilərdən 6-sı təsdiqləndi: Plyonka, Kirvə, Qadın sürüb, Zaryad, Diaqnoz, Alman Usta. Səsli idarə, Mənə sərindi və Təzə detal istehsal planından çıxarıldı. İlk olaraq "Kirvə" 90 saniyəlik ssenari ilə yenidən hazırlanır: ssenari dəyişmir, mövcud keyfiyyətli kadrlar maksimum istifadə olunur, əlavə kredit xərci istehsaldan əvvəl təsdiqə verilir. | ✅ istifadəçi |
| D-86 | 2026-12-29 | **Daimi istehsal yaddaşı və keyfiyyət sistemi** (istifadəçinin tapşırığı): keçmiş problemlər, meyarlar və uğurlu nümunələr `series/<id>/memory/`-dədir. Generasiyadan əvvəl `preflight` məcburidir, onsuz kredit rezerv olunmur. Hər klip PASS / FIX / FAIL alır, baxılmayan meyar "yoxlanmayıb" qalır, yeni klip köhnəsindən yaxşı deyilsə köhnəsi qalır. Yaddaş hər verdikt və istifadəçi rəyindən sonra özü yazılır; işləməyən düzəliş qayda olmur. Bir seriyaya 200+ kredit qəbuledilməzdir. | ✅ istifadəçi (tələblər), texniki quruluş Claude |
| D-87 | 2026-12-29 | **Kadr spesifikasiyası və davamlılıq protokolu** (istifadəçinin tapşırığı), bütün gələcək seriyalar üçün məcburidir. Hər klipin texniki kartı var: səhnənin vəziyyəti, kamera, saniyəlik hərəkətlər, dialoq, fizika, qonşu klip. Prompt əl ilə yazılmır, kartdan yaranır. Bütün seriyanın kartları hazır və bir-biri ilə uyğun olmadan kredit rezerv olunmur. Mövqelər məkanın sabit sxemindədir (`memory/places.yaml`); sxem kanondan götürülüb, metr deyil. Klipdən sonra hər saniyəlik hərəkət və hər birləşmə ayrıca yoxlanır. Ümumi qaydalar bir seriyaya aid qaydalardan ayrılır. | ✅ istifadəçi (tələblər), texniki quruluş Claude |
| D-88 | 2026-12-29 | "Kirvə" 90 saniyəlik versiya qəbul edildi və bütöv seriya kimi etalon oldu (GR-05). Yayım ayrıca təsdiqlə olur. | ✅ istifadəçi |
| D-89 | 2026-12-30 | **World State Lock və çəkiliş metodu** (istifadəçinin «Final pre-production audit» tapşırığı, bütün gələcək seriyalar). 1) Məcburi kamera hərəkəti ləğv olundu: sabit kamera komediyaya xidmət edəndə istifadə olunur, hər ikisinin səbəbi kartda yazılır (D-70-in «statik olmaz» hissəsini əvəz edir). 2) Bir generasiya = mümkün qədər bir fasiləsiz plan, kəsiklər montajda. 3) Hər personaj, maşın və əşyanın seriya boyu bir ID-si və bir təsviri var; vəziyyəti klipdən-klipə izlənir. Maşının öz sağı-solu ekranın sağ-solundan ayrıdır, ekran tərəfini kod hesablayır. 4) Vacib hərəkət və reaksiya montajda qalan hissənin içində olmalıdır. 5) Sənəd tam ətraflı, prompt isə yalnız həmin klipə aid, qısa və ziddiyyətsizdir. 6) İlk kreditdən əvvəl bütün seriyanın pulsuz animatic-i baxılır. | ✅ istifadəçi |
| D-90 | 2026-12-29 | Hazır seriya istifadəçinin sözü ilə birbaşa YouTube kanalına **private** yüklənir: `python -m akif.publish.youtube` (R-130…R-133). Kod başqa status qəbul etmir və YouTube-un qaytardığı statusu yoxlayır. Eyni fayl ikinci dəfə yüklənmir. Public etməyi yalnız istifadəçi Studio-da edir. Açarlar repo-da saxlanılmır. | ✅ istifadəçi |
| D-91 | 2027-01-01 | İş başlayan kimi Telegram-a "İş başladı" mesajı gəlir və istifadəçinin cavabını gözləyən hər sual orada da görünür ki, Claude bildirişi gəlməsə də bilsin (`akif.telegram_notify`). Bu mesajlar silinmir. Sahibin söhbəti bütün seriyalar üçün bir dəfə yadda saxlanılır (private storage), yeni seriya səssiz qalmır. Cavab Claude-da verilir. | ✅ istifadəçi |
| D-92 | 2027-01-01 | **Yeni yaradıcılıq və istehsal strategiyası.** Yeni seriyalar təxminən 120-180 saniyədir (hekayə tələb edərsə uzun), 16:9, tammetrajlı epizod: yeni seriyalar üçün D-84-ün 90 saniyəsini əvəz edir. Serial avtomobillər ətrafında Bakı məhəllə həyatıdır, hadisələr sexdən kənara çıxır. Məzmun: `canon/production-standard.md` §4. Outro dəyişmir. İstehsaldan əvvəl texniki tərəfdə müddət yoxlaması (`config/episode.yaml`, `story_seconds: 84`) seriya üzrə edilməlidir; yeni kredit limitini istifadəçi təsdiqləyir. | ✅ istifadəçi; texniki qeyd Claude |
| D-93 | 2027-01-02 | **Beş daimi rejissor və QA qaydası** (istifadəçi, «Original yürüş!» qəbul ediləndə, gələcək bölümlər üçün). 1) Akifin MASTER üzü hər klipin əvvəlində, ortasında və sonunda yoxlanılır. 2) Akif zarafatları ciddi sifətlə deyir, gülüş yalnız emosional olaraq uyğun məqamdadır; hər prompta əlavə olunan «with a small real smile» cümləsi buna görə dəyişdirildi. 3) Fondakı avtomobillər müxtəlif marka, model və rəngdədir, təkrarlanmır. 4) Sabit kadr, yavaş yaxınlaşma, yandan izləmə və fokus keçidi balanslaşdırılır. 5) Xırda vizual qüsura görə lazımsız təkrar generasiya edilmir. | ✅ istifadəçi |
| D-94 | 2027-01-02 | **Altı daimi rejissor və QA qaydası** (istifadəçi, «Təcili satılır!» düzəliş tapşırığı, gələcək bölümlər üçün də). 1) Rəqəmsal yaxınlaşdırma kamera hərəkəti deyil: kamera fiziki hərəkət edir, sabit kamera yalnız komik sükut və emosional an üçündür. 2) Personajların ölçüsü, mövqeyi və maşına nisbəti planlar arasında dəyişmir, 180 dərəcə qaydası qorunur. 3) Yan personajlar canlı oynayır, gülüş şişirdilmir. 4) Dialoq altında motor 6-10 dB azalır və tədricən qayıdır. 5) Hook geri sarma keçidi ilə ayrılır, davamlı bölümlər məntiqlə bağlanır. 6) Müddət hekayəyə görə seçilir, süni sıxışdırılmır və uzadılmır. | ✅ istifadəçi |
