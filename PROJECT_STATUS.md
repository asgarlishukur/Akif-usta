# PROJECT_STATUS: AKİF USTA

Son yenilənmə: 2026-12-19 · Cari faza: **Phase 1 (core) + Phase 4S (seçici bərpa) kodu yazılıb və test olunub; ödənişli istehsal dayandırılıb**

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

## Seçici bərpa və personaj kimliyi (2026-12-19, PROJECT_SPEC §21, D-34…D-37)
- **Hazır və test olunub (pulsuz):** migrasiya `0002` (personajlar, səhnə versiyaları, replikalar, track-lar, düzəlişlər, Telegram tokenləri/outbox; təsdiqlənmiş asset və versiyalar trigger-lə qorunur);
  düzəliş planlayıcısı (ucuzdan bahaya, xərc müqayisəsi, qalan kredit/büdcə, NAMƏLUM qiymət = maksimum məbləğ təsdiqi); Gateway inteqrasiyası (dublikat ödəniş yox, sərt limit);
  Telegram səhnə kartı (12 düymə), "Səsi dəyiş" menyusu (yalnız səhnədəki personajlar), AZ/EN/RU mətn düzəlişləri, səs yazısı yükləmə; versiyaya pulsuz qayıtma; kəsilmiş işlərin bərpası;
  runner: FFmpeg yalnız-səs əvəzi (video stream copy, pəncərədən kənar bit-bərabər), lip-sync yoxlaması, temp/səviyyə/küy/kəsmə düzəlişləri, provider interfeysləri, mock provider, content-addressed storage interfeysi, personaj identity blokları.
- **Testlər:** Worker 58/58, Runner 19/19 (10 tələb olunan ssenarinin hamısı).
- **Simulyasiya:** audio generasiya yalnız mock (test), storage yalnız lokal qovluq (R2 adapteri Cloudflare açarlarını gözləyir).
- **Provider-dən asılı:** audio provider, lokal lip-sync, Higgsfield yalnız-səs/danışan əvəzi (yoxlanılmayıb), Demucs ayırma testi, Mode B.

## Universal outro (2026-12-29, D-76)
- **Hazır və kilidli:** GOLDEN OUTRO MASTER, 6 saniyə, 16:9 və 9:16 (private storage). Hər seriyaya `python -m akif.outro append` ilə qoşulur, 0 kredit. Real epizod parçasında hər iki formatda yoxlanılıb.

## Yaradıcı bilik bazası (2026-12-19)
- D-30: video generasiyası yalnız Higgsfield (Flow çıxarıldı). D-31/D-32: Director Knowledge V2.2 və Screenwriter Knowledge V2 təsdiqləndi (fayllar private project files-da). D-33: son 2 epizodun təkrarlanmaması qaydası GUIDELINE-dır.
- Qalan sinxronizasiya: PROJECT_SPEC (R-50…R-80), ARCHITECTURE, ROADMAP və kodda Flow adları hələ Higgsfield-ə uyğunlaşdırılmayıb.

## İstifadəçidən gözlənilən (yalnız hesab və açarlar)
1. Telegram bot (BotFather, ad "Akif Usta") → `TELEGRAM_BOT_TOKEN` GitHub Secret.
2. Cloudflare API token + Account ID → `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` GitHub Secrets.
3. Köhnə Master Specification mətni (birləşdirmə üçün).
4. Telegram-da botun yazdığı chat id (`OWNER_CHAT_ID`) bot yaradılandan sonra avtomatik götürüləcək.
5. Daimi personajların səs referansları (4-ü də PENDING) və Aleksandrın reference sheet-i: təsdiq üçün.

## Xərclər
| Mənbə | Məbləğ |
|---|---|
| Bu günə qədər development | 0 AZN |
| Seçici bərpa işi (2026-12-19) | 0 AZN, 0 kredit |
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

## Epizod 1 "Plyonka" (2026-12-29)
- Ssenari, referans şəkilləri və səslər hazırdır (GOLDEN VOICE REFERENCE, D-77). Kliplər bir-bir çəkilir, hər biri ayrıca təsdiqlə.
