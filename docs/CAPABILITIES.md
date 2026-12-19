# Nə real işləyir, nə simulyasiyadır, nə provider-dən asılıdır

Son yoxlama: 2026-12-19. Testlər: Worker 62/62 (Miniflare, real SQLite/D1 mühərriki), Runner 25/25 (real FFmpeg).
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
| Lip-sync vaxt yoxlaması (başlanğıc/son) | REAL | Yalnız səs əsaslı; ağız hərəkətinin video analizi yoxdur |
| Temp (±6%), səviyyə, küy təmizləmə, SFX, vaxt sürüşdürmə, kəsmə | REAL | Kəsmə videonu yenidən kodlayır (dəqiq kəsim üçün) |
| Telegram kartları, menyular, AZ/EN/RU mətn anlama | REAL, canlı yoxlanmayıb | Telegram API-siz test olunub (outbox). Bot token gözlənilir |
| Telegram webhook + sahib chat-ının təyini (deploy) | REAL, canlı yoxlanmayıb | `telegram_setup.py` saxta Telegram API ilə test olunub |
| Deploy (D1, Worker, secrets) | REAL, canlı yoxlanmayıb | Manual düymə ilə; Cloudflare açarları gözlənilir |
| Asset storage | MOCK | Lokal qovluq (content-addressed). R2 adapteri yazılmayıb (R2 aktiv deyil) |
| Səs generasiyası (TTS) | MOCK / PROVIDER | Yalnız test mock-u; real provider seçilməyib və təsdiqlənməyib |
| Sahibin göndərdiyi səs yazısının runner-ə endirilməsi | PROVIDER | Telegram token + R2 lazımdır |
| Səs ayırma (Demucs) | PROVIDER (pulsuz, yoxlanmayıb) | Quraşdırılmayıb; keyfiyyət testi lazımdır |
| Lokal lip-sync (ağız hərəkətini dəyişmək) | PROVIDER | Ödənişli; təsdiq yoxdur |
| Higgsfield yalnız-səs / bir danışanın əvəzi / lokal video redaktəsi / API | PROVIDER (yoxlanmayıb) | UNVERIFIED |
| Kadr və ya səhnə bərpası | PROVIDER (manual) | Higgsfield-də sahib tərəfindən manual; sistem paket və xərc göstərir |
| Mode B (audio-first) | Hazırlıq | Cədvəllər var, `mode_b_enabled: false`, Worker rədd edir |
| Səs referansları AKIF_VOICE, SEYMUR_VOICE | Təsdiqli, fayl yoxdur | Fayllar private storage-ə yüklənənə qədər "mövcud deyil": süni səs yaradılmır |
