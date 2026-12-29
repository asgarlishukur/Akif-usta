# ARCHITECTURE: AKİF USTA

Versiya: **3.0 (yekun qaralama)** · 2026-12-18 · Tələblər: PROJECT_SPEC.md (`R-xx`) · Qərarlar: DECISIONS.md (`D-xx`)

## 1. Prinsiplər

1. **Pul yalnız bir qapıdan çıxır.** Hər ödənişli və ya kreditli əməliyyat `Operation Gateway`-dən keçir: idempotency → Cost/Credit rezervi → icra → nəticəni saxla → commit. Bu qapı 1-ci mərhələdə qurulur (R-97).
2. **Vəziyyət yalnız database-dədir.** Runner-lər müvəqqətidir. Hər uğurlu addım dərhal DB + R2-yə yazılır, ondan sonra növbəti addım başlayır.
3. **Tək yazıçı.** Bütün DB yazıları bir yerdən, Control Worker-dən keçir. Race condition-ları arxitektura səviyyəsində aradan qaldırır.
4. **Təsdiqlənmiş asset dəyişməzdir.** Fayllar content-hash adı ilə saxlanılır, yeni versiya yeni fayldır.
5. **Sadəlik.** Pulsuz limitli 4 komponent: GitHub Actions, Cloudflare Worker, D1, R2.

## 2. Komponentlər

```
             İstifadəçi (Telegram: "Akif Usta" botu)
                │  düymələr, Flow klipləri, kredit girişi            ▲ pin edilmiş status, kartlar, preview-lar
                ▼                                                    │
 ┌────────────────────────────────────────────┐   repository_dispatch   ┌──────────────────────────────────────┐
 │ Control Worker (Cloudflare, TypeScript)     │ ──────────────────────► │ Job Runner (GitHub Actions, Python)   │
 │ • Telegram webhook (sahib yoxlaması)        │                         │ • orchestrator (addımları icra edir)  │
 │ • Operation Gateway: ops, idempotency       │ ◄── HMAC imzalı API ──► │ • LLM, ElevenLabs                      │
 │ • Cost Controller (AZN) + Credit Controller │                         │ • FFmpeg montaj, Adaptive Crop         │
 │ • approvals, audit log                      │                         │ • YouTube / TikTok publish             │
 │ • status mesajı renderer + sync             │                         │ • Flow paketlərinin hazırlanması       │
 └───────────────────┬────────────────────────┘                         └──────────────────┬───────────────────┘
                     ▼                                                                      ▼
          D1 (SQLite): bütün vəziyyət                                    R2: asset-lər (sha256 adı ilə), preview-lar
```

| Komponent | Dil | Niyə |
|---|---|---|
| Control Worker | TypeScript | Həmişə açıqdır, Telegram düymələrinə dərhal cavab verir. D1 ilə birbaşa işləyir. Kiçikdir (məntiq + SQL). |
| Job Runner | Python 3.12 | Ağır iş (FFmpeg, MediaPipe, YouTube API). `Faceless_video_1`-də sınanmış kod təkrar istifadə olunur. |
| D1 | SQL | Atomic rezerv, idempotency, checkpoint. Pulsuz limit: 500 MB/DB. |
| R2 | — | Böyük fayllar. 10 GB pulsuz, egress pulsuz. |

Deploy: Worker GitHub Actions-dan `wrangler deploy` ilə, D1 migrasiyaları `wrangler d1 migrations apply` ilə. Heç nə əl ilə serverdə dəyişdirilmir.

## 3. Repo strukturu

```
akif-usta/
  CLAUDE.md  PROJECT_SPEC.md  ARCHITECTURE.md  ROADMAP.md  DECISIONS.md  PROJECT_STATUS.md
  worker/                 # Control Worker (TS)
    src/gateway/          # ops, idempotency, state machines
    src/cost/             # Cost Controller (AZN)
    src/credits/          # Credit Controller (Flow)
    src/telegram/         # webhook, kartlar, status renderer
    src/approvals/        # approval + audit
    migrations/           # D1 SQL migrasiyaları
    test/                 # vitest + Miniflare (real D1 mühərriki)
  runner/                 # Job Runner (Python)
    akif/orchestrator/  akif/planning/ (brief, plan, shotplan, prompts)
    akif/providers/ (manual_flow, elevenlabs, llm)  akif/edit/  akif/reframe/  akif/meta/  akif/publish/
    akif/client.py        # Control Worker API klienti (yeganə DB yolu)
    tests/
  config/                 # budget.yaml, credits.yaml, pricing.yaml, model_policy.yaml, platforms.yaml
  series/akif-usta/       # personajlar, məkan, stil, səslər, asset manifestləri, brief şablonu
  .github/workflows/      # ci, deploy-worker, job, daily-sync
```

## 4. Database sxemi (D1)

```sql
series(id PK, name, config_json)
productions(id PK, series_id, season_id, week_id, kind /*EPISODE|SHORT|EXCLUSIVE*/, title, target_sec, state, started_at, finished_at)
steps(id PK, production_id, name, ord, state, needs_human, planned_azn, planned_credits)
scenes(id PK, production_id, idx, shot_plan_json, start_state_json, end_state_json, reframe_json, state)

operations(op_id PK, idem_key UNIQUE, step_id, scene_id, kind, provider, model, params_json,
           provider_request_id, state, attempts, result_asset_id, error, lease_until, created_at, updated_at)

assets(id PK, sha256 UNIQUE, r2_key, kind, entity_type, entity_id, version, status /*DRAFT|APPROVED|STALE|RETIRED*/, approved_at)
asset_deps(child_id, parent_id, PRIMARY KEY(child_id, parent_id))

budgets(scope_type, scope_id, unit /*AZN|CREDIT*/, planned, max_auto_ratio DEFAULT 1.30, hard_limit, PRIMARY KEY(scope_type, scope_id, unit))
ledger(id PK, op_id, unit, scope_path_json, state /*RESERVED|COMMITTED|RELEASED|UNCERTAIN*/,
       reserved, actual, source /*provider|estimate|user*/, created_at, settled_at)
approvals(id PK, token UNIQUE, kind, op_id, scope_type, scope_id, unit, new_limit, state, created_at, used_at, expires_at)
audit_log(id PK, ts, actor, action, before_json, after_json, reason)

status_messages(production_id PK, chat_id, message_id, last_hash, dirty, last_synced_at)
publications(id PK, production_id, platform, format, external_id, state, url, updated_at)
titles_history(series_id, title, used_at)
infra_usage(month, kind /*actions_min|r2_gb|d1_mb*/, value, PRIMARY KEY(month, kind))
config_versions(id PK, file, sha, applied_at, actor)
```

## 5. Operation Gateway (checkpoint + idempotency + resume)

```
run(op):
  key = sha256(series, production, step, scene, kind, prompt_version, model, params, input_asset_hashes)
  existing = ops[key]
  if existing.state in (SUCCEEDED, APPROVED): return existing.result        # təkrar xərc yoxdur
  if existing.state == SUBMITTED: return poll_or_reconcile(existing)        # eyni request, yenidən ödəmə yox
  if existing.state == RUNNING and lease aktivdir: return WAIT               # paralel dublikat yoxdur
  if existing.state == FAILED and not regen_allowed(op): return NEEDS_HUMAN
  claim(op, lease)                       # şərtli UPDATE, changes==1 olmalıdır
  reserve_azn(op) ; reserve_credits(op)  # §6, uğursuzsa PAUSED_*_APPROVAL
  submit -> provider_request_id DB-yə YAZILIR, sonra gözlənilir
  result -> əvvəl R2, sonra DB (SUCCEEDED)  -> commit_azn / commit_credits
```
- Manual Flow-da `submit` = paket Telegram-a, `poll` = istifadəçinin klip yükləməsi; kredit = istifadəçinin təsdiqi və ya qiymət cədvəli.
- Runner başlanğıcı: `SUBMITTED`/`RUNNING` qalan op-lar yoxlanır. Lease vaxtı keçibsə və nəticə bilinmirsə → `NEEDS_RECONCILIATION`, avtomatik retry yox.
- Upstream dəyişikliyi: yeni asset versiyası → `asset_deps` üzrə yalnız downstream `STALE` olur.
- Resume düyməsi → Worker yarımçıq step-i tapır → `repository_dispatch` → Runner yalnız onu icra edir.

## 6. Cost Controller (AZN) və Credit Controller (Flow)

Eyni mühərrik, iki ayrı `unit`: `AZN` və `CREDIT`. Ledger-lər, limitlər, approval-lar və status sətirləri ayrıdır (R-75).

**Scope iyerarxiyası:** request → scene → step → production (Shorts/episode) → week → month → project.

```
reserve(op, unit, est_max):
  if est_max > 0 and step.planned(unit) == 0 and not approved(op): PAUSE(reason=ZERO_PLAN)
  for scope in hierarchy:
     limit(scope) = min(planned*ratio, hard_limit, approval.new_limit?)       # step/production/week üçün
     month(AZN): auto_limit = 250, manual_limit = 300 (sərt, approval keçə bilməz)
     check used_committed + reserved_in_flight + est_max <= limit
  -> hamısı TƏK şərtli INSERT ... SELECT ... WHERE <bütün şərtlər> statement-i ilə; changes==1 → RESERVED
  -> changes==0 → hansı scope-un keçdiyini hesabla → PAUSED_BUDGET_APPROVAL / PAUSED_CREDIT_APPROVAL kartı
commit(op, actual?) : actual ?? est_max (konservativ); state=COMMITTED
release(op)         : request heç göndərilməyibsə RELEASED
reconcile()         : provider hesabı / istifadəçinin Flow balansı → fərq audit_log-a
```
- Approval tokeni bir op üçün və ya yeni scope limiti üçündür, istifadə olunandan sonra bağlanır (R-88). 300 AZN sərt limiti yalnız konfiq dəyişikliyi qaldıra bilər (R-68).
- Qiymətlər `config/pricing.yaml` və `config/credits.yaml`-da versiyalanır. Estimate həmişə maksimumdur (məs. Omni 10 san üçün 10 kredit, Veo Lite = 5).
- **Model siyasəti** `config/model_policy.yaml`: `shot_class → {model, resolution, upscale}`. Kadr üzrə əl ilə dəyişmək mümkündür (R-52).

## 7. D1 etibarlılığı

- İnteraktiv `BEGIN/COMMIT` istifadə olunmur. Atomiklik: (a) bütün yoxlamalar bir şərtli statement-də, (b) çox addımlı yazılar `db.batch()` ilə (bir SQL transaction kimi icra olunur, biri uğursuz olsa hamısı geri qaytarılır).
- Bütün yazılar Control Worker-dən keçir (tək yazıçı). Runner yalnız HMAC imzalı API çağırır.
- **Məcburi testlər** (Phase 1, keçmədən heç bir ödənişli provider qoşulmur):
  1. 50 paralel rezerv, limit N-ə imkan verir → dəqiq N uğurlu, cəm limiti keçmir.
  2. Batch ortasında xəta → qismən yazı qalmır.
  3. Eyni idempotency key ilə 2 paralel `run` → yalnız biri icra olunur.
  4. Runner submit-dən sonra, nəticədən əvvəl "ölür" → təkrar ödəniş yoxdur; poll və ya `NEEDS_RECONCILIATION`.
  5. Telegram əlçatmaz → workflow davam edir, status `dirty`, sonra sinxron.
  6. 2,00 / 2,60 / 2,20 + 0,50 → blok. 250 → manual, 300 → approval ilə də blok. Kredit 130% → `PAUSED_CREDIT_APPROVAL`.
- Testlər lokal Miniflare-də (real SQLite/D1 mühərriki) və real pulsuz D1 database-də işləyir.

## 8. State machine-lər

- **Production:** `PLANNED → PLAN_APPROVED → ASSETS → SCRIPT → SHOTPLAN → FRAMES → CLIPS → VOICE → EDIT → REFRAME → META → FINAL_REVIEW → PUBLISHING → DONE`;
  yan vəziyyətlər: `PAUSED_BUDGET_APPROVAL`, `PAUSED_CREDIT_APPROVAL`, `PAUSED_HUMAN`, `NEEDS_RECONCILIATION`, `FAILED`, `STOPPED`.
- **Operation:** `PLANNED → RUNNING → SUBMITTED → SUCCEEDED → APPROVED` | `FAILED` | `NEEDS_RECONCILIATION` | `STALE`.
- **Publication:** `READY → UPLOADED_PRIVATE → WAITING_FOR_MANUAL_PUBLICATION → PUBLISHED_PUBLIC | SCHEDULED` | `PUBLISH_FAILED`.
- **DONE** yalnız acceptance gate (R-150) bütün bəndləri `true` olanda.

## 9. Telegram

- Status mesajı: `sendMessage` → `pinChatMessage` → yalnız `editMessageText`. Mətn hash-i dəyişməyibsə göndərilmir; "message is not modified" normal sayılır; debounce ~3-5 san; 4096 simvol limitində yığcam format, detallar düymə ilə.
- Mesaj silinibsə yenisi yaradılır və pin edilir. Uğursuz edit → `dirty=1`, növbəti əməliyyatda və gündəlik sync-də təkrar.
- Kartlar: approval (5 düymə), təsdiq/yenidən et/gözlət, Resume, crop preview, Flow paketi, kredit girişi. `callback_data` 64 bayt → qısa token.
- Fayllar: bot 50 MB-dan böyük fayl göndərə bilmir → böyük videolar üçün R2-də müddətli link.

## 10. Cinematic shot plan və Flow paketi

```json
{"shot":"S03-K04","scene":"S03","shot_class":"dialog","type":"CU","speaker":"akif","listener":"seymur","axis_side":"L",
 "camera":{"lens":"50mm","move":"dolly_in","height":"eye"},"gen":{"model":"omni-flash-1.2","res":"360p","upscale":"1080p","sec":8,"credits_max":8},
 "edit":{"in":1.2,"out":4.6,"jcut_prev":0.4},
 "start_state":{"akif":{"pos":"under_lift_left","holding":"wrench","gaze":"seymur"},"car":{"id":"camry-2008-silver","state":"on_lift"},"light":"overcast_from_door"},
 "end_state":{"...":"..."},
 "refs":["akif@v2","camry-2008-silver@v1","shop-interior@v3"],
 "reframe":{"mode":"A","subjects":["akif_face"],"objects":["wrench"]}}
```
- Shot plan schema ilə yoxlanır: bir klipdə bir danışan, 180° xətti, əvvəlki kadrın `end_state` = növbətinin `start_state`, referanslar yalnız `APPROVED` asset-lərdən (ən çox 10, prioritet: danışan > avtomobil > digər personaj > məkan), promptda personaj adı yoxdur, safe-area qaydası var.

## 11. Montaj və Adaptive Crop

- Montaj (FFmpeg): in/out kəsmə, J/L-cut, ayrı audio track-lar (dialoq, room tone, SFX, musiqi aşağı), subtitrlər; 1920×1080 master.
- Adaptive Crop: MediaPipe üz + shot plan subyektləri → crop keyframe-ləri → hamarlama (maksimum sürət), səhnə daxilində stabil. Yoxlama uğursuzdursa A→B→C→D.
- Canvas 1080×1920. Pəncərələr (1080p master): A 608×1080 → tam ekran; B 864×1080 → 1080×1350; C 1200×1080 → 1080×972; D → 1080×608. Boş sahə: tünd/blur, subtitr, minimal ad.
- Preview: aşağı bitrate MP4 Telegram-a. Düzəliş yalnız re-render.

## 12. İnfrastruktur xərci və limit nəzarəti

- GitHub Actions: repo public-dir (D-25), standart runner-lər limitsiz pulsuzdur. Polling cron yoxdur; Worker işi lazım olanda başladır. Gündəlik bir yüngül sync job. Run dəqiqələri yenə də `infra_usage`-da məlumat üçün yazılır.
- Public repo qaydaları: sirlər yalnız Secrets-də (loglarda maskalanır), media yalnız private R2-də, loglara şəxsi məlumat, link və xərc yazılmır.
- R2: təsdiqdən sonra seçilməyən dublar 14 gün sonra silinir. R2 10 GB, D1 500 MB: 80%-də xəbərdarlıq.

## 13. Təhlükəsizlik

- Açarlar yalnız GitHub Secrets və Worker secrets-də. Telegram webhook secret token ilə, yalnız sahibin `chat_id`-si qəbul olunur. Runner → Worker sorğuları HMAC imzalıdır.
- `auto_public: false`, `video_api_enabled: false` default-dur, dəyişiklik audit log-a yazılır.
- `containsSyntheticMedia` düzgün qoyulur (`Faceless_video_1`-dəki `clear_ai_flag.py` köçürülmür).

## 14. `Faceless_video_1`-dən təkrar istifadə

| Modul | İstifadə |
|---|---|
| `publish/youtube.py` | private upload, double-upload qoruması, status yoxlaması |
| `publish/tiktok.py` | SELF_ONLY və inbox draft |
| `storage.py` | R2 klienti (timeout-larla) |
| `notify.py` | Telegram chat id məntiqi (genişlənəcək) |
| `audio.py`, `subtitles.py`, `text_norm.py`, `lexicon.az.yaml` | səs və Azərbaycan dili subtitrləri |
| `costs.py`, `state.py` | yalnız ideya; D1 əsaslı yeni kodla əvəz olunur |

## 15. Seçici bərpa və səhnə versiyaları (PROJECT_SPEC §21, D-34…D-37)

### 15.1 Cədvəllər (migrasiya `0002_selective_regen.sql`)
| Cədvəl | Nə saxlayır |
|---|---|
| `characters` | Daimi (kanondan sinxron) və epizod üzrə müvəqqəti personajlar: kimlik, ləqəblər (Telegram üçün), vizual/səs referans statusu (`APPROVED`/`PENDING`), `identity_hash` (müştəri təkrarı yoxlaması), `promoted_to`. |
| `scene_versions` | `EP01_SC03_V0n`: valideyn, düzəliş, video/səs asset id-ləri, müddət, rejim (A/B), provider, model, parametrlər, kredit, AZN, status. Media göstəriciləri dəyişməzdir, versiyalar silinmir (trigger). |
| `scene_active` | Səhnənin aktiv versiyası. Geri qayıtma = göstəricinin dəyişməsi (xərc 0). |
| `version_tracks` | Müstəqil audio track-lar: `mixed`, `dialogue:<personaj>`, `ambience`, `sfx`, `music` (Mode B və ya ayırma). |
| `dialogue_segments` | Replika mətni, personaj, başlanğıc/son ms, emosiya, dil, mənbə (`native`/`replacement`/`upload`). |
| `corrections` | Düzəliş sorğusu: növ, hədəf personaj və replikalar, plan (bütün üsullar + xərc müqayisəsi), seçilmiş üsul, qiymət statusu, vəziyyət, Gateway `op_id`. |
| `tg_tokens`, `tg_outbox`, `tg_chat_state` | Qısa `callback_data` tokenləri, göndərilməmiş Telegram mesajları, chat konteksti. |
- `assets` üzərində trigger: `APPROVED` asset-in `sha256/r2_key/kind`-i dəyişdirilmir və silinmir.

### 15.2 Axın
```
səhnə kartı (Telegram) ──düymə/mətn──► Worker: requestCorrection
   planner: üsullar ucuzdan bahaya → mümkün deyilsə səbəb → büdcə ön yoxlaması
   ├─ pulsuz (FFmpeg)          → READY
   ├─ ödənişli, qiymət məlum   → AWAITING_APPROVAL → sahib təsdiqləyir → READY (+ bir dəfəlik override, sərt limit qalır)
   ├─ ödənişli, qiymət NAMƏLUM → AWAITING_APPROVAL → sahib maksimum məbləğ yazır → READY
   └─ mümkün deyil             → BLOCKED (səbəb + alternativ düymələr)
Runner: claim (lease) → [ödənişlidirsə Gateway begin("corr:<id>")] → FFmpeg → R2 → complete → yeni DRAFT versiya → səhnə kartı
Sahib: ✅ → versiya APPROVED + aktiv · ↩️ → əvvəlki versiya aktiv (pulsuz)
```
- Dublikat qoruması: eyni versiya + növ + personaj + parametr üçün açıq düzəliş təkrar yaradılmır; ödənişli hissə Gateway-də `corr:<id>` idempotency açarı ilə bir dəfə icra olunur.
- Kəsilmiş iş: `recoverCorrections` → ödənişli sorğu çıxmayıbsa `READY`; `SUBMITTING`/qeyri-müəyyəndirsə `NEEDS_RECONCILIATION` (avtomatik təkrar yox).
- Səs problemi üçün video bərpası **heç vaxt avtomatik seçilmir** (`fallback`), yalnız sahib həmin düyməni basanda.

### 15.3 Yalnız-səs əvəzi (runner `akif/regen/`)
1. Orijinal səs çıxarılır (və ya saxlanılan mixed track). Hədəf replikanın pəncərəsində orijinal danışığın başlanğıc/son anı ölçülür (`silencedetect`).
2. Yeni dubl: kənar səssizlik kəsilir; qısadırsa pauza ilə tamamlanır; uzundursa yalnız ±6% temp (söz kəsilmir), artıq fərq → `timing_mismatch` (yeni dubl lazımdır).
3. Səviyyə orijinal replikaya uyğunlaşdırılır (`volumedetect`).
4. Pəncərə: orijinal 40 ms fade ilə səssizləşir, yeni dubl + eyni yazının sakit hissəsindən room tone qoyulur (və ya Mode B/ayırma varsa təmiz fon track-ı). Pəncərədən kənar nümunələr **bit-bərabər** saxlanılır və yoxlanılır.
5. Lip-sync yoxlaması: başlanğıc/son fərqi ≤ 120 ms. Keçməsə növbəti addımlar R-171 sırası ilə təklif olunur.
6. Remux: `-c:v copy` (video yenidən kodlanmır); video stream hash-i orijinalla müqayisə olunur. Yoxlama uğursuzdursa nəticə rədd edilir (səssiz pisləşmə yoxdur).
- Pulsuz və hazır: `replace_segment_upload` (sahibin yazısı), `segment_tempo`, `timing_shift`, `gain`, `denoise`, `trim` (dəqiq kəsmə üçün video yenidən kodlanır), versiyaya qayıtma.
- Provider-dən asılı (hələ icra olunmur, `BLOCKED: provider_missing`): `replace_segment_tts`, `higgsfield_audio_only`, `lipsync_local`, `local_video_edit`, `shot_regen`/`full_regen` (Higgsfield-də sahib tərəfindən manual).

### 15.4 Provider interfeysləri
- `AudioProvider` (`estimate()` maksimum qiymət və ya `None` = NAMƏLUM; `synthesize()`), `Separator` (`available()`, `separate()`), `Registry` (status yalnız `config/regen.yaml`-dan). `MockAudioProvider` yalnız testlərdə (`simulated`, istehsalda rədd edilir).
- Yeni provider: `regen.yaml`-da status və qiymət + adapter + testlər; status `VERIFIED` olmadan avtomatik istifadə edilmir.

### 15.5 Səs ayırma alətinin qiymətləndirilməsi
| Alət | Lisenziya | Qiymət | Qeyd |
|---|---|---|---|
| Demucs (htdemucs) | MIT | pulsuz | Ən yaxşı açıq keyfiyyət; PyTorch ~1-2 GB, Actions CPU-da 10 san klip ~0,5-2 dəq (təxmin). Status `UNVERIFIED`: real səhnədə dinləmə testindən sonra `VERIFIED` edilə bilər. |
| Spleeter | MIT | pulsuz | Köhnə, keyfiyyəti aşağı; TensorFlow. Tövsiyə olunmur. |
| FFmpeg room-tone doldurma | LGPL/GPL | pulsuz | İndiki üsul: ayırma yoxdur, pəncərə dəyişdirilir. Fon musiqisi pəncərədə kəsilə bilər: preview mütləq dinlənir. |

### 15.6 Mode A və Mode B
| | Mode A (indiki) | Mode B (gələcək) |
|---|---|---|
| Axın | Higgsfield səs+video birlikdə | Əvvəl hər replika ayrıca, sonra səsə sinxron video |
| Səs düzəlişi | Qarışıq track: room-tone və ya ayırma | Hər personaj ayrıca track: təmiz əvəz |
| Lazım olan | Mövcud Higgsfield (yoxlanılıb) | Audio provider + səsə sinxron video (Higgsfield-də yoxlanılmayıb) |
| Xərc | ~10 kr / 10 san (müşahidə) | Audio provider xərci + video; hələ NAMƏLUM |
| Status | Aktiv | `mode_b_enabled: false`, Worker Mode B versiyasını rədd edir |
Tövsiyə: Mode A qalır. Mode B yalnız Higgsfield-in səsə sinxron video imkanı və uyğun audio provider yoxlanandan sonra müqayisə testi ilə.

## 16. Zero-cost fazalar (PROJECT_SPEC §22, D-40…D-49)

- **Control Center** (`worker/src/control/`): `production.ts` (pause/resume/cancel/retry; ödənişli nəticəsi bilinməyən addım təkrarlanmır), `intake.ts` (paket rezervi Gateway ilə, klip qəbulu `file_unique_id` ilə dedupe, kredit girişi faktiki sərfi rezervə yazır, 130%/aylıq limit aşanda PAUSED_BUDGET_APPROVAL), `status.ts` (bir pin edilmiş mesaj, yalnız edit, hash dəyişməyibsə göndərilmir), `publish.ts` (private, platform+sha256 dedupe, bərpa).
- **Köhnə düymələr** (migrasiya 0003): trigger-lər `state_versions` açarlarını artırır; düymə tokeni öz `state_key/state_ver`-ini saxlayır və uyğunsuzluqda rədd olunur. `once` düymələr atomik `used_at`; `tg_updates` update_id dedupe.
- **Storage** (`runner/akif/storage/`): `AssetStore` → `LocalBackend` | `R2Backend` (`config/storage.yaml`: `r2.enabled: false`). Açar `category/sha[:2]/sha.ext`; `get` sha256 yoxlayır; protected kateqoriyalar silinmir; cleanup əvvəl plan, sonra `confirm`.
- **Audio** (`runner/akif/audio/`): 11 track-lıq manifest; provider faylı `ORIGINAL_MIX` (MIXED_AUDIO); dəyişikliklər qeyri-dağıdıcı, orijinala qayıtmaq mümkündür.
- **Montaj** (`runner/akif/assembly/`): concat/xfade, tpad, sidechain ducking, iki keçidli loudnorm, ASS subtitr (DejaVu Sans), `validate_export`.
- **Crop** (`runner/akif/crop/`): `detect.py` (YuNet, sha ilə yoxlanan model, `vision` extra), `plan.py` (hysteresis, dead-zone, maksimum pan sürəti, A/B/C/D, manual override), `render.py` (sendcmd ilə crop x, B/C/D blur fon üstündə).
- **Paketlər** (`runner/akif/packages/`): səhnə → bir mesaj; bloklar: birdən çox danışan, təsdiqsiz referans, naməlum personaj, promptda ad, türk sözləri, continuity.
- **Meta/publish** (`runner/akif/meta/`, `runner/akif/publish/`): başlıq/description/tag, thumbnail kadr seçimi; YouTube yalnız mock.
- **Dry run** (`runner/akif/dryrun.py`, `worker/test/e2e.test.ts`): bütün axın və 13 xəta ssenarisi.
- **CI**: hygiene job (sirr/media nümunələri), concurrency, timeout-lar; `runner-jobs.yml` yalnız manual, sirr yoxdursa keçir; deploy `environment: production` (təsdiqlə).
