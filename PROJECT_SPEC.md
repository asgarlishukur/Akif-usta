# PROJECT_SPEC: AKİF USTA

Versiya: **3.0 (yekun qaralama)** · 2026-12-18
Bu sənəd bütün funksional və biznes tələblərinin **yeganə** mənbəyidir.
Mənbələr, üstünlük sırası ilə: (1) istifadəçinin sonrakı təsdiqlənmiş qərarları (DECISIONS.md), (2) Master Specification Addendum V2, (3) köhnə Master Specification.

> ⚠️ Köhnə Master Specification mətni hələ bu sənədə daxil edilməyib, çünki fayl hələ gəlməyib. Gələndə hər tələb bu sənədlə tutuşdurulacaq:
> olmayanlar əlavə ediləcək, ziddiyyətlərdə yuxarıdakı sıra tətbiq olunacaq. Fərqlər DECISIONS.md-də qeyd ediləcək. Heç bir tələb silinməyəcək.

Tələb ID-ləri (`R-xx`) kodda, testlərdə və acceptance yoxlamasında istinad üçündür.

---

## 1. Məhsul

- **R-01** Layihənin adı **AKİF USTA**. GitHub repo: `asgarlishukur/Akif-usta` (public, D-25). Telegram: yeni bot, görünən adı **"Akif Usta"**.
- **R-02** Məqsəd: Azərbaycan dilində komediya serialı. Məkan sabit avtomobil təmiri dükanıdır. Video insan tərəfindən çəkilmiş və montaj edilmiş seriala bənzəməlidir.
- **R-03** Sistem multi-serialdır: serial məlumatları koddan ayrı saxlanılır, gələcəkdə başqa serial əlavə edilə bilər. Birinci serial: `akif-usta`.
- **R-04** Personajlar orijinaldır. Referans kanalın aktyorları, adları və vizualı kopyalanmır.

## 2. Prioritetlər

- **R-05** Ən vacib üç prioritet: (1) xərc nəzarəti, (2) prosesin dayandığı yerdən əlavə xərcsiz davam etməsi, (3) videonun insan çəkilişi kimi təbii və axıcı görünməsi.
- **R-06** Ümumi sıra: xərc nəzarəti → lazımsız təkrar generasiyanın qarşısı → personaj və avtomobillərin vizual sabitliyi → insan çəkilişinə bənzər axıcılıq → insan təsdiqi və nəzarəti → resume → sadə və etibarlı arxitektura → maksimum avtomatlaşdırma → genişlənmə.
- **R-07** Avtomatlaşdırma heç vaxt xərc nəzarətindən və keyfiyyətdən üstün tutulmur.
- **R-08** Əsas keyfiyyət kriteriyaları: Adaptive Crop, personajların vizual sabitliyi, insan çəkilişinə bənzər axıcılıq.

## 3. Serial: Akif Usta (təsdiqlənmiş məzmun)

- **R-10** Əsas personajlar (Stil v2): **Akif Usta** (48 yaş, kök, mehriban; boz kepka, boz saqqal, boynunda çəhrayı-qırmızı iş dəsmalı), **Seymur** (19-20 yaş, uzun və arıq köməkçi; buruq saç, böyük qulaqlar, göy kombinezon, ağ futbolka), pişik **Şupçelnik** (çox kök sarı-zolaqlı pişik, sol qulağı cırıq).
- **R-11** Vizual üslub: dünya və dükan real görünür, dolu və canlıdır, fon bulanıqdır (boş və ya rəsm kimi görünməməlidir). Personajlar sadə karikatur başlıdır.
- **R-12** Təsdiqlənmiş referanslar Asset Library-də saxlanılır: Akif v2 sheet, Seymur v2 sheet, Şupçelnik sheet, dükan kadrları.
- **R-13** Claude istifadəçinin təsdiqi olmadan serialın əsas dünyasına yeni daimi personaj əlavə etmir.

## 4. Nəşr formatı

- **R-15** (D-92: yeni seriyalar təxminən 120-180 san; aşağıdakı 90 san əvvəlki paketə aiddir) Həftəlik paket: 6 gündəlik seriya, 2 eksklüziv hissə (hər biri 90 san, outro daxil, D-84), bunlardan montaj edilən bazar günü full episode (+ bonus səhnə; mid-roll üçün hədəf 8 dəq-dən çox).
- **R-16** Bütün əsas səhnələr **16:9 master** formatında hazırlanır. Full episode 16:9 master-dən montaj edilir.
- **R-17** (D-84 ilə dayandırılıb: format yalnız 16:9) Shorts, TikTok və Instagram Reels üçün 9:16 versiya həmin master-dən Adaptive Crop ilə hazırlanır. Eyni səhnə iki format üçün iki dəfə generasiya edilmir.
- **R-18** Bütün platformalar üçün eyni təsdiqlənmiş master material istifadə olunur.

## 5. İstehsal axını və insan təsdiqləri

- **R-20** Axın: Weekly Production Brief → Production Plan → **təsdiq** → yeni personaj/avtomobil/obyekt reference sheet-ləri → **təsdiq** → ssenari → **təsdiq** → cinematic shot plan → kadr şəkilləri → **təsdiq** → video klipləri (manual Flow) → **təsdiq** → səslər → 16:9 montaj → **təsdiq** → 9:16 Adaptive Crop + preview → **təsdiq** → başlıq, description, thumbnail → **təsdiq** → final → **təsdiq** → YouTube private upload, TikTok/Instagram paketləri.
- **R-21** Hər təsdiq nöqtəsi Telegram-da düymələrlə edilir (təsdiq / yenidən et / gözlət). Təsdiqlənmiş asset-lər sonradan dəyişdirilmir.

## 6. Weekly Production Brief

- **R-25** Hər həftə istifadəçi ChatGPT ilə manual müzakirə edib Weekly Production Brief göndərir. Brief bu sahələri əhatə edir:
  Season ID; Week ID; əsas həftəlik mövzu; full episode-un adı; əsas konflikt; süjetin başlanğıcı, inkişafı və sonu; 6 Shorts-un mövzusu; 2 eksklüziv hissənin mövzusu;
  hər hissənin əsas komediya situasiyası; mövcud personajlar; yeni personajlar və detalları; mövcud avtomobillər; yeni avtomobillər və detalları; yeni obyektlər; məkanlar;
  vizual stil; rejissorluq göstərişləri; referans videolar; xüsusi dialoqlar; istifadə edilməməli zarafatlar; həftəlik büdcə; hər hissənin planlaşdırılmış büdcəsi; xüsusi məhdudiyyətlər.
- **R-26** Claude bu brief əsasında vahid Production Plan hazırlayır (hissələr, səhnələr, kadr sayı, planlaşdırılmış AZN xərci və Flow krediti).
- **R-27** Yeni personaj və avtomobil məlumatları Production Plan təsdiqlənmədən generasiya mərhələsinə keçmir.
- **R-28** Brief üçün sabit şablon verilir (ChatGPT Project instructions-a qoymaq üçün), sistem onu schema ilə yoxlayır və çatışmayan sahələri Telegram-da soruşur.

## 7. Yeni personajlar, avtomobillər, obyektlər

- **R-30** Yeni personaj üçün: ad, yaş, boy, bədən quruluşu, üz xüsusiyyətləri, saç, saqqal, geyim, aksesuarlar, xarakter, danışıq üslubu, səs xüsusiyyətləri, serialdakı rolu, daimi/müvəqqəti, digər personajlarla münasibəti.
- **R-31** Yeni avtomobil üçün: marka, model, model ili/nəsli, rəng, kuzov tipi, salon xüsusiyyətləri, disklər, təkərlər, ümumi vəziyyət, zədələr, çirk səviyyəsi, fərqləndirici xüsusiyyətlər, sahibi, qaraja gətirilmə səbəbi, ssenaridəki texniki problem, təmir zamanı vəziyyətinin necə dəyişəcəyi.
- **R-32** Yeni obyekt üçün: ad, ölçü, material, rəng, vizual vəziyyət, ssenaridəki funksiyası.
- **R-33** Vacib məlumat çatışmırsa Claude onu özbaşına doldurmur: əvvəlcə təklif göndərir və təsdiq alır.
- **R-34** Lazım olduqda yeni personaj/avtomobil üçün reference sheet hazırlanır və istifadəçi tərəfindən təsdiqlənir. Təsdiqlənmiş referanslar Asset Library-də saxlanılır.
- **R-35** Həmin personaj/avtomobil iştirak edən **hər** kadrda uyğun təsdiqlənmiş referanslar generasiya alətinə faktiki göndərilir (manual Flow-da: paketdə hansı şəkillərin yüklənəcəyi göstərilir).
- **R-36** Avtomobilin markası, modeli, rəngi və görünüşü səhnədən səhnəyə səbəbsiz dəyişmir.

## 8. Human-like Cinematic Flow

- **R-40** Əsas keyfiyyət məqsədi: video insan tərəfindən çəkilmiş və montaj edilmiş komediya serialına bənzəməlidir. AI səhnələri "hərəkət edən şəkil" kimi görünməməlidir.
- **R-41** İstifadəçinin referans videoları əsas rejissorluq və montaj nümunəsidir.
- **R-42** Claude hər bölüm üçün ayrıca **cinematic shot plan** hazırlayır. Planda bunlar nəzərə alınır: təbii kamera davranışı, realistik fokus dəyişiklikləri, məntiqli kamera bucaqları, baxış istiqamətləri, 180-degree rule, shot-reverse-shot, match on action, eyeline match, reaction shots, insert shots, dialoqdan əvvəl və sonra təbii pauzalar, komediya timing, bədən dili, personajların bir-birinə reaksiyası, təbii əl hərəkətləri, məkanın davamlılığı, əşyaların uyğunluğu, işığın davamlılığı, audio continuity, J-cut və L-cut, təbii ambient səs, səhnəyə uyğun SFX.
- **R-43** Kliplər 8 saniyə generasiya oluna bilər, amma final montajda tam istifadə məcburi deyil. Kadr uzunluğu süjet və komediya ritminə görə dəyişir.
- **R-44** Lazımsız zoom, süni kamera silkələnməsi və səbəbsiz keçid yoxdur. Kamera səbəblə hərəkət edir və ya səbəblə sabit qalır (D-89); sabit kamerada insanlar canlıdır, «canlandırılmış şəkil» yoxdur; Akifin üzü yaxın planda aydın görünür (D-70, `canon/style.md`).
- **R-45** Danışan personajın həmişə göstərilməsi məcburi deyil: reaksiyalar və vacib detallar göstərilə bilər.
- **R-46** Continuity məlumatları hər kadr üçün saxlanılır və növbəti kadrın promptuna ötürülür: personajların mövqeləri, baxış istiqamətləri, əllərindəki əşyalar, avtomobilin vəziyyəti və yeri, qarajdakı əşyaların mövqeləri, geyim, işığın istiqaməti, səhnənin əvvəl və son vəziyyəti.
- **R-47** Texniki qayda (testlərdən): bir klipdə yalnız bir danışan personaj olur, çünki çox danışanlı kadrda ağız sinxronu pozulur. Personaj adları video promptuna yazılmır (model onları ekrana yazı kimi çıxarır), təsvir istifadə olunur.
- **R-48** Əsas məqsəd vizual effekt çoxluğu deyil, inandırıcı və axıcı hekayədir.

## 9. Video generasiyası (manual Google Flow)

- **R-50** Video klipləri həmişə istifadəçi tərəfindən **Google Flow-da manual** yaradılır. Kart və ya API aktiv olsa belə, sistem ödənişli video API-yə özü keçmir. API yalnız istifadəçinin ayrıca qərarı ilə açılır (konfiq `video_api_enabled: false` default).
- **R-51** Sistem hər kadr üçün **Flow paketi** hazırlayır: prompt, yüklənəcək referans şəkillər, model, rezolyusiya, müddət, gözlənilən kredit, safe-area qeydi. İstifadəçi hazır klipi Telegram-a göndərir və istifadə olunan krediti təsdiqləyir.
- **R-52** Model seçimi konfiqurasiya olunur və kadr üzrədir: bütün səhnələr eyni modellə generasiya edilməyə məcbur deyil. Sadə səhnələrdə ucuz, mürəkkəb dialoq və emosional səhnələrdə keyfiyyətli model (`shot_class`: simple, dialog, emotional, action).
- **R-53** Adaptive Crop səbəbindən master keyfiyyəti xüsusilə vacibdir. İlk olaraq Veo 3.1 Lite 720p ilə Omni Flash 1.2 360p + 1080p upscale arasında keyfiyyət testi aparılır, default model siyasəti nəticəyə görə seçilir.
- **R-54** Bütün image/video promptlarında: əsas personajlar mərkəzi safe area-da; vacib üzlər və əşyalar kənarda deyil; baş və əllər crop zamanı itməməlidir; sol və sağ kənardakı dekor süjet üçün kritik deyil; kamera planı həm landscape, həm portrait üçün düşünülür.

## 10. Xərc nəzarəti (AZN): Cost Controller

- **R-60** Xərc nəzarəti layihənin ən vacib biznes tələbidir. Bütün ödənişli əməliyyatlar mərkəzləşdirilmiş Cost Controller-dən keçir. Heç bir provider büdcə yoxlanmadan ödənişli əməliyyat başlatmır.
- **R-61** Büdcə səviyyələri: API request, scene, production step, Shorts, full episode, həftəlik istehsal, aylıq istehsal, layihə.
- **R-62** Hər mərhələnin planlaşdırılmış xərci əvvəlcədən hesablanır. Mərhələ üzrə default maksimum avtomatik xərc planın **130%-i**dir.
  Nümunə: plan 2,00 AZN → maksimum 2,60; faktiki 2,20; növbəti əməliyyat 0,50 → **bloklanır** (2,70 > 2,60).
- **R-63** Sistem limit keçildikdən sonra yox, **keçilməzdən əvvəl** dayanır. Ödənişli request-dən əvvəl hesablanır: təsdiqlənmiş faktiki xərc, davam edən request-lərin rezervi, növbəti request-in maksimum gözlənilən xərci, mərhələnin, bölümün və ayın maksimum büdcəsi.
- **R-64** Paralel request-lərdə race condition ilə büdcə aşılmamalıdır: atomic reservation (transaction/locking).
- **R-65** Request bitəndə rezerv faktiki xərclə əvəzlənir. Faktiki xərc dəqiq bilinmirsə konservativ maksimum saxlanılır. Provider sonradan hesablayırsa reconciliation ilə yenilənir.
- **R-66** Planlaşdırılmış xərc 0 olan mərhələdə ödənişli əməliyyat avtomatik icazəli sayılmır.
- **R-67** Büdcə rəqəmləri (hamısı konfiqurasiya edilə bilər):

| Parametr | Dəyər |
|---|---|
| Aylıq planlaşdırılmış ümumi büdcə | 250 AZN |
| Aylıq **sərt** maksimum | 300 AZN |
| Google Flow abunəliyi (Google AI Ultra $100), sabit | ~170 AZN/ay (Azərbaycan qiyməti istifadəçi tərəfindən yoxlanılır) |
| Aylıq dəyişən xərc | 80 AZN |
| Həftəlik dəyişən xərc | 20 AZN |
| Hər 80 saniyəlik hissənin dəyişən xərci | 2,50 AZN |
| Mərhələ üzrə maksimum avtomatik xərc | planın 130%-i |

- **R-68** Limit qaydası: aylıq ümumi xərc **250 AZN-ə qədər** mərhələ limitləri daxilində avtomatikdir; **250-300 AZN** yalnız manual təsdiqlə; **300 AZN sərt maksimumdur**, heç bir manual təsdiq onu keçə bilməz (yalnız istifadəçinin konfiq dəyişikliyi ilə, audit log-a yazılaraq). Mərhələ üzrə 130% qaydası ayrıca qüvvədədir.
- **R-69** Limitlərin üstünlük sırası: 300 sərt > 250 plan > aylıq dəyişən 80 > həftəlik 20 > hissə 2,50 > mərhələ 130% > request. 5 həftəli ayda aylıq 80 AZN həftəlik cəmdən üstündür.
- **R-70** Dəyişən xərcə daxildir: səs (ElevenLabs), LLM (plan, ssenari, shot plan, başlıqlar), lazım olsa thumbnail generasiyası, pulsuz limitdən artıq infrastruktur. Full episode montajı hissələrdən edildiyi üçün əlavə generasiya xərci yaratmır.
- **R-71** Valyuta: büdcələr AZN ilə idarə olunur və göstərilir. Provider-lər USD ilə hesablayırsa, ledger USD saxlayır, AZN-ə konfiqdakı kursla çevrilir.

## 11. Flow kreditləri: Credit Controller

- **R-75** Flow kreditləri AZN-dən **ayrı göstəricidir**: ayrı ledger, ayrı limitlər, status mesajında ayrı sətirlər. Abunə haqqı AZN ledger-ində sabit xərcdir.
- **R-76** Plan: 10 000 kredit/ay (Ultra $100). Gündəlik pulsuz kreditlər büdcəyə daxil edilmir, bonus kimi izlənir.
- **R-77** Rəsmi qiymətlər (konfiqda versiyalanır): Veo 3.1 Lite 720p (Ultra): 5 kredit / 8 san generasiya; Omni Flash 1.2 360p: 1 kredit/san; 720p: 3 kredit/san; Omni 360p → 1080p upscale (≤10 san): 0 kredit.
- **R-78** 4 həftəlik plan: 320 klip × 8 san + 50% ehtiyat = 480 generasiya. Veo Lite 720p = 2 400 kredit; Omni 360p = 3 840; Omni 720p = 11 520 (limiti keçir, hər yerdə istifadə olunmur).
- **R-79** Kredit büdcəsi səviyyələri: ay, həftə, hissə, kadr. 130% qaydası kreditlərə də tətbiq olunur. Limit keçiləcəksə proses `PAUSED_CREDIT_APPROVAL` statusunda dayanır və Telegram-da təsdiq istənir.
- **R-80** Manual generasiya olduğu üçün faktiki istifadə istifadəçinin daxil etdiyi məlumat və ya qiymət cədvəli əsasında yazılır. Vaxtaşırı istifadəçi Flow-dakı balansı yazır, sistem fərqi reconcile edir.

## 12. Budget/Credit Exceeded Approval

- **R-85** Limit keçiləcəksə proses `PAUSED_BUDGET_APPROVAL` (AZN) və ya `PAUSED_CREDIT_APPROVAL` (kredit) statusuna keçir.
- **R-86** Telegram kartında: hansı mərhələ dayandırılıb; hansı səhnə/request problem yaradıb; planlaşdırılmış xərc; faktiki xərc; rezerv edilmiş xərc; növbəti əməliyyatın gözlənilən xərci; maksimum icazəli xərc; limitin neçə faiz aşılacağı; xərc artımının səbəbi; daha ucuz alternativlər; davam etmək üçün lazım olan əlavə büdcə.
- **R-87** Düymələr: Bu əməliyyata icazə ver · Mərhələnin büdcəsini artır · Daha ucuz model seç · Uğursuz səhnəni gözlət · Prosesi dayandır.
- **R-88** Manual approval yalnız təsdiqlənmiş əməliyyat və ya yeni müəyyən edilmiş büdcə üçün qüvvədədir. Bir approval gələcək limitləri ləğv etmir. Bütün manual override-lar audit log-da saxlanılır.

## 13. Checkpoint, idempotency, resume

- **R-90** Kiçik xəta heç vaxt bütün workflow-u sıfırdan başlatmır. Hər uğurlu əməliyyatdan sonra checkpoint saxlanılır (məs. ssenari hazırlandı, ssenari təsdiqləndi, storyboard hazırlandı, Scene 01 şəkli, Scene 02 şəkli, Scene 03 uğursuz → yalnız Scene 03 davam etdirilir).
- **R-91** Bütün uğurlu nəticələr dərhal persistent storage-də saxlanılır.
- **R-92** Hər job üçün unikal operation ID və idempotency key. Əməliyyatdan əvvəl yoxlanılır: əvvəllər icra olunubmu; nəticə storage-də varmı; təsdiqlənibmi; eyni əməliyyat hazırda davam edirmi; yenidən generasiya üçün istifadəçi icazəsi varmı.
- **R-93** GitHub Actions runner dayansa, növbəti runner vəziyyəti database-dən oxuyub son uğurlu checkpoint-dən davam edir.
- **R-94** Request göndərilib, amma nəticə alınmadan bağlantı kəsilibsə, eyni ödənişli request dərhal təkrarlanmır. Provider dəstəkləyirsə status yoxlanılır. Nəticə və xərc qeyri-müəyyəndirsə `NEEDS_RECONCILIATION`.
- **R-95** Telegram-da Resume düyməsi yalnız tamamlanmamış mərhələni davam etdirir. Təsdiqlənmiş asset-lər dəyişdirilmir.
- **R-96** Upstream material dəyişəndə yalnız ondan asılı downstream nəticələr yenidən hazırlanır.
- **R-97** Cost Controller, Credit Controller, checkpoint, idempotency və resume **ilk development mərhələsindən** arxitekturanın hissəsidir, sonradan əlavə edilmir.

## 14. Telegram Production Status

- **R-100** Hər yeni bölüm və ya Shorts istehsalına başlananda bir əsas Production Status Message yaradılır və avtomatik pin edilir. `message_id` və `chat_id` database-də saxlanılır.
- **R-101** Ümumi status üçün yeni mesaj göndərilmir: mövcud mesaj `editMessageText` ilə yenilənir.
- **R-102** Mesajda: serialın adı, Season ID, Episode ID, bölümün adı, başlama tarixi və saatı, hədəf müddət, planlaşdırılmış və tamamlanmış səhnə sayı, ümumi progress, cari, tamamlanmış, gözləyən və insan təsdiqi tələb edən mərhələlər, uğursuz əməliyyatlar, hər mərhələnin planlaşdırılmış və faktiki xərci, ümumi planlaşdırılmış və faktiki xərc, qalan büdcə, **Flow kreditləri (plan/faktiki/qalan)**, publish statusları, son yenilənmə vaxtı.
- **R-103** İkonlar: ✅ tamamlandı · 🔄 davam edir · ⏳ manual əməliyyat gözlənilir · ⚠️ xərc/kredit limiti · ❌ xəta · ⚪ başlamayıb · ⏸️ dayandırılıb.
- **R-104** Şəkil, video və approval sorğuları ayrıca mesajlarla göndərilə bilər, əsas status isə həmişə bir daimi mesajdadır.
- **R-105** Telegram yenilənməsi uğursuz olsa workflow dayanmır: status DB-də saxlanılır və növbəti uğurlu əməliyyatda sinxronlaşdırılır.
- **R-106** Bölüm tamamlananda status mesajı yekun hesabatı göstərir.
- **R-107** Telegram interfeysi Azərbaycan dilindədir. Bot yalnız sahibin chat-ına cavab verir.

## 15. Adaptive Crop (16:9 → vertical)

- **R-110** Rejimlər: **A FULL_VERTICAL_CROP** 9:16 (bir personaj, close-up, reaction) · **B FOUR_BY_FIVE** 4:5 (iki personajın yaxın dialoqu, medium) · **C TEN_BY_NINE** 10:9 (bir neçə personaj, geniş komediya situasiyası) · **D FULL_LANDSCAPE** 16:9 bütöv (establishing, geniş məkan, kəsilə bilməyən obyektlər).
- **R-111** Shorts bütün səhnələr üçün eyni crop nisbətinə məcbur edilmir. Bütün rejimlər 1080×1920 vertical canvas-da render edilir.
- **R-112** Boş sahələrdə yalnız: sadə tünd fon, orijinalın blur versiyası, minimal serial adı, subtitrlər. Görüntünü ağırlaşdıran dekor yoxdur.
- **R-113** Reframing nəzərə alır: face tracking, subject tracking, active speaker, vacib obyekt tracking, personajların kadrda hərəkəti, crop pəncərəsinin mövqeyi, hamar crop hərəkəti, platform safe area.
- **R-114** Avtomatik crop üzü, vacib əşyanı və ya əsas komediya hərəkətini itirirsə, alternativ (daha geniş) aspect ratio seçilir. Səbəbsiz sürətli crop hərəkəti yoxdur, səhnə daxilində crop mümkün qədər stabildir.
- **R-115** Hər səhnə üçün metadata: master aspect ratio, seçilmiş vertical rejim, crop koordinatları, crop keyframe-ləri, safe area, vacib subyektlər, vacib obyektlər, subtitr mövqeyi.
- **R-116** İstifadəçi crop preview-nu Telegram-da görüb təsdiqləyir. Crop düzəlişi yeni AI generasiyası tələb etmir, yalnız FFmpeg re-render.

## 16. Başlıq və description

- **R-120** Hər video üçün Azərbaycan dilində 3-4 alternativ qısa başlıq: təbii, insan yazısı kimi, aydın, maraq oyadan, süjetə uyğun; əsas zarafatı açmır; clickbait naminə yalan yoxdur.
- **R-121** 3-4 cümləlik təbii description: maraqlı giriş, əsas konflikt, maraq yaradır, lazım olsa təbii sualla bitir; reklam mətni kimi deyil; lazımsız emoji yox; az hashtag; hər videoda eyni şablon təkrarlanmır.
- **R-122** "AI", "süni intellekt", "AI-generated" sözləri başlıq və description-da yalnız həqiqətən lazım olanda. Texnologiya marketinq mövzusu deyil.
- **R-123** Platformanın məcburi sintetik kontent açıqlamaları yerinə yetirilir (YouTube: `containsSyntheticMedia`), gizlədilmir və yanlış məlumat verilmir.

## 17. Thumbnail

- **R-125** Maksimum sadə: bir əsas fokus; 1-2 personaj; aydın komik üz ifadəsi; sadə fon; təbii kontrast; lazımsız dekor, çoxlu ikon, parlaq effekt və böyük mətn yoxdur; ox və dairə yalnız həqiqətən lazım olanda; mətn varsa 2-4 söz; mətnsiz də işləyən kompozisiya; mobildə aydın.
- **R-126** Mümkün olduqda təsdiqlənmiş kadrlardan və ya video frame-lərdən hazırlanır. Əlavə generasiya yalnız material kifayət etmədikdə, ayrıca xərc limiti ilə.
- **R-127** Thumbnail-lər eyni görünmür: serial identikliyi qorunur, amma mövqe, ifadə, bucaq və əsas obyekt dəyişir.

## 18. Publishing

- **R-130** YouTube API audit və public icazələr tamamlanana qədər bütün videolar **PRIVATE** yüklənir.
- **R-131** Axın: final hazırlanır → istifadəçi Telegram-da təsdiqləyir → YouTube-a private upload → title, description, tags, thumbnail → upload statusu yoxlanılır → video ID DB-də → Telegram-a YouTube Studio linki → istifadəçi əl ilə public edir və ya schedule təyin edir.
- **R-132** Statuslar fərqləndirilir: UPLOADED_PRIVATE, WAITING_FOR_MANUAL_PUBLICATION, PUBLISHED_PUBLIC, SCHEDULED, PUBLISH_FAILED. Private upload public paylaşım kimi qeyd edilmir.
- **R-133** Sistem istifadəçinin icazəsi olmadan privacy-ni public etmir. Avtomatik public publishing gələcəkdə yalnız ayrıca konfiqla (`auto_public: false` default).
- **R-134** TikTok: public API təsdiqlənməyibsə platformanın rəsmi draft/private (SELF_ONLY) mexanizmi; yoxdursa video faylı Telegram-a.
- **R-135** Instagram: hazır 9:16 video, caption və hashtaglar Telegram-a göndərilir, paylaşım manualdır.
- **R-136** Platforma məhdudiyyətlərini keçmək üçün qeyri-rəsmi avtomatlaşdırma yoxdur.

## 19. İnfrastruktur xərci

- **R-140** Əsas prioritet minimum əməliyyat xərcidir. Repo public-dir ki, GitHub Actions limitsiz pulsuz olsun (D-25).
- **R-141** Heç bir xidmətdə avtomatik ödəniş yaranmamalıdır. Public repo-da sirlər yalnız Secrets-də, media yalnız private R2-də, loglarda şəxsi məlumat və xərc yoxdur.
- **R-142** Cloudflare (Worker, D1, R2) pulsuz limitləri izlənir, 80%-də xəbərdarlıq.

## 20. Final acceptance criteria

- **R-150** Bölüm yalnız bunlar ödənəndə tamamlanmış sayılır: bütün tələb olunan səhnələr var; hamısı təsdiqlənib; personaj və avtomobil continuity qorunub; video insan çəkilişinə mümkün qədər yaxındır; montaj axıcıdır;
  dialoq və subtitrlər düzgündür; 16:9 master hazırdır; tələb olunan 9:16 versiya hazırdır; crop-da əsas personajlar və hərəkətlər itməyib; thumbnail sadədir və təsdiqlənib; başlıq və description təsdiqlənib;
  xərclər (AZN və Flow kreditləri) hesablanıb; limit pozulmayıb və ya manual approval var; final istifadəçi tərəfindən təsdiqlənib; YouTube private upload tamamlanıb və ya hazırdır; Instagram və TikTok faylları təqdim edilib; Telegram status mesajı yekun vəziyyəti göstərir.

## 21. Personaj kimliyi, seçici bərpa və dağıdıcı olmayan redaktə (2026-12-19, D-34…D-37)

### 21.1 Daimi personajlar
- **R-160** Dörd daimi personaj var: `AKIF_USTA`, `SEYMUR`, `SHUPCHELNIK`, `ALEXANDER_DMITRIEV`. Təsdiqlənmiş vizual kimlik, bədən nisbətləri, xarakter və səs xüsusiyyətləri epizoddan epizoda qorunur. Reyestr: `series/akif-usta/characters.yaml` (kanon: `canon/characters.md`).
- **R-161** Akif Usta: boy 167 sm, qısa, enli çiyinli, dolu bədən; təbii baş-boyun duruşu; təsdiqlənmiş üz geometriyası və səs kimliyi. Seymur: boy 179 sm, Akifdən **dəqiq 12 sm** uzun, həddən artıq arıq, uzun əl-ayaq, dar çiyinlər; üz kimliyinin "sürüşməsi" yoxdur. Şupçelnik: təsdiqlənmiş pişik görünüşü və xasiyyəti, yalnız təbii pişik səsləri. Aleksandr (əsl adı Aleksandr Dmitriev; yerlilər onu səhv adlarla çağırır: İvan, Andrey, Saşa, "Bryukin Dramovich"): təsdiqlənmiş görünüş, xarakter və danışıq.
- **R-162** Çatışmayan daimi səs/görüntü referansları uydurulmur: təsdiqlənənə qədər `PENDING` qalır. Referansı `PENDING` olan personajın səsi süni yolla yaradılmır.

### 21.2 Müvəqqəti personajlar
- **R-163** Müştəri, qonaq, kuryer və s. daimi qeydiyyat tələb etmir, ssenariyə görə dinamik yaradılır (yaş, cins, görünüş, bədən, geyim, saç, səs tembri, xarakter, peşə dəyişə bilər). Onlar **epizod üzrə** kimlik referansı alır və epizod boyu eyni üz, geyim, səs və görünüşü saxlayır. Eyni müştərinin əlaqəsiz epizodlarda təkrarı xəbərdarlıqla bildirilir. Müvəqqəti personaj yalnız istifadəçinin açıq təsdiqi ilə daimi olur.
- **R-164** Danışıq təbii, axıcı Azərbaycan dilidir (ssenari başqa dil tələb etmirsə); türk tələffüzü, robot səsi və lazımsız daimi personaj yaratmaq yoxdur.

### 21.3 Seçici bərpa (selective regeneration)
- **R-165** Səhnənin bir komponenti pisdirsə, bütün səhnə **avtomatik yenidən yaradılmır**. Ayrıca düzəldilə bilən komponentlər: personaj səsi, danışıq ifadəsi, tələffüz, danışıq sürəti, səsdə emosiya, səs səviyyəsi, fon küyü, səs effektləri, lip-sync, görüntü, personaj kimliyi, kamera hərəkəti, səhnə müddəti, tam səhnə bərpası.
- **R-166** Təsdiqlənmiş komponentlər texniki imkan daxilində saxlanılır. Təsdiqlənmiş video bir personajın səsi pis olduğuna görə əvəz edilmir: video bərpası səs problemi üçün yalnız istifadəçinin açıq seçimi ilə edilir.
- **R-167** Yalnız səs düzəlişi: orijinal video, digər personajların səsi, fon səsi və effektlər saxlanılır; yalnız hədəf replikanın vaxt pəncərəsi dəyişir; yeni replika orijinal başlanğıc vaxtına, müddətinə, səviyyəsinə uyğunlaşdırılır, kənarlarda qısa crossfade; nəticədə audio-vizual sinxron yoxlanılır.
- **R-168** Yalnız səs dəyişəndə video yenidən kodlanmır (FFmpeg stream copy). Pulsuz lokal FFmpeg əməliyyatları ödənişli generasiyadan üstündür.
- **R-169** Fərdi danışan track-ları olduğu fərz edilmir. Yalnız qarışıq track varsa: replikanın pəncərəsi səssizləşdirilir və eyni yazının sakit hissəsindən götürülən room tone ilə doldurulur (keyfiyyət riski kimi göstərilir); açıq mənbəli ayırma aləti (Demucs, MIT) qiymətləndirilib, quraşdırılıb yoxlanana qədər istifadə olunmur. Replikalar üst-üstə düşürsə, mənbə səs yoxdursa və ya təmiz əvəz mümkün deyilsə, sistem səbəbi izah edir və alternativ təklif edir. Təsdiqlənmiş səs heç vaxt səssizcə pisləşdirilmir (pəncərədən kənar nümunələr bit-bərabər yoxlanılır).

### 21.4 Lip-sync
- **R-170** Əvəz səsi qəbul edilməzdən əvvəl yoxlanılır: danışığın başlanğıc və son vaxtı, müddət, təbii pauzalar, ritm, personaj üzrə sinxron.
- **R-171** Düzəliş ardıcıllığı: (1) yeni səsin ifadəsini təbii uyğunlaşdırmaq; (2) kiçik vaxt düzəlişi (ən çox ±6% temp, səsi "uzatmaq" yoxdur); (3) təsdiqlə yeni yalnız-səs dublu; (4) dəstəklənirsə lokal lip-sync; (5) yalnız təsirlənən kadrın bərpası; (6) son çarə kimi tam səhnə.
- **R-172** Qeyri-təbii səs uzatma və nəzərə çarpan vizual təhrif yoxdur. Hər ödənişli lip-sync əməliyyatı açıq təsdiq tələb edir.

### 21.5 Telegram
- **R-173** Hər səhnə kartında: preview, istehsal statusu, faktiki xərc və düymələr: ✅ Təsdiq · 🎙 Səsi dəyiş · 🗣 Tələffüz · 👄 Lip-sync · 🎭 Emosiya · 🔊 Səs · 🖼 Görüntü · ⏱ Vaxt · 🔄 Səhnəni yenidən · ✏️ Öz düzəlişim · ↩️ Əvvəlki versiya · ⏸ Pauza.
- **R-174** "Səsi dəyiş" yalnız seçilmiş səhnədəki personajları göstərir (+ "Digər"), sonra variantlar: kimlik qalsın/ifadə yenidən; tələffüz daha təbii; daha sürətli; daha yavaş; emosiya artsın; emosiya azalsın; müvəqqəti personajın səsini dəyiş; öz yazını göndər; öz göstərişin. Daimi personajın səs kimliyi yalnız ayrıca "icazə verirəm" düyməsi ilə (audit log-a yazılır) dəyişdirilə bilər.
- **R-175** Təbii dildə düzəlişlər Azərbaycan, ingilis və rus dillərində başa düşülür (məs. "Seymurun səsini dəyiş, görüntüyə toxunma", "Sadəcə son 2 saniyəni qısalt", "Əvvəlki versiyaya qayıt"). Başa düşülməyən istək təxmin edilmir: xüsusi istək kimi saxlanılır və düymələr təklif olunur.
- **R-176** Bot yalnız sahibin chat-ına cavab verir; Telegram xətası workflow-u dayandırmır (outbox).

### 21.6 Xərc
- **R-177** Hər düzəlişdən əvvəl göstərilir: səhnənin indiki xərci, düzəlişin təxmini xərci, tam bərpanın təxmini xərci, qənaət, qalan kredit, aylıq qalan büdcə, ödənişli xarici xidmət lazımdırmı.
- **R-178** Ən ucuz texniki qəbul edilən üsul seçilir; pulsuz lokal üsullar əvvəl. Xidmətin pulsuz olduğu yoxlanmadan fərz edilmir. Qiyməti bilinməyən üsul `UNKNOWN` göstərilir və icradan əvvəl istifadəçi maksimum məbləği təsdiqləyir.
- **R-179** Bütün büdcə qaydaları qüvvədədir: aylıq 250-300 AZN hədəf, 300 AZN sərt limit, 130% dayanma qaydası, avtomatik ödənişli təkrar yoxdur, eyni ödənişli sorğunun dublikatı yoxdur, uğursuz iş avtomatik yeni ödənişli generasiya yaratmır, hər ödənişli əməliyyat açıq təsdiqlə.

### 21.7 Higgsfield
- **R-180** Uğurlu istehsal testi (müşahidə, qiymət qaydası deyil): Higgsfield · Muse Video 2.0 · Generate · 9:16 · 10 san · 720p · 3 vizual + 2 audio referans · 10 kredit / 10 saniyəlik uğurlu generasiya.
- **R-181** Higgsfield-in yalnız-səs generasiyası, ayrıca danışan əvəzi, API, daimi səs klonu və lokal video redaktəsi yoxlanılana qədər **dəstəklənmir** sayılır (`UNVERIFIED`). Provider-dən asılı olmayan interfeyslər var: audio provider sonradan pipeline-ı yenidən yazmadan əlavə olunur. Higgsfield əsas video provider olaraq qalır. Ödənişli xidmət təsdiqsiz qoşulmur.

### 21.8 Versiyalar və asset-lərin qorunması
- **R-182** Səhnə səviyyəsində versiyalar: `EP01_SC03_V01` (orijinal), `_V02` (məs. Seymurun səsi), `_V03` (lip-sync) ... Hər versiyada: orijinal video, orijinal səs, dialoq mətni, personaj-replika xəritəsi, replika vaxtları, əvəz səsi, düzəliş tarixçəsi, generasiya parametrləri, provider və model, kredit sərfi, təsdiq statusu, aktiv versiya, əvvəlki versiyalar.
- **R-183** İstənilən mövcud əvvəlki versiyaya yeni generasiya xərci olmadan qayıtmaq olar (yalnız aktiv göstərici dəyişir).
- **R-184** Orijinal təsdiqlənmiş asset-lər heç vaxt üzərinə yazılmır və silinmir (DB trigger-ləri ilə qorunur). Yalnız səs düzəlişi yeni videonun surətini yaratmır: yeni versiya valideyn videosuna istinad edir.
- **R-185** Metadata mövcud D1 arxitekturasında, media fayllar təsdiqlənmiş storage-də (private R2, sha256 adı). Böyük media DB-də və Git-də saxlanılmır.

### 21.9 Gələcək: audio-first
- **R-190** İki istehsal rejimi: **Mode A** (indiki, üstün): birbaşa səs+video generasiyası, lazım olanda seçici düzəliş. **Mode B** (gələcək, opsional): hər personajın replikası ayrıca yaradılıb təsdiqlənir, sonra video ona sinxron edilir; Akif, Seymur, Aleksandr, müvəqqəti personajlar, fon, effektlər, musiqi üçün ayrıca track-lar.
- **R-191** Mode B avtomatik aktivləşdirilmir (`mode_b_enabled: false`). Keçid tövsiyəsindən əvvəl keyfiyyət, xərc, texniki imkan və provider imkanları müqayisə edilir. ElevenLabs və ya başqa ödənişli asılılıq yalnız zəruri olduqda və açıq təsdiqlə.

## 22. Zero-cost development, format, audio, Telegram, storage, montaj (2026-12-19, D-40…D-49)

Mənbə: istifadəçinin 2026-12-19 21:02 qərarları. Ziddiyyət olanda bu bölmə §1-§21-dən üstündür.

### 22.1 Development rejimi
- **R-200** Layihə **ZERO-COST DEVELOPMENT MODE**-dadır: ödənişli əməliyyat, real AI generasiyası, abunə, production deploy və kredit sərfi yoxdur. İnkişaf büdcəsi 0 AZN.
- **R-201** Bir mərhələ xarici asılılıq səbəbindən bloklananda layihə dayanmır: müstəqil mərhələlərə keçilir. Telegram/Cloudflare açarları gözlənilmədən əlaqəsiz modullar inkişaf etdirilir.
- **R-202** Hər mühüm mərhələdən sonra qısa Azərbaycan dilində hesabat: nə edildi, nə real test olundu, nə mock-dur, nə bloklanıb, test nəticələri, təhlükəsizlik tapıntıları, faktiki xərc, istifadəçinin manual işləri, növbəti müstəqil işlər, PR məlumatı.
- **R-203** Yeni PR-lər istifadəçinin təsdiqi olmadan birləşdirilmir; ayrıca branch və PR-lər.

### 22.2 Format
- **R-205** Format: **yalnız 16:9 landscape** (D-84). 9:16 Shorts və Adaptive Crop dayandırılıb, kod ehtiyat kimi qalır. Portrait və landscape üçün ayrıca generasiya **default olaraq söndürülüb**. Orijinal master fayllar dağıdıcı dəyişikliksiz saxlanılır.
- **R-206** Həftəlik model: 6 × 90 san gündəlik seriya + 2 × 90 san eksklüziv hissə + səkkiz hissədən yığılan 1 həftəlik tam epizod (~680 san, bir outro ilə) (D-84).
- **R-207** Uğurlu 9:16 Higgsfield testi yalnız aktyorluq, vizual stil, işıq və səs referansıdır; master format qərarını dəyişmir.
- **R-208** Tam istehsaldan əvvəl **ayrıca təsdiqlənən bir 16:9 generasiya testi** aparılır və onun portrait crop keyfiyyəti yoxlanılır. Test keçənə qədər format daimi kilidlənmir (`config/format.yaml: locked: false`).

### 22.3 Smart Adaptive Crop (Phase 6)
- **R-210** Lokal, pulsuz reframing mühərriki: aktiv danışana prioritet, üz aşkarlanması və personaj izləmə (texniki mümkün olduqca dörd daimi personaj, pişik daxil), dialoq vaxtlarına inteqrasiya, reaksiya kadrına prioritet.
- **R-211** Kamera hərəkəti hamar, idarə olunan pan/zoom; səbəbsiz qəfil hərəkət və danışanlar arasında daimi keçid yoxdur (minimum saxlama müddəti, hysteresis).
- **R-212** Qorunur: vacib üz ifadələri, headroom, vacib əllər, əşyalar və fiziki komediya; YouTube Shorts interfeys safe zone-ları.
- **R-213** Manual crop override, konfiqurasiya edilən crop keyframe-ləri, lazım olmayanda statik crop, iki personaj portrait kadra sığmayanda fallback strategiyaları (R-110 rejimləri B/C/D). Personajlar heç vaxt dartılmır və ya deformasiya olunmur.
- **R-214** Standart insan üz detektorlarının stilizə 3D personajları və pişiyi tapacağı fərz edilmir: aşkarlanma test olunur, tapılmayanda manual fallback (crop keyframe-ləri) və ya hərəkət/saliency əsaslı fallback.
- **R-215** Bütün gələcək Higgsfield promptlarında ikili format kompozisiya təlimatı var. İki əsas personaj landscape kadrın əks kənarlarına qoyulmur.

### 22.4 Audio arxitekturası
- **R-220** Dağıdıcı olmayan multitrack audio. Məntiqi track-lar: `AKIF_VOICE`, `SEYMUR_VOICE`, `ALEXANDER_VOICE`, `CUSTOMER_01`, `CUSTOMER_02`, `OTHER_CHARACTERS`, `ROOM_TONE`, `AMBIENCE`, `SFX`, `MUSIC`, `ORIGINAL_MIX`.
- **R-221** Orijinal generasiya olunmuş video və səs saxlanılır. Ayrıca track yoxdursa mənbə açıq şəkildə `MIXED_AUDIO` kimi qeyd olunur; provider bir qarışıq fayl qaytaranda ayrıca personaj track-ları varmış kimi göstərilmir.
- **R-222** Dəstək: ayrıca replika əvəzi, ayrıca səs səviyyəsi, replika vaxtının dəyişməsi, fon səsinin qorunması, crossfade, normallaşdırma, küy azaltma, mümkün olduqca room tone bərpası, orijinal səsə qayıtma, personaj üzrə audio versiya tarixçəsi, avtomatik audio keyfiyyət yoxlaması.
- **R-223** Demucs və ya digər pulsuz lokal ayırma alətləri yalnız opsional fallback-dır. Üst-üstə düşən səslərin mükəmməl ayrılması vəd edilmir.
- **R-224** Üç sinxronizasiya fərqləndirilir: (1) səs müddəti, (2) zaman xəttində yer, (3) faktiki fonem-ağız vizual sinxronu. Sıfır ms müddət fərqi vizual lip-sync sübutu kimi göstərilmir. Vizual lip-sync yoxlanıla bilmirsə `HUMAN_REVIEW_REQUIRED` qeyd olunur.

### 22.5 Personajlar
- **R-230** Fiziki continuity: Akif 167 sm, qısa, dolğun, enli çiyinli; Seymur 179 sm, arıq, uzun əl-ayaqlı, Akifdən 12 sm uzun. Orijinal reference sheet-lər qorunur; kimlik sürüşməsinin qarşısı alınır; baş-boyun düzgün birləşməsi və danışarkən/profil dönüşündə üz həndəsəsi qorunur.
- **R-231** `AKIF_VOICE` və `SEYMUR_VOICE` Higgsfield söhbətində var, öz storage-imizdə ayrıca qeydiyyat tələb edir; yoxlanana qədər fiziki mövcud sayılmır. `ALEXANDER_VOICE` daimi referansı PENDING.
- **R-232** Müştərilər default olaraq müvəqqətidir: görünüş epizoddan epizoda dəyişə bilər, daimi sheet tələb olunmur (təşviq olunana qədər). Eyni epizod daxilində vizual və səs continuity saxlanılır. Müştəri səsləri təbii, axıcı, danışıq tərzində.
- **R-233** Bütün Azərbaycan dialoqu təbii Azərbaycan tələffüzü ilə; türk tələffüzü və robotik ifa yoxdur.

### 22.6 Telegram Control Center (Phase 2 tamamlanması)
- **R-240** Bir pin edilmiş canlı status mesajı, avtomatik yenilənir (yeni mesaj yox, `editMessageText`): epizod, mərhələ, cari səhnə, tamamlanmış/qalan səhnələr, təxmini və faktiki xərc, aylıq qalan büdcə, qalan provider kreditləri.
- **R-241** Əməliyyatlar: təsdiq/rədd, Pause/Resume, Cancel, uğursuz addımı Retry, əvəz səs yükləmə, Higgsfield videosunu yükləmə, faktiki kredit sərfini qeyd etmə, əvvəlki təsdiqlənmiş versiyaya qayıtma, düzəlişdən əvvəl/sonra preview, səs düzəlişi üçün personaj seçimi, bərpa üçün səhnə seçimi, xəta detalları, istehsal tarixçəsi.
- **R-242** iPhone/iPad üçün minimal interfeys, lazımsız bildiriş yoxdur.
- **R-243** Köhnəlmiş təsdiq düymələri əsas istehsal vəziyyəti dəyişən kimi dərhal etibarsız olur (14 günlük müddət bitməsə də).
- **R-244** Callback-lər idempotentdir: dublikat təsdiq, dublikat iş və dublikat xərc yaranmır.

### 22.7 Asset storage (Phase 3)
- **R-250** R2 storage adapteri yazılır, amma heç bir ödənişli xidmət aktivləşdirilmir; development və test üçün lokal adapter qalır.
- **R-251** Saxlanılır: personaj, səs və məkan referansları, epizod asset-ləri, orijinal footage, audio stem-lər, səhnə versiyaları, təsdiqlənmiş master-lər, final export-lar. Bütövlük yoxlaması (sha256), dublikat aşkarlanması, metadata, təhlükəsiz təmizləmə siyasəti, təsdiqlənmiş və orijinal asset-lərin qorunması.
- **R-252** R2 aktivləşdirilməzdən əvvəl ayrıca hesabat: pulsuz limitlər, ödəniş üsulu tələbi, təxmini istifadə, saxlama siyasəti, mümkün xərclər. R2 istifadəçinin təsdiqi olmadan aktivləşdirilmir.
- **R-253** Telegram fayl ötürmə limitləri yoxlanılır; limitdən böyük video üçün fallback var.

### 22.8 Montaj (Phase 5)
- **R-260** Lokal FFmpeg montaj: səhnə yığımı, dəqiq kadr/səs vaxtı, qəsdən komediya pauzalarını silmədən sükut idarəsi, Azərbaycan subtitrləri (düzgün Unicode: ə, ğ, ı, ö, ş, ü, ç), konfiq edilən və opsional subtitr stili, fon musiqisi, SFX, room tone, ducking, keçidlər, reaksiya pauzaları, export yoxlaması, final QC, landscape master və portrait Shorts export.
- **R-261** Təbii komediya ritmi qorunur; lazımsız keçid, həddindən artıq zoom və şişirdilmiş effekt yoxdur. Yalnız mövcud icazəli və ya lisenziyalı lokal test media; ödənişli test asset-i yaradılmır.

### 22.9 İstehsal paketi generatoru
- **R-270** Hər səhnə paketi: Episode ID, Scene ID, müddət, personaj/məkan/səs referansları, dəqiq Azərbaycan dialoqu, aktyorluq, üz ifadələri, kamera bucağı və hərəkəti, işıq, personajların yerləşməsi, ikili format kadr təlimatı, neqativ məhdudiyyətlər, əvvəlki və növbəti səhnə continuity-si, gözlənilən model, gözlənilən kredit, bərpa şərtləri.
- **R-271** Hər səhnənin final promptu **bir kopyalanan mesaj** kimi verilir; lazımsız TXT faylları və hissələrə bölünmüş promptlar yoxdur.
- **R-272** Müşahidə olunan konfiqurasiya (tarixi qiymət, zəmanət deyil): Higgsfield Muse Video 2.0 · Generate · 10 san · 720p model-controlled · 3 şəkil + 2 səs referansı · 10 kredit. Higgsfield generasiyası etibarlı, rəsmi və ayrıca təsdiqlənmiş inteqrasiya olana qədər manualdır.

### 22.10 Cost Controller əlavələri
- **R-280** Mövcud bütün qaydalar qalır (R-179). Əlavə: uğursuz ödənişli generasiyalar izlənir; faktiki xərc təxminidən ayrı izlənir; promo kreditlər ayrıca izlənir; retry-dan dublikat ödəniş yoxdur; büdcə vəziyyəti crash/restart-dan sonra qorunur.
- **R-281** Sərt limit heç vaxt admin təsdiqi, retry, paralel iş və ya provider fallback ilə keçilmir. Avtomatik abunə, avtomatik kredit alışı, avtomatik ödənişli bərpa, xərcli avtomatik provider fallback yoxdur.

### 22.11 Metadata və thumbnail (Phase 7)
- **R-290** Lokal, pulsuz hazırlıq: Azərbaycan dilində epizod və Shorts başlıqları, description, hashtag, tag, thumbnail üçün kadr seçimi, thumbnail mətn təklifləri, publish metadata, epizod nömrələnməsi. Təbii insan dili; public mətnlərdə lazımsız AI sözləri yoxdur, platformanın məcburi açıqlamaları qorunur (R-122, R-123).

### 22.12 Publishing hazırlığı (Phase 8)
- **R-295** YouTube inteqrasiya arxitekturası Google hesabı qoşulmadan: OAuth konfiq şablonu, default private upload, açıq təsdiqsiz public yoxdur, metadata preview, thumbnail seçimi, dublikat upload qarşısı, upload bərpası, publish status izləmə. Development-də mock.

### 22.13 GitHub və təhlükəsizlik
- **R-300** Sirr commit olunmur, private asset açılmır, loglarda həssas məlumat yoxdur, lazımsız Actions istifadəsi yoxdur, workflow-ların vaxt limiti var, production deploy təsdiqlə idarə olunur, testlər sintetik və ya icazəli lokal fixture-larla işləyir, etibarsız PR-lərə production sirləri verilmir.

### 22.14 End-to-end dry run
- **R-310** Bütün pulsuz işlərdən sonra mövcud icazəli footage və mock provider-lərlə tam simulyasiya: epizod → Brief → ssenari → səhnə planı → büdcə təsdiqi → generasiya paketi → manual footage qəbulu → keyfiyyət yoxlaması → seçici düzəliş → montaj → Adaptive Crop → metadata → private publish simulyasiyası.
- **R-311** Xəta ssenariləri: səs referansı yoxdur, video faylı yoxdur, etibarsız Telegram callback, dublikat təsdiq, uğursuz generasiya, kəsilmiş workflow, büdcə aşımı, gözlənilməz kredit sərfi, yanlış media müddəti, personaj kimliyi uyğunsuzluğu, uğursuz səs əvəzi, uğursuz upload, restart-dan sonra Resume.
- **R-312** Mock inteqrasiyalar production-ready kimi təqdim edilmir.

### 22.15 İstehsal yaddaşı və keyfiyyət sistemi (istifadəçi, 2026-12-29, D-86)
- **R-320** Hər problem üçün saxlanılır: təsvir, seriya və klip, səbəb və onun nə qədər dəqiq olduğu, düzəliş, nəticə, uğurlu prompt, uğursuz prompt, məcburi qayda, təkrarın qarşısını alan yoxlama. Uğursuz yanaşma qayda kimi yazılmır.
- **R-321** Yaddaş hər verdikt, düzəliş və istifadəçi rəyindən sonra avtomatik yenilənir.
- **R-322** Hər generasiyadan əvvəl məcburi yoxlama: kanon, qaydalar, səhnəyə uyğun keçmiş səhvlər, uğurlu nümunələr, prompt, referanslar, fiziki mümkünlük, dialoqun müddəti. Yalnız səhnəyə uyğun qaydalar tətbiq olunur. Keçməyibsə kredit rezerv olunmur.
- **R-323** Hər klip montajdan əvvəl PASS, FIX və ya FAIL alır. Yoxlanmayan meyar yoxlanmış kimi göstərilmir.
- **R-324** Yeni versiya köhnəsi ilə müqayisə edilir; daha yaxşı deyilsə, köhnəsi qalır.
- **R-325** Təsdiqlənmiş kadr və pulsuz düzələn klip üçün yenidən ödənilmir; uğursuz prompt dəyişmədən göndərilmir; limitdə dayanılır; planlaşdırılmış və faktiki xərc müqayisə olunur.
- **R-326** Yeni söhbət bu sistemi `CLAUDE.md`, `akif-production` skill-i və kodun özü vasitəsilə tətbiq edir.
- **R-327** Hər klipin kartı World State Lock-dan keçir: unikal ID, tək təsvir, maşının öz tərəfləri, mövqe və kamera ziddiyyətləri, danışanın üzü, montaj aralığı (D-89).
- **R-328** İlk kreditdən əvvəl bütün seriyanın pulsuz animatic-i hazırlanır və baxılır (D-89).

### 22.16 Kadr spesifikasiyası və davamlılıq (istifadəçi, 2026-12-29, D-87)
- **R-330** Hər klipin texniki kartı: məqsəd, seriyadakı saniyələri, qonşu kliplər, səhnənin vəziyyəti, kamera, işıq, səslər, başlanğıc və son vəziyyət. Naməlum ölçü uydurulmur.
- **R-331** Hərəkətlər, pauzalar və dialoq saniyə-saniyə planlaşdırılır, boş saniyə qalmır.
- **R-332** Davamlılıq: klipin sonu növbətinin başlanğıcıdır, səbəbsiz fərq bloklanır. 180 dərəcə qaydası və hərəkətin istiqaməti hesablanır.
- **R-333** Fizika: təmas, çəki, təkərlər, asqı, əllər, maye, külək. Mürəkkəb avtomobil texnikası generasiyadan əvvəl ayrıca yoxlanır.
- **R-334** Dialoq: kim, nə vaxt, hansı duyğu və temp, hara baxır, qalanlar səssiz nə edir.
- **R-335** Prompt kartdan yaranır. Bütün seriyanın kartları uyğun olmadan kredit rezerv olunmur.
- **R-336** Klipdən sonra hər planlaşdırılmış an və hər birləşmə ayrıca yoxlanır; səhvin saniyəsi, səbəbi və düzəliş üsulu yazılır. Hazır videoda hər kəsim yoxlanır, açıq səhvlə video təqdim edilmir.
- **R-337** Ümumi qaydalar bir seriyaya aid qaydalardan ayrı saxlanılır.
