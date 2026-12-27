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

## 2026-12-27: Higgsfield MCP və 50 saniyəlik format

| ID | Tarix | Qərar | Status |
|---|---|---|---|
| D-51 | 2026-12-27 | Hər seriya **48 san hekayə + 2 san standart outro = 50 san**. Əvvəlki ~80 san uzunluğunu əvəz edir (D-05-dəki "80 saniyəlik hissə" ölçüsü, D-42, D-50, R-15). Hissə başına 2,50 AZN limiti dəyişməyib. Həftəlik uzun videonun (~640 san) yeni uzunluğu **qərar gözləyir**: 8 × 48 san = 384 san, yəni 8 dəqiqəlik mid-roll hədəfindən qısadır. Outro-nun məzmunu da hələ təsdiqlənməyib. | ✅ (uzunluq); 🟡 (uzun video, outro) |
| D-52 | 2026-12-27 | Video generasiyası **Higgsfield MCP** vasitəsilə, Claude tərəfindən aparılır. D-30-un və D-48-in "istifadəçi manual yaradır" hissəsini əvəz edir; "yalnız Higgsfield" qalır. Hər generasiyadan əvvəl model, keyfiyyət, müddət və MCP-nin verdiyi kredit qiyməti göstərilir; istifadəçi təsdiq etmədən generasiya başlamır. | ✅ |
| D-53 | 2026-12-27 | **Ayrıca ödənişli API istifadə edilmir** (Google, fal.ai, ElevenLabs və s.). Generasiya yalnız Higgsfield abunəliyinin kreditləri ilədir. Avtomatik kredit alışı və paket yüksəltmə yoxdur. | ✅ |
| D-54 | 2026-12-27 | Mövcud Telegram, Cost Controller, Credit Controller, approval və FFmpeg sistemi qorunur; MCP onları əvəz etmir. Plan: Higgsfield Ultra, 3000 kredit/ay (`config/credits.yaml`). | ✅ |
| D-55 | 2026-12-27 | **Əsas istehsal modeli Muse Video 2.0, 720p, 16:9.** Ehtiyat model Seedance 2.6 Flash 720p; testdə türkcə danışdığı üçün replikalı kadrlarda istifadə olunmur. Əvvəlki Flow model siyasəti (`config/model_policy.yaml`) əvəz olunur. | ✅ |
| D-56 | 2026-12-27 | TEST #02 klipi **Golden Reference GR-01**-dir: bütün gələcək generasiyalar onunla tutuşdurulur. Prompt və parametrlər `canon/golden-reference.md`-də, video, şəkil və səs faylları private yaddaşdadır. | ✅ |
| D-57 | 2026-12-27 | Aylıq kredit büdcəsi yeniləndi: seriya 56 (ən çoxu 72), həftə 448, ay 1792 kredit; sərt limit 3000 (paket). Hər generasiya yenə ayrıca təsdiqlənir. | ✅ (rəqəmlər Claude-un hesabıdır, ilk tam seriyadan sonra dəqiqləşir) |
| D-58 | 2026-12-27 | "Təzə detal" ssenarisi və 48+2 saniyəlik quruluşu təsdiqləndi. İstehsal mərhələlidir, hər mərhələ ayrıca təsdiqlənir. Bütün seriyalar üçün sabitlik, tələffüz, 9:16 və bir dəfəlik outro qaydaları `canon/production.md`-dədir. | ✅ |
| D-59 | 2026-12-27 | Aylıq kredit hesabı ən qısa klip müddətini, təkrarları və outronu sayır: 1792 + 448 + 12 = 2252 kredit; sərt limit 3000 (paket). Seriya üzrə 130% limiti (72) dəyişmir. | ✅ (25% təkrar payı Claude-un təxminidir, ilk tam seriyadan sonra dəqiqləşir) |
| D-60 | 2026-12-27 | K2 və K3 klipləri təsdiqləndi və GR-02 (Akif), GR-03 (epizod müştərisi) etalonları oldu; GR-01 Seymur üçün qalır. "Təzə detal" pilotu 48 saniyəlik montaj kimi, 16:9 və 9:16, hələlik outrosuz hazırlanır. Avtomatik dil tanıma qərar meyarı deyil. | ✅ |

## Gözlənilən

- Köhnə Master Specification: gələndə hər tələb PROJECT_SPEC.md ilə tutuşdurulacaq, fərqlər burada `D-xx` kimi qeyd olunacaq.

## 2026-12-19: seçici bərpa və personaj kimliyi

| ID | Tarix | Qərar | Status |
|---|---|---|---|
| D-34 | 2026-12-19 | Dörd daimi personaj: AKIF_USTA (167 sm), SEYMUR (179 sm, Akifdən dəqiq 12 sm uzun), SHUPCHELNIK, ALEXANDER_DMITRIEV. Müştərilər və digər fon personajları epizod üzrə müvəqqətidir; daimi olmaq yalnız istifadəçinin açıq təsdiqi ilə. Çatışmayan səs/görüntü referansları `PENDING`. | ✅ |
| D-35 | 2026-12-19 | Aleksandrın əsl adı **Aleksandr Dmitriev**; "Bryukin Dramovich" yerlilərin onu səhv çağırdığı adlardandır (İvan, Andrey, Saşa zarafatının davamı). İstifadəçi "əsl ad + ləqəb" variantını seçdi; hansının əsl ad olduğu Claude-un şərhidir, istifadəçi tərsini istəsə dəyişir. | ✅ |
| D-36 | 2026-12-19 | Seçici bərpa və dağıdıcı olmayan redaktə (PROJECT_SPEC §21): heç vaxt avtomatik tam bərpa yoxdur, pulsuz lokal FFmpeg üsulu əvvəl, video yalnız səs problemi üçün əvəz edilmir, səhnə versiyaları (`EP01_SC03_V0n`) və pulsuz geri qayıtma. | ✅ |
| D-37 | 2026-12-19 | Higgsfield Muse Video 2.0 testi (9:16, 10 san, 720p, 3 vizual + 2 audio referans, 10 kredit) müşahidə olunan benchmark kimi qəbul edildi, qiymət qaydası deyil. Higgsfield-in yalnız-səs, danışan əvəzi, API, səs klonu, lokal redaktə imkanları yoxlanılana qədər `UNVERIFIED`. Mode B (audio-first) hazırlanıb, söndürülüb. | ✅ |
