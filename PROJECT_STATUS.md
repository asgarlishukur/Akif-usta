# PROJECT_STATUS: AKİF USTA

Son yenilənmə: 2026-12-19 · Cari faza: **Phase 0 tamamlanır, Phase 1 (core) kodu yazılıb və test olunub**

## Hazır olanlar
- Yekun sənədlər v3.0: PROJECT_SPEC, ARCHITECTURE, ROADMAP, DECISIONS, CLAUDE, PROJECT_STATUS.
- Repo: `asgarlishukur/Akif-usta` (public, D-25).
- **Control Worker (TypeScript, Cloudflare):** D1 sxemi; Operation Gateway (idempotency, lease, checkpoint, resume, `NEEDS_RECONCILIATION`, downstream invalidation);
  Cost Controller (AZN) və Credit Controller (Flow), tək statement-lə atomic rezerv; approvals (bir dəfəlik, scoped, audit); HMAC imzalı daxili API; Telegram webhook (secret yoxlaması, Phase 2-də tam bot).
- **Job Runner (Python):** imzalı Control klienti, `run_operation` (məcburi ödəniş qapısı).
- **Testlər:** Worker 20/20 (Miniflare, real D1 mühərriki), Runner 7/7. ARCHITECTURE §7-dəki məcburi testlər daxildir:
  50 paralel rezervdən dəqiq limit qədəri keçir; batch rollback; eyni açarla paralel iş yalnız bir dəfə icra olunur; runner ölümü (3 ssenari) təkrar ödəniş yaratmır;
  Addendum nümunəsi (2,00 / 2,60 / 2,20 + 0,50) bloklanır; 250 / 300 AZN qaydası; kredit 130% və 10 000 aylıq limit; approval yalnız bir dəfəlik, sərt limit təsdiqlə keçilmir.
- CI (`ci.yml`) və deploy workflow-u (`deploy-worker.yml`, Cloudflare açarları gələndə avtomatik işləyir).
- Config: `config/budget.yaml`, `credits.yaml`, `model_policy.yaml`, `platforms.yaml`; serial manifesti `series/akif-usta/series.yaml`.

## Yaradıcı bilik bazası (2026-12-19)
- D-30: video generasiyası yalnız Higgsfield (Flow çıxarıldı). D-31/D-32: Director Knowledge V2.2 və Screenwriter Knowledge V2 təsdiqləndi (fayllar private project files-da). D-33: son 2 epizodun təkrarlanmaması qaydası GUIDELINE-dır.
- Qalan sinxronizasiya: PROJECT_SPEC (R-50…R-80), ARCHITECTURE, ROADMAP və kodda Flow adları hələ Higgsfield-ə uyğunlaşdırılmayıb.

## İstifadəçidən gözlənilən (yalnız hesab və açarlar)
1. Telegram bot (BotFather, ad "Akif Usta") → `TELEGRAM_BOT_TOKEN` GitHub Secret.
2. Cloudflare API token + Account ID → `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` GitHub Secrets.
3. Köhnə Master Specification mətni (birləşdirmə üçün).

## Xərclər
| Mənbə | Məbləğ |
|---|---|
| Bu günə qədər development | 0 AZN |
| Əvvəlki fal.ai testləri | ~$8,06 |

## Növbəti
- Phase 1 tamamlanması: real D1-də deploy və eyni testlərin real database-də yoxlanması (Cloudflare açarları lazımdır).
- Phase 2: Telegram botu (status mesajı, approval kartları, Resume).

## Bloklar
| Blok | Təsir |
|---|---|
| Cloudflare açarları yoxdur | Deploy və real D1 testi gözləyir |
| Telegram bot token yoxdur | Phase 2 real testi gözləyir |
| Google kartı | Flow abunəsi → Phase 2Q və sonrası |
