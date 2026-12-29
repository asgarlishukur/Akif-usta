# R2 aktivləşdirmə hesabatı (qərar üçün)

Tarix: 2026-12-20 · Status: **R2 aktiv DEYİL** (`config/storage.yaml`: `r2.enabled: false`, D-47). Aktivləşdirmə yalnız istifadəçinin təsdiqi ilə.

## 1. Pulsuz limitlər (Cloudflare rəsmi qiymət sənədi, GitHub mənbəyi)
| Nə | Pulsuz / ay | Limitdən sonra |
|---|---|---|
| Saxlama (Standard) | 10 GB-ay | $0,015 / GB-ay (2027-01-01-dən yeni abunələr üçün $0,0185) |
| Class A əməliyyat (yazma, siyahı) | 1 milyon | $4,50 / milyon |
| Class B əməliyyat (oxuma) | 10 milyon | $0,36 / milyon |
| Egress (endirmə trafiki) | Pulsuz | Pulsuz |

## 2. Ödəniş üsulu
- **Yoxlanmayıb.** Rəsmi sənəd səhifəsi bu mühitdən açılmadı. Üçüncü tərəf bələdçilərinə görə R2-ni pulsuz limitdə belə işə salmaq üçün Cloudflare hesabına kart əlavə etmək lazımdır. Bu doğrudursa, limit aşılanda avtomatik ödəniş mümkündür.
- Kart əlavə olunarsa, aşağıdakı həcm sayğacı R2 aktivləşməzdən əvvəl yazılmalıdır.

## 3. Təxmini həcm (lokal test kliplərinə görə: 720p ≈ 6 Mbit/s → 10 san ≈ 7,7 MB)
Həftə: 6×80 + 2×80 san + ~640 san ≈ 1280 san yekun video.
| Nə | Həftəlik |
|---|---|
| Higgsfield klipləri (dublar ×1,5) | ~1,5 GB |
| 16:9 master-lər (1080p) | ~1,3 GB |
| 9:16 Shorts renderləri | ~0,6 GB |
| **Cəmi (təmizləmədən)** | **~3,4 GB** |

Təmizləmədən ilk ay ~14 GB → 10 GB-ı keçir.

## 4. Saxlama siyasəti (təklif, `config/storage.yaml`)
- Təsdiqlənmiş kliplər, referanslar, səs referansları, final master-lər: **qorunur**, silinmir.
- Seçilməyən dublar və aralıq fayllar: təsdiqdən **14 gün** sonra silinir (əvvəl plan, sonra təsdiq).
- 9:16 renderləri publikasiyadan sonra silinə bilər (master-dən yenidən yaradılır).
- Bu siyasətlə həftəlik qalan həcm ≈ 1,0 (təsdiqli kliplər) + 1,3 (master) ≈ **~2,3 GB**.

## 5. Mümkün xərc
| Ay | Saxlanan həcm | Ödənişli hissə | Təxmini xərc |
|---|---|---|---|
| 1 | ~10 GB | 0 | 0 |
| 3 | ~30 GB | ~20 GB | ~$0,30 (~0,5 AZN) |
| 6 | ~60 GB | ~50 GB | ~$0,75–0,95 (~1,3–1,6 AZN) |
| 12 | ~120 GB | ~110 GB | ~$1,65–2,05 (~2,8–3,5 AZN) |
Əməliyyat sayı (bir neçə min/ay) pulsuz limitdən çox aşağıdır. Xərc 300 AZN limitinə daxil edilir.

## 6. Qoruma tədbirləri
- Hazırdır: R2 adapteri `enabled: false` olduqda və ya açar yoxdursa işləmir; cleanup yalnız təsdiqlə.
- Aktivləşdirmədən əvvəl yazılacaq: həcm sayğacı, 80%-də Telegram xəbərdarlığı, limitə çatanda yükləməni dayandırmaq.

## 7. Qərar variantları
1. **Hələlik lokal saxlama** (tövsiyə, pilot üçün kifayətdir): 0 AZN.
2. R2-ni pilotdan əvvəl aktivləşdirmək: kart lazım ola bilər, ilk ay ~0 AZN.
