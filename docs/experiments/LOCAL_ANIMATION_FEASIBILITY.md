# Lokal personaj animasiyası: texniki mümkünlük (Phase 0 + Phase 1)

Tarix: 2026-12-26 · Branch: `experiment/local-animation-engine` (`main` = `0abac98`-dən) · Status: **araşdırma bitdi, pilot üçün təsdiq gözlənilir**
Xərc: 0 AZN, 0 kredit. Production kodu, kanon və asset-lər dəyişməyib; bu branch-də yalnız bu sənəd əlavə olunub.

Nişanlar: **[ÖLÇÜLDÜ]** bu araşdırmada işə salınıb · **[MƏNBƏ]** repo və ya rəsmi səhifədə oxunub · **[QİYMƏT]** mühəndis rəyi, sübut deyil.

## 1. Nəticə

1. **Tövsiyə: A yanaşması, avtomatik 2.5D "canlı kadr" mühərriki.** Hər plan üçün bir hazır kadr + audio + ssenari göstərişi verilir. Sistem personajı özü kəsir, üz nöqtələrini özü tapır, göz, qaş, ağız, baş, nəfəs və kameranı kodla hərəkət etdirir. 3D model və əl ilə rig yoxdur.
2. **"50 fərqli Jeep" tələbi:** A-da 50 Jeep = 50 şəkil, 0 model. Maşın şəkildən qatlara ayrılır (kuzov, təkər, fon). Eyni maşının başqa bucağı lazımdırsa, həmin bucaqdan yeni şəkil lazımdır.
3. **A hər səhnəni əvəz etmir.** Dialoq, reaksiya, mimika və sakit planlar üçün uyğundur. Yerimə, tam dönmə, əşyanı əldən-ələ vermək, açarla bolt açmaq kimi planları inandırıcı edə bilməz. Gözlədiyim yekun qərar **HYBRID**-dir **[QİYMƏT]**; bunu pilot təsdiqləməli və ya təkzib etməlidir.
4. **Şəkil + ssenari + audiodan tam sərbəst hərəkət** yalnız generativ modellə mümkündür. Bunun lokal, klip başına pulsuz variantı var (C yanaşması), amma "yeni generativ video modeli olmadan" qaydasına ziddir. Ona görə pilota daxil edilmir, ayrıca qərar kimi göstərilir.
5. **Arxivdə Higgsfield klipi yoxdur.** Su pompası səhnəsi var, amma Veo ilə yaradılıb. Phase 6-dakı Higgsfield müqayisəsi üçün mövcud 9:16 test klipi yüklənməlidir; yoxdursa, müqayisə Veo klipi ilə aparılacaq və belə də adlandırılacaq.

## 2. Phase 0: mövcud sistemin auditi

### 2.1 Kodun yeri
| Yer | Vəziyyət |
|---|---|
| `main` | Gateway, Cost/Credit Controller, approvals, Telegram səhnə kartları, seçici bərpa, FFmpeg səs əvəzi, CI |
| PR #2 (açıq) | audit düzəlişləri, açarların quraşdırılması, imkanlar xəritəsi |
| PR #3 (açıq, #2-nin üstündə) | Telegram Control Center, montaj, Adaptive Crop, multitrack audio, storage, paketlər, dry run |
| PR #4 (açıq) | D-50 yaradıcı istiqamət |

`AGENTS.md` yoxdur. Montaj və Adaptive Crop `main`-də deyil, PR #3-dədir. Pilot onları oxuyub çağıra bilər, amma PR-lar birləşdirilməyincə inteqrasiya `main`-də yoxlana bilməz.

### 2.2 Komponentlər
| Komponent | İndi | Lokal provider üçün |
|---|---|---|
| Operation Gateway (`worker/src/gateway.ts`, `runner/akif/gateway.py`) | idempotency, lease, checkpoint, `submit/poll` interfeysi | **Dəyişmədən.** Render = `est_azn=0, est_credits=0` olan əməliyyat; eyni input → `cached` |
| Cost/Credit Controller | atomic rezerv, 130%, 250/300 | **Dəyişmədən.** 0 məbləğdə rezerv yaranmır |
| Approval, Telegram kartları | token, audit, səhnə kartı | **Dəyişmədən** (simulyasiya); canlı bot hələ yoxdur |
| D1 sxemi | `scene_versions.provider/model/params` sərbəst sahələrdir | **Dəyişmədən**, migrasiya lazım deyil |
| Seçici bərpa (`worker/src/regen/planner.ts`) | video bərpası yalnız `higgsfield_video` | Seçim üçün **sonradan kiçik əlavə** lazımdır: `local_animation` capability, default `UNAVAILABLE` |
| `runner/akif/regen/ffmpeg.py`, `replace.py` | səs çıxarma, sinxron yoxlaması, remux | **Dəyişmədən** |
| Montaj, QC, Adaptive Crop, storage (PR #3) | 1920×1080, 24 fps, -16 LUFS; YuNet üz detektoru | **Dəyişmədən**, PR #3-dən sonra |
| Higgsfield workflow | manual: paket → istifadəçi → klip | **Toxunulmur** |
| CI | Worker vitest, Runner pytest | **Dəyişmədən** + yeni testlər |

Diqqət: `config/model_policy.yaml` və spec-in bəzi hissələrində hələ Flow adları qalıb, halbuki D-30 yalnız Higgsfield deyir. Bu işdə dəyişdirilmədi.

### 2.3 Vizual və səs materialı
- **Təsdiqlənmiş:** Akif v2 və Seymur v2 sheet-ləri (hər biri 4 bədən bucağı + 4 üz ifadəsi), kadrlar k02, k04, k11, k21, dükan interyeri. Hamısı 1672×941.
- **Su pompası səhnəsi (Veo, 720p, 24 fps):** P09 əllər və pompa, P10 pompanın verilməsi, P11 Seymur danışır, P12 müştəri, P13 pişik, P14 Akif danışır, P15 üçlü plan. P15-də yanlış danışan qüsuru qeyd olunub, istifadə edilməyəcək.
- **Səs:** P11 və P14-ün öz səsi pilota yarayır. Kanonda bütün daimi səs referansları hələ `PENDING`-dir; yeni səs yaradılmayacaq.
- Sheet-dəki bədən fiqurunun hündürlüyü təxminən 500 pikseldir: geniş plan üçün bəs edir, 1080p yaxın plan üçün etmir.

## 3. Phase 1: verilmiş 5 repo

| Repo (commit, tarix) | Nədir | Render | Personaj imkanı | Lisenziya | Qərar |
|---|---|---|---|---|---|
| `lemomo-ai/lemo-opuscar` (`439b98a`, 2026-11-26) | 99 kod-film üslubu | Playwright, JPEG kadr → FFmpeg (`core/render/video.mjs`) | Kodla çəkilən cizgi personajlar; iki-sümüklü IK (`styles/instruction-manual/demo/rig.js`) | **Qarışıq:** kod MIT; bütün `.md` **CC BY-NC**; filmlər CC BY 4.0; şrift, musiqi, data ayrıca; Clawd istisna | Yalnız ideya. `.md` təlimatları pipeline-a daxil edilmir |
| `feitangyuan/onetake` (`10ca725`, 2026-12-03) | məhsul/UI motion filmləri | HTML → brauzer → FFmpeg | yoxdur | **PolyForm Noncommercial**; kommersiya üçün ödənişli Pro | **İstisna** |
| `pyang5166/gbro-collage-broll` (`a1a4ee2`, 2026-07-15) | kağız kollaj B-roll | Gemini/Veo API (`scripts/generate_video.py`), `GEMINI_API_KEY` tələb edir | yoxdur | MIT | Yalnız ideya: metafora → kadr → video, hər addımda təsdiq |
| `JohnHeibel/ClaudeAnimationBase` (`0ac8bf2`, 2026-09-24) | bir personajın p5.js kiti (~1200 sətir) | Puppeteer, davam etdirilə bilən kadr render (`render.mjs`) | emosiya preset-ləri, göz, ağız; hamısı fırça ilə çəkilir | Kod MIT; Clawd personajı Anthropic-indir | İdeya: emosiya cədvəli, contact sheet. Personaj istifadə edilmir |
| `heygen-com/hyperframes` (`98b1245`, 2026-12-26, v0.10.75) | HTML → deterministik MP4 | Puppeteer + virtual saat; Three.js/WebGL `hf-seek` ilə | sadə SVG `mascot-rig`; şəkildən rig və lip-sync yoxdur | Apache-2.0; GSAP ayrıca "no charge" lisenziya | Kompozisiya üçün ehtiyat namizəd. Node ≥ 22.19, telemetriya söndürülməlidir |

**Əsas nəticə:** beşinin heç biri mövcud foto-üslublu personajı şəkildən canlandırmır. Onların dəyəri deterministik kadr-kadr render və yoxlama üsullarıdır. Heç bir üçüncü tərəf quraşdırma scripti və ya agent skill-i icra edilmədi; repolar yalnız oxundu.

## 4. Alternativlər

| Texnologiya | Lisenziya | Bizim üçün | Qərar |
|---|---|---|---|
| Üz nöqtələri + mesh deformasiya (öz kodumuz: OpenCV, NumPy) | Apache-2.0 / BSD | mövcud pikselləri saxlayır, tam avtomatikdir, CPU kifayətdir | **A-nın nüvəsi** |
| MediaPipe Face Landmarker | Apache-2.0 | 478 nöqtə + 52 blendshape | **A**; headless sistemdə `libegl1` paketi lazımdır |
| PixiJS 8 (mesh) | MIT | eyni deformasiyanın WebGL variantı | A üçün ehtiyat backend |
| Seqmentasiya: MobileSAM / SAM 2, ISNet | Apache-2.0 kod; ISNet çəkisinin data şərtləri ayrıca yoxlanmalıdır | maşın və personaj qatları | **A** (birinci seçim MobileSAM) |
| Depth Anything V2 **Small** | Apache-2.0 (Base/Large/Giant isə CC BY-NC) | paralaks və fokus | **A, yalnız Small** |
| LaMa inpainting | Apache-2.0 | qatın arxasında açılan boşluq | A namizədi; keyfiyyəti ölçülmədi |
| Rhubarb 1.14 | MIT | audiodan ağız formaları; ingiliscə olmayan səs üçün `phonetic` rejimi | **A** |
| Epitran `aze-Latn` | MIT | Azərbaycan yazısı → fonem → viseme | **A** |
| eSpeak NG (`az` var) | GPL-3.0 | eyni məqsəd | Epitran bəs edir |
| Montreal Forced Aligner | MIT | hazır Azərbaycan akustik modeli tapılmadı | Hələlik yox |
| Inochi2D / Creator | BSD-2 | əl ilə rig; Creator-da son commit 2025-03 | Rədd: hər personaja əl işi |
| Live2D Cubism | proprietar; kiçik istifadəçiyə müəyyən şərtlərlə pulsuz | ən yetkin 2D rig, amma əl ilə kəsmə və rig | Rədd |
| See-through (SIGGRAPH 2026) | Apache-2.0 kod | bir şəkil → 23-ə qədər qat (PSD); **anime** üçün, 8–16 GB VRAM | İzlənilir, bizim üslub üçün sübut yoxdur |
| AnimatedDrawings | MIT | uşaq rəsmi üslublu bütöv fiqur | Rədd: keyfiyyət |
| LivePortrait | MIT, **InsightFace modelləri qeyri-kommersiya** (dəyişdirilməlidir) | öyrədilmiş üz animasiyası, güclü mimika; Apple Silicon-da RTX 4090-dan ~20x yavaş | A-nın sonrakı gücləndirilməsi; neyron generator olduğu üçün **icazə lazımdır** |
| Wav2Lip | kommersiya qadağandır | — | **İstisna** |
| MuseTalk | kod MIT; NOTICE: HDTF ilə öyrədilmiş çəkinin kommersiyası üçün data sahibi ilə razılaşma | ağız inpainting | İstisna: hüquq aydın deyil |
| LatentSync, SadTalker | Apache-2.0 kod | GPU; çəki və asılılıqların tam auditi lazımdır | Pilotda yox |
| Audio2Face-3D | çəkilər NVIDIA şərtləri ilə | 3D üz blendshape | Yalnız B üçün |
| Blender 5.3 (Python, Rigify, Grease Pencil) | GPL (render nəticəsi bizimdir) | tam 3D nəzarət, əl işi çox | **B** |
| Three.js + GLTF | MIT | 3D render brauzerdə | B üçün alternativ |
| Godot Movie Maker | MIT | deterministik yazma, amma eyni 3D asset problemi | Üstünlüyü yoxdur |
| OpenToonz / Synfig | BSD / GPL-3.0 | klassik 2D çəkiliş | Üslubumuza uyğun deyil |
| TRELLIS.2 / TripoSR / UniRig (şəkil→3D, avtomatik skelet) | MIT (TRELLIS.2-nin bəzi asılılıqları ayrıca) | NVIDIA: 24 GB / ~6 GB / 8 GB | Yalnız B-də |
| Hunyuan3D 2.1 | öz lisenziyası; Aİ, Britaniya və Koreyada keçərsiz | — | İstisna: YouTube auditoriyası qlobaldır |

## 5. Kiçik ölçmələr

Mühit: 4 vCPU, 15 GB RAM, GPU yoxdur. Skriptlər müvəqqəti idi və branch-ə daxil edilmədi. Bunlar pilot deyil.

| Yoxlama | Nəticə [ÖLÇÜLDÜ] |
|---|---|
| Üz tapma | 12 şəklin 12-sində (8 emosiya üzü + k02, k04, k11, k21) ən azı bir üz; ifadələr məntiqli oxundu (gülüş, qalxmış qaş, baxış) |
| Personajı kəsmə | k11 və k04-də təmiz kontur, ~0,8 san/şəkil; buruq saç kənarında açıq haşiyə qalır |
| Dərinlik | k21-də maşın, dirək, Seymur, Akif və fon düzgün ayrıldı; 0,43 san/şəkil |
| Azərbaycan səsindən ağız formaları | P11 (6 san): 33 işarə, 1,5 san; P14: 29 işarə, 1,4 san. Dəqiqliyi etalonla ölçülməyib |
| Üz deformasiyası | 1672×941-də 74–79 ms/kadr. Ağız açılması və qaş inandırıcı göründü |
| **Göz qırpma yalnız deformasiya ilə** | **Uğursuz:** bəbək əriyib uzanır. Göz qapağı ayrıca qat olmalıdır |
| Blender 5.3 Cycles, CPU | sadə səhnə, 720p, 64 sample: 13,5 san/kadr |
| Blender 5.3 Eevee, GPU-suz | proqram emulyasiyası ilə işlədi, ilk kadr 42,6 san (hazırlıq daxil) |

Nəticə: k11 və k04 kimi bir kadrda rig-in başlanğıcı əl işi olmadan alınır. Ən zəif yerlər göz qapağı, ağız içi, saç kənarı və açılan boşluqlardır.

## 6. Ən uyğun 3 yanaşma

### A. Avtomatik 2.5D "canlı kadr" mühərriki (tövsiyə)
**Axın:** plan kadrı → üz və obyekt tanıma → qatlar → arxa boşluğun doldurulması → audio + mətn → viseme → hərəkət preset-ləri → kamera → kadrlar → FFmpeg.

- **Güclü:** orijinal piksel saxlanılır, ona görə kimlik riski ən azdır. Yeni müştəri, maşın və ya əşya yalnız yeni şəkildir. CPU-da işləyir.
- **Zəif:** baş dönməsi təxminən ±10–15° ilə məhduddur [QİYMƏT]; yerimə və mürəkkəb əl işi yoxdur; pis tənzimlənsə "canlanan foto" təsiri verir.
- **Maşın:** kamera paralaksı, silkələnmə, fara və dalnı yanması, tüstü, yan görünüşdə təkər fırlanması. Kadr boyu düz keçid mümkündür; döngə və bucaq dəyişməsi yox.
- **Qalan manual iş:** hər plan üçün başlanğıc kadr. Bu iş indiki axında da var. Avtomatik maska səhv etsə, düzəliş lazım olacaq.
- **İlkin əmək:** orta. **Uzunmüddətli potensial:** dialoq və reaksiya planları üçün yüksək, hərəkət planları üçün aşağı.

### B. İki daimi personaj 3D, qalan hər şey 2.5D
- Akif və Seymur bir dəfə 3D rig edilir; maşın, müştəri və əşyalar A-dakı kimi şəkildən gəlir. Yəni 50 Jeep yenə 50 şəkildir.
- **Güclü:** baş və bədən dönməsi, IK ilə əl, sərbəst bucaq.
- **Zəif:** təsdiqlənmiş üzün, saqqalın, buruq saçın və parçanın 3D-də eyni alınması ən böyük riskdir; üz blendshape-ləri əl işi istəyir. Avtomatik şəkil→3D üçün NVIDIA GPU lazımdır.
- **Render:** Cycles ölçüsü ilə həftəlik 640 san material 720p-də ~58 saat CPU (sadə səhnə ilə hesab; real səhnə daha ağır).
- **İlkin əmək:** çox yüksək. Manual 3D-ni əsas həll etməmək prioritetinə qismən ziddir. **Yalnız A yetərsiz qalsa** baxılmalıdır.

### C. Lokal açıq generativ model (qayda dəyişikliyi tələb edir)
- Şəkil + audio + mətn → video, öz kompüterdə, klip başına ödəniş yoxdur. Tələb etdiyin ssenari azadlığına ən yaxın yol budur.
- **LTX-2.5:** audio və şəkil şərti olan `A2VidPipelineTwoStage` var; illik gəliri 10 mln $-dan az olana pulsuz; rəsmi tələb 32 GB+ VRAM. **Wan 2.2:** Apache-2.0; 5B üçün 24 GB VRAM, S2V-14B daha ağırdır.
- **Mac [MƏNBƏ, istifadəçi hesabatları]:** LTX-2.5 5 san, 576p: M5 Max ~1,5 dəq, M4 Max ~3 dəq, M4 Pro ~6 dəq; 48–64 GB RAM rahatdır.
- **Risk:** Higgsfield-dəki kimi üz sürüşməsi və yenidən cəhd; Azərbaycan dilində lip-sync üçün sübut tapmadım; model lisenziyası dəyişə bilər; nəticə tam deterministik deyil.
- **Hazırkı qaydaya görə pilota daxil deyil.** Qərar üçün Mac-ın modeli və RAM-ı məlum olmalıdır.

## 7. 14 meyar üzrə müqayisə

1 = zəif, 5 = güclü. Hamısı **[QİYMƏT]**; pilot yalnız A üçün real ölçü verəcək. Risk və xərcdə 5 = ən yaxşı.

| # | Meyar | A: 2.5D | B: 3D personaj | C: lokal generativ | Qeyd |
|---|---|:-:|:-:|:-:|---|
| 1 | Görünüşün qorunması | 5 | 2 | 3 | A orijinal pikseli işlədir |
| 2 | Hərəkətin təbiiliyi | 3 | 3 | 4 | A yalnız kiçik amplitudada |
| 3 | Üz ifadəsi və lip-sync | 3 | 3 | 4 | C-də Azərbaycan dili yoxlanmayıb |
| 4 | 2D şəkildən işləmə | 5 | 2 | 5 | |
| 5 | Əl işinin azlığı | 4 | 1 | 5 | A-da maska düzəlişi ola bilər |
| 6 | Bucaq və davamlılıq | 2 | 5 | 3 | A-da hər bucağa ayrıca kadr |
| 7 | Obyektlə təmas | 2 | 4 | 3 | A: əldə tutulan əşya ilə birgə hərəkət |
| 8 | Claude ilə avtomatlaşdırma | 5 | 3 | 4 | |
| 9 | CPU/GPU tələbi | 5 | 2 | 1 | C güclü Mac və ya NVIDIA istəyir |
| 10 | Lisenziya təmizliyi | 5 | 4 | 3 | A-da yalnız icazəli çəkilər |
| 11 | Kommersiya istifadəsi | 5 | 4 | 4 | |
| 12 | Pipeline-a inteqrasiya | 5 | 3 | 4 | |
| 13 | İlkin və aylıq xərc | 5 | 3 | 3 | Aylıq xarici ödəniş: hamısında 0; C-də avadanlıq şərti |
| 14 | Texniki risk | 4 | 1 | 2 | |

**Render müddəti, A:** həftədə 8 × 80 san = 15 360 kadr. Yalnız üz deformasiyası ~20 dəqiqədir (75 ms/kadr). Qatlar, fokus və 1080p ilə 0,3–1 san/kadr fərz etsək, ~1,3–4,3 saat **[QİYMƏT]**; pilotda ölçüləcək.

## 8. Mövcud su pompası səhnəsində A nəyi edə bilər

| Plan | A ilə | Səbəb |
|---|---|---|
| P09 açar + pompa, əllər | Yox | fırlanan açar və barmaqlar |
| P10 pompanın verilməsi | Yox | iki personajın əl-əl hərəkəti |
| P11 Seymur pompa ilə danışır | **Bəli** | öndən üz, əşya əldədir |
| P12 müştərinin baxışı | **Bəli** | kiçik göz və baş hərəkəti |
| P13 pişik | Qismən | nəfəs, göz, quyruq; baş dönməsi yox |
| P14 Akif danışır | Qismən | baş dönməsi məhdud olacaq |
| P15 üçlü plan | Qismən | üç üz, əl jestləri zəif |

Yəni 7 plandan 2-si tam, 3-ü qismən, 2-si uyğun deyil [QİYMƏT].

## 9. Təklif olunan pilot (təsdiqdən sonra)

- **15–20 san, 3 plan:** Seymur pompa ilə danışır (P11 səsi) → Akifin səssiz komik reaksiyası → Akif cavab verir (P14 səsi). Kadrlar və kompozisiya mövcud planlardan götürülür, dialoq dəyişmir.
- **Təmas:** Seymur pompanı əlində qaldırıb göstərir (qol, əl və pompa bir qat kimi). Pompanın əldən-ələ verilməsi göstərilməyəcək.
- **Minimum stack:** Python, OpenCV, NumPy, MediaPipe, MobileSAM, Depth Anything V2 Small, LaMa, Rhubarb, Epitran, FFmpeg. PixiJS, HyperFrames və Blender quraşdırılmır.
- **Ardıcıllıq:** motion test + contact sheet → 720p preview → 1080p. İlk testdə göz qırpma və ağız içi həll olunmasa, dayanıb bildirirəm.
- **Təhlükəsizlik:** provider default söndürülü; render prosesində şəbəkə bağlı; ödənişli provider-ə avtomatik keçid yolu yoxdur.

### Çatışmayan materiallar
| Material | Vacibliyi |
|---|---|
| Higgsfield-in mövcud test klipi (varsa) | Phase 6 müqayisəsi üçün; yenisi sifariş edilmir |
| Akif və Seymur: eyni bucaqdan qapalı göz və 4–6 ağız forması | Keyfiyyəti xeyli artırar; olmasa göz qapağı və ağız içi mövcud piksellərdən qurulacaq |
| Personajsız dükan fonu (eyni bucaqlardan) | Boşluqların təmiz bağlanması; olmasa inpainting |
| Təsdiqlənmiş AKIF_VOICE, SEYMUR_VOICE faylları | Pilot üçün şərt deyil, istehsal üçün lazımdır |

## 10. Əsas risklər
1. **"Canlanan foto" təsiri.** Hədəf 80/100-dür; hərəkətin təbiiliyi (20 bal) ən riskli hissədir.
2. **Ağız içi və dişlər** bir kadrda görünmür, uydurulmalıdır; yaxın planda bilinə bilər.
3. **Azərbaycan viseme xəritəsi** (ə, ö, ü, ı) bizim tərəfimizdən qurulacaq; dəqiqliyi insan yoxlamalıdır.
4. **Kanon qeydi:** `audio.md`-də ayrıca lip-sync keçidinin canlılığı öldürdüyü yazılıb. A-da ağız, üz və baş eyni audiodan birgə idarə olunur, amma eyni risk var.
5. **Mənbə kadr 1672 pikseldir:** 1080p-də yaxınlaşma yumşaqlıq verəcək.

## 11. Mənbələr
- Repolar və lisenziya faylları bölmə 3-dəki commit-lərdən, bölmə 4 üçün hər reponun `LICENSE`/`NOTICE`/`README` faylından 2026-12-26-da oxunub.
- Live2D SDK lisenziyası: https://www.live2d.com/en/sdk/license/ · GSAP: https://gsap.com/standard-license
- See-through: https://github.com/shitagaki-lab/see-through · LivePortrait: https://github.com/KlingAIResearch/LivePortrait
- LTX və Wan müqayisəsi (LTX-in öz səhifəsi): https://ltx.io/compare/open-weights-video-models · LTX kodu: https://github.com/Lightricks/LTX-2
- Mac müddətləri: https://discuss.huggingface.co/t/phosphene-ltx-2-5-and-minimax-h3-video-running-locally-with-mlx-on-a-mac/191949 · https://modelfit.io/video/wan-2-2-5b/
- Şəkil→3D tələbləri: https://vi3w.in/guides/image-to-3d-ai-local
- GitHub runner-ləri (public repo: 4 vCPU, 16 GB, pulsuz, GPU yoxdur): https://docs.github.com/en/actions/reference/runners/github-hosted-runners

Pilotun nəticəsi: [LOCAL_ANIMATION_PILOT.md](LOCAL_ANIMATION_PILOT.md)

**Yoxlanmayan:** Hugging Face-dəki model kartları bu mühitdən birbaşa açılmadı, ona görə See-through və LTX çəkilərinin kartları ayrıca təsdiqlənməlidir. ISNet, LaMa və MobileSAM çəkilərinin öyrətmə datası üzrə şərtlər pilotdan əvvəl lisenziya auditində bağlanacaq.
