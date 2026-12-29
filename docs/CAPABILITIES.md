# Nə real işləyir, nə simulyasiyadır, nə provider-dən asılıdır

Son yoxlama: 2026-12-20. Testlər: Worker 76/76 (Miniflare, real SQLite/D1 mühərriki), Runner 58/58 (real FFmpeg).
Real ödənişli çağırış heç yerdə yoxdur.

Statuslar:
- **REAL**: kod tam işləyir və real mühərrikdə test olunub (lokal D1 mühərriki, real FFmpeg).
- **REAL, canlı yoxlanmayıb**: kod hazırdır, amma canlı xidmətlə (Telegram, Cloudflare) hələ işə salınmayıb.
- **MOCK**: yalnız test əvəzedicisi var.
- **PROVIDER**: xarici xidmət və ya hesab lazımdır, hələ yoxdur.

| Funksiya | Status | Qeyd |
|---|---|---|
| Operation Gateway (idempotency, lease, resume, reconciliation) | REAL | Lokal D1 mühərriki. Real Cloudflare D1-də yoxlanmayıb (açar yoxdur). |
| Cost Controller (AZN) + Credit Controller (kredit), 130%, 250/300 | REAL | Eyni |
| Səhnə versiyaları, aktiv versiya, pulsuz geri qayıtma | REAL | Trigger-lər təsdiqlənmiş media-nı qoruyur |
| Personaj reyestri (daimi + epizod üzrə), promotion, təkrar xəbərdarlığı | REAL | |
| Düzəliş planlayıcısı (xərc müqayisəsi, ucuz üsul, NAMƏLUM qiymət) | REAL | |
| Yalnız-səs replika əvəzi (FFmpeg) | REAL | Real k04 klipində yoxlandı: video hash eyni, pəncərədən kənar səs bit-bərabər |
| Lip-sync vaxt yoxlaması (başlanğıc/son) | REAL | Yalnız səs vaxtı. 0 ms fərq vizual sinxron sübutu DEYİL: vizual lip-sync həmişə HUMAN_REVIEW_REQUIRED |
| Temp (±6%), səviyyə, küy təmizləmə, SFX, vaxt sürüşdürmə, kəsmə | REAL | Kəsmə videonu yenidən kodlayır (dəqiq kəsim üçün) |
| Telegram kartları, menyular, AZ/EN/RU mətn anlama | REAL, canlı yoxlanmayıb | Telegram API-siz test olunub (outbox). Bot token gözlənilir |
| Telegram webhook + sahib chat-ının təyini (deploy) | REAL, canlı yoxlanmayıb | `telegram_setup.py` saxta Telegram API ilə test olunub |
| Deploy (D1, Worker, secrets) | REAL, canlı yoxlanmayıb | Manual düymə ilə; Cloudflare açarları gözlənilir |
| Asset storage (lokal adapter) | REAL | sha256 adlar, bütövlük yoxlaması, dublikat, APPROVED qoruması, cleanup yalnız təsdiqlə |
| R2 adapteri | REAL kod, söndürülüb | İmza (SigV4) AWS nümunəsi ilə yoxlanıb; canlı R2-yə heç vaxt qoşulmayıb (D-47) |
| Səs generasiyası (TTS) | MOCK / PROVIDER | Yalnız test mock-u; real provider seçilməyib və təsdiqlənməyib |
| Sahibin göndərdiyi səs yazısının runner-ə endirilməsi | PROVIDER | Telegram token + R2 lazımdır |
| Səs ayırma (Demucs) | PROVIDER (pulsuz, yoxlanmayıb) | Quraşdırılmayıb; keyfiyyət testi lazımdır |
| Lokal lip-sync (ağız hərəkətini dəyişmək) | PROVIDER | Ödənişli; təsdiq yoxdur |
| Higgsfield yalnız-səs / bir danışanın əvəzi / lokal video redaktəsi / API | PROVIDER (yoxlanmayıb) | UNVERIFIED |
| Kadr və ya səhnə bərpası | PROVIDER (manual) | Higgsfield-də sahib tərəfindən manual; sistem paket və xərc göstərir |
| Mode B (audio-first) | Hazırlıq | Cədvəllər var, `mode_b_enabled: false`, Worker rədd edir |
| Səs referansları AKIF_VOICE, SEYMUR_VOICE | Təsdiqli, fayl yoxdur | Fayllar private storage-ə yüklənənə qədər "mövcud deyil": süni səs yaradılmır |
| Telegram Control Center (pin status, pause/resume/cancel/retry, büdcə kartı, kredit girişi, klip qəbulu) | REAL, canlı yoxlanmayıb | Saxta Telegram API ilə test; köhnə düymələr state versiyası ilə ləğv olunur |
| Telegram fayl limiti (20 MB endirmə / 50 MB göndərmə) | REAL | Böyük klip üçün AZ izah mesajı; lokal Bot API server hələ yoxdur |
| Multitrack audio manifest | REAL | Provider bir qarışıq fayl verirsə MIXED_AUDIO yazılır, ayrıca personaj track-ı uydurulmur |
| FFmpeg montaj (kəsmə, keçid, subtitr, musiqi ducking, room tone, -16 LUFS, QC) | REAL | Real test kliplərində yoxlanıb |
| Smart Adaptive Crop | REAL (üz) / MANUAL (pişik) | OpenCV YuNet stilizə üzləri tapır; pişik üçün detektor yoxdur → manual keyframe |
| Paket generatoru (bir səhnə = bir kopyalanan mesaj) | REAL | Higgsfield generasiyası manual qalır |
| Başlıq, description, tag, thumbnail kadr seçimi | REAL | Şablon əsaslı, LLM yoxdur |
| YouTube publish | REAL | `python -m akif.publish.youtube` (yalnız private, D-89): "Plyonka" ilə real yoxlanılıb. Test və CI-da `MockYouTube` |
| E2E dry run | REAL (mock provider-lərlə) | 13 xəta ssenarisi + real kliplərlə media axını |
