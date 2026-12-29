# PROJECT_STATUS: AKİF USTA

Son yenilənmə: 2026-12-29 · **Rejim: hər ödənişli iş istifadəçinin ayrıca limiti ilə (D-78). Phase 2, 3, 5, 6, 7, 8 lokal olaraq hazırdır və testlərdən keçir; canlı xidmətlər (Telegram, Cloudflare, R2, YouTube) qoşulmayıb, ödənişli addım yoxdur.**
Funksiyaların dəqiq statusu: `docs/CAPABILITIES.md`. Qoşulma: `docs/SETUP_IPAD.md`. R2 qərarı üçün: `docs/R2_ACTIVATION_REPORT.md`.

## Mərhələlər

Statuslar: ✅ lokal hazır və test olunub · 🧪 canlı yoxlanmayıb · 🎭 Mock · 🔄 Davam edir · ⛔ Blok · ⚪ Başlanmayıb

| Faza | Status | Hazırdır | Qalıb / blok |
|---|---|---|---|
| 0 Hazırlıq | 🔄 | Sənədlər, repo, CI (vaxt limitləri, hygiene yoxlaması), config, kanon | ⛔ bot token və Cloudflare açarları (istifadəçi); ⛔ köhnə Master Spec |
| 1 Core: Gateway, Cost/Credit, approvals | ✅ · 🧪 | Real D1 mühərrikində testlər | ⛔ real Cloudflare D1 (açarlar) |
| 2 Telegram Control Center | ✅ · 🧪 | Pin edilmiş canlı status, pause/resume/cancel/retry, büdcə kartı, kredit girişi, klip qəbulu, köhnə düymələrin ləğvi, idempotent callback-lər | ⛔ canlı test (token) |
| 2Q Keyfiyyət testi | ✅ (manual) | Higgsfield 9:16 testi (yalnız stil/səs referansı) | ⚪ bir 16:9 test, ayrıca təsdiqlə (D-41); format o vaxta qədər kilidlənmir |
| 3 Asset storage | ✅ lokal · 🎭 R2 | Lokal adapter, kateqoriyalar, sha256 yoxlaması, dublikat, qoruma, cleanup (dry-run); R2 adapteri yazılıb, söndürülüb | ⛔ R2 aktivləşdirmə: istifadəçinin qərarı (D-47) |
| 4 Paket generatoru | ✅ lokal | Hər səhnə üçün BİR kopyalanan mesaj, bloklayıcı yoxlamalar | ⚪ Ep01 təsdiqi; Higgsfield manualdır |
| 4S Seçici bərpa | ✅ lokal | Yalnız-səs əvəzi; vizual lip-sync = insan yoxlaması | ⛔ TTS/lip-sync provider |
| 5 Montaj | ✅ lokal | Kəsmə, keçidlər, subtitr (AZ hərfləri), musiqi ducking, room tone, -16 LUFS, QC | ⚪ real epizod materialı |
| 6 Smart Adaptive Crop | ✅ lokal | YuNet üz aşkarlama (stilizə üzlərdə yoxlanıb), A/B/C/D, hamar hərəkət, manual override | ⚠️ pişik avtomatik tanınmır → manual keyframe |
| 7 Başlıq, description, thumbnail | ✅ lokal | AZ başlıqlar, nömrələmə, hashtag, kadr seçimi | |
| 8 Publishing | ✅ | Real YouTube private upload (D-90), dublikat qoruması, bərpa, thumbnail | OAuth tətbiqi "Testing" rejimindədir: açar 7 gündən bir yenilənir |
| E2E dry run | ✅ | 13 xəta ssenarisi + real kliplərlə media axını | |
| 9 Pilot (80 san) | ⚪ | — | 16:9 test və təsdiqlər |

## Seriya zənciri (2026-12-29, D-78)
- **İşləyir:** `akif.episode`: bir plan faylı, kredit limiti (dublikat və limit bloku), avtomatik keyfiyyət yoxlaması (dodaq, danışıq, kimlik, kamera), montaj, tam ekran 9:16, outro, yekun yoxlama. Köhnə kliplərlə 0 kreditlik tam sınaq keçib və ilk tam seriya bu zəncirlə hazırlanıb (istifadəçinin baxışını gözləyir). Bələdçi: `docs/EPISODE_PIPELINE.md`.
- **Seriya 1:** hazırdır, yekun təsdiq gözlənilir. **Seriya 2 (Kirvə):** 90 saniyəlik 16:9 versiya istifadəçi tərəfindən qəbul edildi (D-88, GR-05), yayımlanmayıb. Xərc: 48 saniyəlik ilk versiya ilə birlikdə 174 kredit, yekun düzəliş 0. Daimi standart: `canon/production-standard.md` (D-81).
- **Qeyd:** Generasiya yalnız Claude sessiyasından (Higgsfield MCP), GitHub Actions-dan yox. Yayım avtomatik deyil.

## İstehsal yaddaşı və keyfiyyət sistemi (2026-12-29, D-86, R-320…R-326)
- **İşləyir (testlərlə):** `preflight`, yoxlama vərəqi, `compare`, `track`, avtomatik öyrənmə, `costs`, `deliver`, 5 dəqiqəlik yoxlamanın özü başlaması.
- **Hələ sübut olunmayıb:** təkrar xərcin nə qədər azalması yalnız növbəti seriyada ölçüləcək.

## Kadr spesifikasiyası və davamlılıq (2026-12-29, D-87, R-330…R-337)
- **İşləyir (testlərlə və «Kirvə»nin real materialı ilə, 0 kredit):** texniki kart, `board`, `card`, prompt generatoru, məkan sxemi, davamlılıq / kamera / fizika / dialoq kilidləri, saniyəlik yoxlama şəkilləri, hər kəsimin yoxlanması, `scope`.
- **Hələ sübut olunmayıb:** kartdan yaranan promptla hələ heç bir klip generasiya olunmayıb. İlk nəticə növbəti seriyada görünəcək.

## Universal outro (2026-12-29, D-76)
- **Hazır və kilidli:** GOLDEN OUTRO MASTER, 6 saniyə, 16:9 və 9:16 (private storage). Hər seriyaya `python -m akif.outro append` ilə qoşulur, 0 kredit. Real epizod parçasında hər iki formatda yoxlanılıb.


## İstifadəçidən gözlənilən (minimum)
1. Telegram bot + Cloudflare token + GitHub Secrets: `docs/SETUP_IPAD.md` (pulsuz).
2. Açıq PR-ları birləşdirmək üçün təsdiq.
3. R2 qərarı: `docs/R2_ACTIVATION_REPORT.md`.
4. Bir 16:9 Higgsfield testi üçün ayrıca təsdiq (~10 kredit, müşahidə).
5. AKIF_VOICE, SEYMUR_VOICE fayllarını bot işləyəndən sonra göndərmək; ALEXANDER_VOICE gözlənilir.

## Xərclər
| Mənbə | Məbləğ |
|---|---|
| Development (bütün fazalar) | 0 AZN |
| Seçici bərpa + audit (2026-12-19) | 0 AZN, 0 kredit |
| Zero-cost fazalar 2-8 + dry run (2026-12-20) | 0 AZN, 0 kredit |
| Əvvəlki fal.ai testləri | ~$8,06 |
| Higgsfield Muse Video 2.0 testi (istifadəçi, manual) | 10 kredit (müşahidə) |

## Məlum texniki borclar
- PROJECT_SPEC R-50…R-80 və ARCHITECTURE-in bəzi yerləri hələ Flow adlarını işlədir (D-30 üstündür).
- R2 adapteri yazılıb, amma canlı R2-də yoxlanmayıb (söndürülüb).
- Pişik (Şupçelnik) üçün avtomatik detektor yoxdur: crop manual keyframe ilə.
- Vizual lip-sync avtomatik yoxlanmır: hər dəyişiklik insan yoxlaması tələb edir.
