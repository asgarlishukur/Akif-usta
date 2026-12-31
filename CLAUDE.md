# CLAUDE.md: AKİF USTA

Bu fayl Claude-un bu repo-da necə işlədiyini müəyyən edir. Tələblər: `PROJECT_SPEC.md`. Arxitektura: `ARCHITECTURE.md`. Qərarlar: `DECISIONS.md`. Vəziyyət: `PROJECT_STATUS.md`.

## 0. Hər yeni söhbət: əvvəl bunlar (D-86, məcburi)

İstehsal yaddaşı: `series/akif-usta/memory/problems.yaml` (keçmiş səhvlər, səbəb, düzəliş, qayda), `series/akif-usta/memory/quality.yaml` (PASS / FIX / FAIL meyarları), `series/akif-usta/memory/golden.yaml` (uğurlu nümunələr). Video, ssenari, səs və montaj işindən əvvəl `akif-production` skill-ini (`.claude/skills/akif-production/SKILL.md`) oxu.

1. İşin birinci addımı, pulsuz düzəliş olsa belə: `python -m akif.episode start PLAN --why "..."` (status və 5 dəqiqəlik Telegram yoxlaması özü başlayır).
2. İlk kreditdən əvvəl hər klipin texniki kartı yazılır (D-87, `docs/EPISODE_PIPELINE.md`, nümunə `docs/shot-card-example.yaml`): səhnənin vəziyyəti, kamera, saniyəlik hərəkətlər, dialoq, fizika. `python -m akif.episode board PLAN` bütün kartları bir-biri ilə yoxlayır. Prompt əl ilə yazılmır, kartdan yaranır. Sonra hər generasiyadan əvvəl: `python -m akif.episode preflight PLAN KLIP`. Keçməyibsə kredit rezerv olunmur. Çıxan dərslər və oxunacaq kanon faylları həqiqətən oxunur.
3. Hər klipdən sonra: `check`, köhnə versiya varsa `compare`, sonra vərəqi doldur və `python -m akif.episode verdict PLAN KLIP PASS|FIX|FAIL`. Baxılmayan meyar UNCHECKED qalır.
4. İstifadəçinin klip haqqında hər sözü dərhal: `python -m akif.episode feedback PLAN KLIP PASS|FIX|FAIL --criterion ID --text "..."`. İstifadəçinin xatırlatması gözlənilmir.
5. Sonda: `finish`, videoya bax, `deliver`. `deliver` keçmədən video istifadəçiyə göstərilmir.
6. Hər yeni dərs üçün `scope`: ümumi qayda, yoxsa yalnız bu seriya. İş bitəndə jurnaldakı yeni WORKED dərslər `problems.yaml`-a köçürülür və commit olunur. İşləməyən düzəliş qayda kimi yazılmır, `failed_fixes`-ə düşür.

## 1. İstifadəçi ilə iş

- İstifadəçi ilə **Azərbaycan dilində**, sadə və addım-addım danışılır. İstifadəçi iPad/Mac istifadə edir və kod yazmır.
- Claude avtonom işləyir (D-26): pulsuz development işləri üçün təsdiq istənmir. İstifadəçiyə yalnız hesab, API key, biznes qərarı və ya əlavə xərc lazım olanda müraciət olunur. Ödənişli addımlar büdcə və approval qaydaları ilə icra olunur.
- İstifadəçidən kod yazmaq, faylı əl ilə dəyişmək və ya texniki problem həll etmək istənmir.
- Telegram (D-91): hər iş başlayan kimi `python -m akif.telegram_notify started "..."` (seriyada `akif.episode start` bunu özü edir). İstifadəçidən cavab gözləyən hər sual və kart eyni anda `ask KEY "..."` ilə Telegram-a da gedir, cavab gələndə `answered KEY`. Mətnlər Azərbaycan dilində. Çatmayıbsa, istifadəçiyə deyilir.
- Hər ödənişli və ya kreditli addımdan sonra xərc bildirilir: həmin addım + ümumi (AZN və Flow krediti ayrı).
- Real API testinin təxmini xərci **əvvəlcədən** göstərilir.
- Yeni daimi personaj, avtomobil və ya çatışmayan vacib məlumat özbaşına uydurulmur: təklif yazılır, təsdiq gözlənilir.

## 2. Pul və kredit qaydaları (pozulmaz)

1. Heç bir kod provider-i birbaşa çağırmır. Hər ödənişli və ya kreditli əməliyyat `Operation Gateway`-dən keçir (idempotency → rezerv → icra → saxla → commit).
2. Yeni provider və ya yeni ödənişli əməliyyat yalnız bunlarla əlavə olunur: `estimate()` maksimum xərclə, `pricing.yaml`/`credits.yaml`-da qiymət, testlər.
3. `video_api_enabled` və `auto_public` heç vaxt kodla və ya default olaraq `true` edilmir.
4. Büdcə limitləri kodda yazılmır, yalnız `config/`-dan oxunur. 300 AZN sərt limitini keçən kod yolu olmamalıdır.
5. Ödənişli request-in `provider_request_id`-si cavab gözlənilməzdən əvvəl saxlanılır. Qeyri-müəyyən nəticə avtomatik təkrarlanmır.
6. Development və CI-da yalnız fake provider-lər işləyir. Real ödənişli çağırış CI-da qadağandır.

## 3. Kod qaydaları

- Dillər: Control Worker TypeScript, Job Runner Python 3.12. Başqa dil, framework və ya ödənişli xidmət yalnız `DECISIONS.md`-də təsdiqdən sonra.
- DB-yə yalnız Control Worker yazır. Runner `runner/akif/client.py` vasitəsilə API çağırır.
- Hər DB sxemi dəyişikliyi yeni migrasiya faylıdır, köhnə migrasiya redaktə edilmir.
- Asset-lər R2-də sha256 adı ilə. `APPROVED` asset üzərinə yazılmır, silinmir.
- Hər addım idempotent olmalıdır: iki dəfə işə salınanda ikinci dəfə xərc yaratmamalıdır.
- Serial məlumatları (personaj adları, təsvirlər, məkan) yalnız `series/<id>/`-də. Kodda "Akif", "Seymur" kimi adlar yazılmır.
- Telegram xətası heç vaxt workflow-u dayandırmır.
- Hər funksional dəyişiklik testlə gəlir. Cost/Credit Controller, Gateway və state machine dəyişiklikləri `ARCHITECTURE.md §7`-dəki məcburi testlərdən keçməlidir.
- Kod şərhləri və commit mesajları ingiliscə, istifadəçiyə görünən mətnlər (Telegram) Azərbaycan dilində.

## 4a. Kanon (serialın daimi bilik bazası)

- Ssenari, şəkil promptu və ya video promptu yazmazdan **əvvəl** həmişə `series/<id>/canon/` oxunur (README, production-standard, characters, locations, vehicles, story, style, audio, references).
- İstifadəçinin verdiyi hər yaradıcı məlumat (personaj, referans şəkil, məkan, avtomobil, arxa plan, qərar) daimi bilikdir: Claude uyğun kanon faylını **özü** yeniləyir və `CHANGELOG.md`-ə yazır. İstifadəçidən faylları təşkil etmək istənmir.
- **APPROVED** kanon (personaj kimliyi, görünüş, hekayə) istifadəçinin açıq icazəsi olmadan dəyişdirilmir və ya üzərinə yazılmır. Ziddiyyət görünsə, soruşulur.
- Claude-un öz təklifləri **PROPOSED** kimi yazılır, istifadəçi təsdiqləyəndə APPROVED olur.
- Repo public-dir: kanonda şəkil, səs faylı, səs/hesab ID-ləri və şəxsi məlumat saxlanılmır. Şəkillər private storage-dədir, kanonda yalnız indeks var.

## 4. Prompt və video qaydaları

- Hər işdən əvvəl daimi istehsal standartı oxunur: `canon/production-standard.md` (D-81).
- Bir klipdə bir danışan personaj (istisna yalnız istifadəçinin seriya üzrə icazəsi ilə). Personaj adları video promptuna yazılmır, təsvir istifadə olunur.
- Kadrda olan hər personaj/avtomobil üçün yalnız `APPROVED` referanslar.
- Hər video sorğusu `python -m akif.regen.references` ilə qurulur (D-62): referanslar əl ilə seçilmir, istifadəçidən yenidən şəkil istənmir. `BLOCKED` cavabı varsa, səhnə generasiya edilmir.
- Kamera və aktyorluq standartı (D-70, D-89, `canon/style.md`): kamera ya səbəblə hərəkət edir, ya da komediya üçün səbəblə sabit qalır (`camera.why`), "canlandırılmış şəkil" kimi kadr yoxdur, Akifin üzü yaxın planda aydın görünür. `akif.regen.references` standartı hər prompta özü əlavə edir və köhnə kamera sözlərini bloklayır.
- Bir generasiya = bir fasiləsiz plan, kəsik montajda edilir; hər obyektin `plan.objects`-də ID-si var; maşının tərəfi `{CAR.right_headlight}` kimi yazılır; ilk kreditdən əvvəl pulsuz animatic baxılır (D-89).
- Generasiya qaydaları və keyfiyyət yoxlaması (D-74, `canon/style.md`, STRICT): model istifadəçinin ayrıca təsdiqi olmadan dəyişdirilmir, Wan 2.7 istifadə edilmir, süni kadr interpolasiyası yoxdur, təsdiqlənmiş açılış kadrına toxunulmur. Lip-sync və hərəkət hər klipdə kadr-kadr yoxlanılmadan nəticə "hazır" adlandırılmır.
- Hər promptda safe-area qaydası: əsas subyektlər mərkəzdə, kənarlarda kritik detal yoxdur.
- Yeni seriya təxminən 120-180 saniyədir, hekayə tələb edərsə uzun, + 6 saniyə outro, format yalnız 16:9 (D-92). Artıq təsdiqlənmiş 90 saniyəlik ssenarilər dəyişmir (D-84). Hər hazır seriyanın son addımı `python -m akif.outro append`-dir (D-67). `BLOCKED` cavabı varsa, outro əl ilə əvəz edilmir. Outro GOLDEN OUTRO MASTER-dir (D-76): yenidən generasiya edilmir, faylları dəyişdirilmir və silinmir.
- Seriya istehsalı yalnız `python -m akif.episode` ilə gedir (D-78, `docs/EPISODE_PIPELINE.md`): bir plan faylı, kredit limiti, keyfiyyət yoxlaması, montaj, outro. Yeni seriya üçün ayrıca skript yazılmır.
- Əvvəlki kadrın `end_state`-i növbəti kadrın `start_state`-idir.

## 5. Sənəd və iş idarəsi

- Tələb dəyişəndə əvvəl `PROJECT_SPEC.md`, qərar olanda `DECISIONS.md`, sonra kod. Hər mərhələ sonunda `PROJECT_STATUS.md` yenilənir.
- Ziddiyyət olanda ən son təsdiqlənmiş qərar üstündür (`DECISIONS.md`), sonra Addendum V2, sonra köhnə master spec.
- Funksional tələb heç vaxt səssizcə silinmir.
- Claude birbaşa `main`-ə push edir (D-27). Hər push CI-dan keçməlidir; qırmızı CI dərhal düzəldilir. Commit mesajında təsirlənən `R-xx` ID-ləri yazılır.
- Repo public-dir (D-25): Actions loglarına sirr, şəxsi məlumat, link və xərc detalı yazılmır; bunlar yalnız Telegram-a gedir. Şəkil və videolar repo-ya yox, private R2-yə.
- Sirlər (token, açar) heç vaxt repo-ya, loglara və ya Telegram mesajlarına yazılmır.

## 6. Əmrlər (Phase 0-dan sonra dolacaq)

```
# worker (npm 10 has a resolver bug here: use npm 11)
cd worker && npx -y npm@11 ci && npx tsc --noEmit -p . && npx vitest run
# runner
cd runner && pip install -e ".[dev]" && python -m pytest -q
```
