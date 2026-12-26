# ROADMAP: AKİF USTA

Versiya: **3.0** · 2026-12-18
Qaydalar: hər mərhələ istifadəçinin "başla" sözü ilə başlayır. Hər mərhələ sonunda `PROJECT_STATUS.md` yenilənir və xərc göstərilir.
"Pulsuz" yalnız development və mock testlərə aiddir (fake provider, lokal D1, test chat). Real testlərin xərci cədvəldə əvvəlcədən göstərilib.
Cost Controller, Credit Controller, checkpoint, idempotency və resume **Phase 1-də** qurulur; heç bir ödənişli inteqrasiya onlardan əvvəl gəlmir.

## Xülasə

| Faza | Məzmun | Dev/mock | Real test xərci |
|---|---|---|---|
| 0 | Sənədlər, repo, hesablar, skelet, CI | 0 | 0 AZN |
| 1 | D1 sxemi, Operation Gateway, Cost + Credit Controller, approvals, audit, etibarlılıq testləri | 0 | 0 AZN (pulsuz D1) |
| 2 | Telegram: status mesajı, kartlar, Resume, approval axını, kredit girişi | 0 | 0 AZN |
| 2Q | Flow keyfiyyət testi (paralel, manual): Veo Lite 720p vs Omni 360p→1080p | — | ~52 Flow krediti, 0 AZN |
| 3 | Asset Library, Weekly Brief şablonu və yoxlaması, Production Plan, yeni entity təsdiqi | 0 | ~0,3-0,8 AZN (LLM) |
| 4 | Ssenari, cinematic shot plan, continuity, Flow paketləri, model siyasəti, səs (ElevenLabs) | 0 | ~0,5-1,5 AZN + ~100-300 kredit |
| 5 | 16:9 montaj: in/out, J/L-cut, audio track-lar, subtitr | 0 | 0 AZN |
| 6 | Adaptive Crop A/B/C/D, tracking, preview və təsdiq | 0 | 0 AZN |
| 7 | Başlıq, description, thumbnail (frame-dən) | 0 | ~0,1-0,3 AZN |
| 8 | YouTube private upload + status, TikTok draft/SELF_ONLY, Instagram paketi | 0 | 0 AZN |
| 9 | Pilot: 1 Shorts (50 san, D-51) tam yol + acceptance gate; sonra 1 həftəlik paket | — | ≤ 2,50 AZN + ~290 kredit; həftə ≤ 20 AZN |

Pilota qədər real testlər: təxminən **1-3 AZN** + Flow kreditləri (abunə daxilində). Flow abunəliyi (~170 AZN/ay) sabit xərcdir və istifadəçi abunə olanda başlayır.

---

## Phase 0: Hazırlıq (ətraflı plan)

**Məqsəd:** kod yazmağa başlamaq üçün hər şey hazır olsun: təsdiqlənmiş sənədlər, boş repo, hesablar, sirlər, CI. **Production kodu yoxdur.** Xərc: **0 AZN, 0 kredit.**

| # | Addım | Kim | Nəticə |
|---|---|---|---|
| 0.1 | Yekun sənədləri oxumaq və təsdiqləmək (PROJECT_SPEC, ARCHITECTURE, ROADMAP, DECISIONS, CLAUDE, PROJECT_STATUS). 🟡 P-01…P-05 təkliflərinə cavab. | İstifadəçi | Təsdiqlənmiş v3.0 |
| 0.2 | Köhnə Master Spec-i göndərmək → Claude tutuşdurur, çatışmayan tələbləri əlavə edir, fərqləri DECISIONS-a yazır (v3.1). | İstifadəçi → Claude | Vahid spec |
| 0.3 | Repo `asgarlishukur/Akif-usta` (public, D-25), sənədlər + kod `main`-ə. | İstifadəçi (repo yaratdı) → Claude | ✅ |
| 0.4 | Public repo: Actions limitsiz pulsuz, əlavə ödəniş qoruması lazım deyil. | — | ✅ |
| 0.5 | Telegram: BotFather-də yeni bot, adı "Akif Usta", username (məs. `akif_usta_bot`, boşdursa). Token GitHub Secrets-ə. Bota bir mesaj yazmaq (chat id üçün). | İstifadəçi | `TELEGRAM_BOT_TOKEN` |
| 0.6 | Cloudflare: istifadəçi yalnız API token yaradır və 2 secret əlavə edir. D1, R2 bucket və Worker-i deploy workflow-u özü yaradır. | İstifadəçi → Claude | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` |
| 0.7 | Repo skeleti: qovluq strukturu (ARCHITECTURE §3), `config/` faylları real rəqəmlərlə (budget 250/300/80/20/2,50; credits 10 000; pricing; model_policy boş), `series/akif-usta/` manifestləri. | Claude | Skelet PR |
| 0.8 | CI: lint + test job-ları (worker vitest, runner pytest), `deploy-worker` workflow (hələ söndürülü), Actions dəqiqə ölçümü üçün addım. | Claude | Yaşıl CI |
| 0.9 | Phase 1 testlərinin **spesifikasiyası** test faylları kimi (6 məcburi etibarlılıq testi, hələlik "skip"), ki Phase 1 tələbləri ölçülə bilsin. | Claude | Test planı kodda |
| 0.10 | Mövcud referansların idxal siyahısı: Akif v2, Seymur v2, Şupçelnik, dükan kadrları → asset manifesti (fayllar Phase 1-də R2-yə yüklənir). | Claude | Manifest |
| 0.11 | Weekly Production Brief şablonu (R-25 sahələri) ChatGPT Project-ə qoymaq üçün. | Claude → İstifadəçi | Şablon |
| 0.12 | `PROJECT_STATUS.md` yenilənir, Phase 1 üçün "başla" gözlənilir. | Claude | — |

**Phase 0 çıxış şərtləri:** sənədlər təsdiqlənib; repo private və CI yaşıldır; GitHub ödəniş qoruması yoxlanılıb; bot token və Cloudflare açarları Secrets-dədir; config real rəqəmlərlədir; Phase 1 test spesifikasiyası repo-dadır.

**Phase 0 riskləri:** Cloudflare API-yə bu sessiyadan birbaşa çıxış yoxdur, deploy yalnız GitHub Actions ilə olacaq (planlaşdırılıb). Telegram username tutulmuş ola bilər (alternativ variantlar veriləcək).

---

## Phase 1: Core (Gateway + Cost + Credit + checkpoint)
- D1 migrasiyaları (ARCHITECTURE §4), Worker daxili API (HMAC), Python klienti.
- Operation Gateway: idempotency key, lease, `provider_request_id`-nin əvvəlcədən yazılması, `NEEDS_RECONCILIATION`, STALE invalidation (`asset_deps`).
- Cost Controller (AZN) və Credit Controller (Flow): scope iyerarxiyası, 130%, planned=0, 250 avtomatik / 300 sərt, approval tokenləri, audit log, reconcile.
- `infra_usage`: Actions dəqiqələri, R2/D1 həcmi.
- **Çıxış:** ARCHITECTURE §7-dəki 6 məcburi test həm Miniflare-də, həm real pulsuz D1-də keçir.

## Phase 2: Telegram control plane
- Webhook, sahib yoxlaması, pin edilmiş status mesajı (debounce, dirty sync, bərpa, yekun hesabat), bütün kartlar və düymələr, Flow klipi qəbulu, kredit girişi.
- **Çıxış:** fake production ilə tam ssenari: limit → pauza → approval → resume; runner "öldürülür" → resume əlavə xərcsiz.

## Phase 2Q: Flow keyfiyyət testi (istifadəçi ilə, abunə olandan sonra)
- 4 kadr (sadə, dialoq, emosional, geniş) iki variantda; meyarlar: personaj sabitliyi, ağız/üz, 9:16 crop-dan sonra kəskinlik, səs, referans dəstəyi.
- **Çıxış:** default `model_policy`.

## Phase 3: Asset Library + Brief + Plan
- Asset idxalı, versiya/status, reference sheet təsdiqi; Brief schema və suallar; Production Plan (AZN + kredit planı ilə); yeni entity axını.

## Phase 4: Ssenari + shot plan + Flow paketləri + səs
- Ssenari, cinematic shot plan (R-42…R-47), continuity ötürülməsi, Flow paketləri, ElevenLabs səs/STS.

## Phase 5: Montaj (16:9)
## Phase 6: Adaptive Crop
## Phase 7: Meta və thumbnail
## Phase 8: Publishing
## Phase 9: Pilot və acceptance
- 1 Shorts tam yol, acceptance gate (R-150). Real xərclərlə `pricing.yaml`, `credits.yaml` və plan əmsallarının düzəldilməsi. Sonra 1 həftəlik paket.

## Phase 4S: Seçici bərpa və personaj kimliyi (2026-12-19, PROJECT_SPEC §21)
- ✅ Hazır (pulsuz, testlə): D1 sxemi (versiyalar, replikalar, track-lar, düzəlişlər, personajlar), düzəliş planlayıcısı (xərc müqayisəsi), Gateway inteqrasiyası, Telegram kartı + menyular + AZ/EN/RU mətn anlama, FFmpeg yalnız-səs əvəzi + lip-sync yoxlaması, versiyaya qayıtma, kəsilmiş işlərin bərpası, provider interfeysləri və mock-lar.
- ⏳ Hesab/açar lazımdır: Telegram bot token + `OWNER_CHAT_ID`, Cloudflare açarları (deploy), R2 storage adapteri, runner workflow-u (Telegram faylının endirilməsi daxil).
- ⏳ Provider-dən asılı: audio generasiya provider-i (seçim + təsdiq), lokal lip-sync, Higgsfield yalnız-səs/danışan əvəzi (yoxlanmalı), Demucs keyfiyyət testi, Mode B.
- Real test xərci: 0 AZN (bütün testlər lokal fixture-larla). İlk real yoxlama: sahibin öz səs yazısı ilə bir replikanın əvəzi, pulsuz.

## Kritik yol
Phase 0 → 1 → 2 → (2Q paralel) → 3 → 4 → 5 → 6 → 7 → 8 → 9.
Bloklar: Flow abunəliyi (Google ödənişi işləməlidir) yalnız 2Q və 4-dən sonra lazımdır; Phase 0-3 ondan asılı deyil.
