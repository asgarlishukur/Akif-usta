# Canon: AKİF USTA

Serialın daimi bilik bazası. Ssenari, şəkil promptu və video promptu yazmazdan **əvvəl** həmişə oxunur (CLAUDE.md §4a).

## Status səviyyələri
- **APPROVED (kanon, kilidli):** istifadəçi təsdiqləyib. İstifadəçinin açıq icazəsi olmadan dəyişdirilmir.
- **PROPOSED:** Claude-un təklifidir və ya istifadəçi hələ təsdiqləməyib. Ssenaridə istifadə oluna bilər, amma kanon sayılmır.
- **RETIRED:** artıq istifadə olunmur (tarix üçün saxlanılır).

## Fayllar
| Fayl | Məzmun |
|---|---|
| `production-standard.md` | **Daimi istehsal standartı (D-81):** istifadəçinin bütün kommentləri bir siyahıda, hər seriyadan əvvəl oxunur |
| `../memory/` | **İstehsal yaddaşı (D-86):** keçmiş problemlər, keyfiyyət meyarları, uğurlu nümunələr. Hər generasiyadan əvvəl `preflight` ilə oxunur |
| `characters.md` | Personajlar: görünüş, xarakter, danışıq, səs, münasibətlər |
| `locations.md` | Yağlı Döngə sexi, Akif Ustanın dükanı, qonşu dükanlar |
| `vehicles.md` | Avtomobillər |
| `story.md` | Hekayə kanonu, arxa plan, daimi zarafatlar, epizodlar |
| `style.md` | Vizual üslub, rejissorluq və montaj qaydaları, prompt qaydaları |
| `audio.md` | Səs və musiqi kanonu |
| `references.md` | Referans şəkillərin indeksi (fayllar private storage-dədir) |
| `CHANGELOG.md` | Kanondakı hər dəyişiklik: tarix, nə dəyişdi, kim təsdiqlədi |

## Qaydalar
1. İstifadəçi yeni məlumat verəndə Claude uyğun faylı özü yeniləyir və `CHANGELOG.md`-ə yazır.
2. APPROVED məlumatla ziddiyyət varsa, Claude dəyişmir: istifadəçidən soruşur.
3. Repo public-dir: şəkillər, səs faylları, şəxsi məlumatlar və hesab ID-ləri burada saxlanılmır, yalnız təsvir və indeks.
4. İstifadəçinin qəsdən yazdığı yazılış (məs. "Stalova", "Axrana", "Kulşitel") olduğu kimi saxlanılır.
