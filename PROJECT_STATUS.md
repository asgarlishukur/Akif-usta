# PROJECT_STATUS: AKİF USTA

Son yenilənmə: 2026-12-19 · **Hazırkı mərhələ: Phase 2 (Telegram idarəetməsi) davam edir. Core (Phase 1) və seçici bərpa (Phase 4S) lokal olaraq hazırdır. Ödənişli istehsal dayandırılıb, deploy manualdır (D-39).**
Funksiyaların dəqiq statusu: `docs/CAPABILITIES.md`. Qoşulma təlimatı: `docs/SETUP_IPAD.md`.

## Mərhələlər

Statuslar: ✅ Completed · 🧪 Implemented but not tested (canlı) · 🎭 Mock only · 🔄 In progress · ⛔ Blocked · ⚪ Not started

| Faza | Status | Hazırdır | Qalıb / blok |
|---|---|---|---|
| 0 Hazırlıq | 🔄 | Sənədlər, repo, CI, config, kanon, Higgsfield qərarı (D-30) | ⛔ bot token və Cloudflare açarları (istifadəçi); ⛔ köhnə Master Spec (istifadəçi); ⚪ Weekly Brief şablonu |
| 1 Core: Gateway, Cost/Credit, approvals | ✅ lokal · 🧪 canlı | 62 test real D1 mühərrikində | ⛔ real Cloudflare D1-də təkrar test (açarlar); ⚪ `infra_usage` sayğacları |
| 2 Telegram | 🔄 | Səhnə kartı, 12 düymə, düzəliş menyuları, AZ/EN/RU mətn, outbox, webhook qoşulması | ⚪ pin edilmiş status mesajı (R-100…R-106), büdcə approval kartı, Resume, Higgsfield klipinin Telegram-dan qəbulu və kredit girişi; ⛔ canlı test (token) |
| 2Q Keyfiyyət testi | ✅ (manual) | Higgsfield Muse Video 2.0, 9:16, 10 san, 10 kredit: uğurlu (istifadəçi) | Flow testi D-30 ilə ləğv olunub |
| 3 Asset Library, Brief, Plan | 🔄 | `assets` cədvəli, personaj reyestri, content-addressed storage interfeysi | 🎭 storage yalnız lokal; ⛔ R2 (aktivləşdirmə istifadəçinin qərarı); ⚪ Brief schema, Production Plan |
| 4 Ssenari, shot plan, paketlər | 🔄 (manual) | Ep01 "Üç gün" paketi (PROPOSED), identity blokları kodda | ⚪ kodda shot plan/paket generatoru; istifadəçinin Ep01 təsdiqi |
| 4S Seçici bərpa | ✅ lokal | Versiyalar, planlayıcı, FFmpeg yalnız-səs əvəzi (real klipdə yoxlanıb), lip-sync yoxlaması | 🎭 TTS; ⛔ audio/lip-sync provider, Higgsfield yalnız-səs (yoxlanmayıb), Demucs testi |
| 5 Montaj | ⚪ | FFmpeg primitivləri hazırdır | Səhnələrin birləşdirilməsi, subtitr, musiqi, room tone |
| 6 Adaptive Crop | ⚪ | — | ⚠️ Qərar lazımdır: Higgsfield testi 9:16 idi, spec isə 16:9 master tələb edir (R-16, D-07) |
| 7 Başlıq, description, thumbnail | ⚪ | — | |
| 8 Publishing | ⚪ | — | YouTube OAuth (istifadəçi hesabı) |
| 9 Pilot (80 san) | ⚪ | — | Yuxarıdakılar |

## İstifadəçidən gözlənilən (minimum)
1. Telegram bot + `/start`, Cloudflare hesabı/token, 3 GitHub Secret: `docs/SETUP_IPAD.md` (~20-30 dəq, pulsuz).
2. Ep01 ssenarisinin təsdiqi və 9:16 / 16:9 master qərarı.
3. AKIF_VOICE, SEYMUR_VOICE MP3-lərini Telegram-a göndərmək (bot işləyəndən sonra).
4. Higgsfield kreditləri: istehsal başlayanda, ayrıca təsdiqlə.

## Xərclər
| Mənbə | Məbləğ |
|---|---|
| Development (bütün fazalar) | 0 AZN |
| Seçici bərpa + audit (2026-12-19) | 0 AZN, 0 kredit |
| Əvvəlki fal.ai testləri | ~$8,06 |
| Higgsfield Muse Video 2.0 testi (istifadəçi, manual) | 10 kredit (müşahidə) |

## Məlum texniki borclar
- PROJECT_SPEC R-50…R-80 və ARCHITECTURE-in bəzi yerləri hələ Flow adlarını işlədir (D-30 üstündür).
- Lip-sync yoxlaması yalnız səsə əsaslanır, ağız hərəkətinin video analizi yoxdur.
- Kod daxilində R2 adapteri və Telegram fayl endirilməsi yoxdur (açar/R2 gözlənilir).
