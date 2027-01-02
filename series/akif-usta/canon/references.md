# Referans şəkillərin indeksi

Fayllar bu public repo-da **saxlanılmır**. Mənbə: layihənin private faylları (`reference/`), Phase 3-dən sonra private R2 Asset Library (sha256 adı ilə).

| Kod / fayl | Nədir | Status |
|---|---|---|
| reference/akif-sheet-v2.png | Akif Usta Stil v2 sheet | APPROVED (aktiv) |
| reference/seymur-sheet-v2.png | Seymur Stil v2 sheet | APPROVED (aktiv) |
| reference/supcelnik-final.png | Şupçelnik sheet | APPROVED |
| reference/akif-usta-sheet.png | Akif köhnə sheet (eynək, qələm, saat ilə) | RETIRED (Stil v2 ilə əvəz) |
| reference/sex-final-yagli-donge.png | Yağlı Döngə sexi, yuxarıdan (köhnə plan) | RETIRED (2026-12-28, istifadəçi göz səviyyəsindəki planı seçdi, D-63) |
| reference/akif-dukan-ici-final.png | Akif dükanı interyer | APPROVED |
| reference/akif-dukan-plan.png | Dükanın plan sxemi | APPROVED |
| reference/kadrlar-v2/k02, k04, k11, k21 | Stil v2 kadrları (təsdiqlənmiş görünüş) | APPROVED |
| reference/kadrlar/k01-k10 | Köhnə üslubda kadrlar (k10 həyət təsdiqlənməyib) | RETIRED (Stil v1) |
| reference/kadrlar-qisa/p09-p15 | "Böyük səhv" nümunə kadrları | DRAFT |
| reference/test-kadrlar/* | Testlər, *-v1-realistik köhnə realist versiyalar | RETIRED |
| reference/ref-analiz/* | Referans kanal analiz kadrları (başqa kanal, yalnız analiz üçün) | — |
| reference/paket/ (İ1-İ5, F1-F4, M1-M2, H1-H3, S1-S2, Q1-Q2, P1-P8, A1-A3) | Reference pack (Flow üçün) | Gözlənilir |

## Master referanslar (2026-12-28, D-62)

Texniki reyestr: `../references.yaml`. Hər video sorğusuna uyğun referansları `runner/akif/regen/references.py` özü əlavə edir. Higgsfield media ID-ləri yalnız private layihə fayllarındadır.

| Kod | Nədir | Status |
|---|---|---|
| AKIF_MASTER | Akif sheet + mehriban/hiyləgər/gülən ifadələr | APPROVED |
| SEYMUR_MASTER | Seymur sheet | APPROVED |
| SUPCELNIK_MASTER | Şupçelnik sheet | APPROVED |
| ALEKSANDR_MASTER | Aleksandr sheet | APPROVED |
| ELOVSET_MASTER | Əlövsət (Əli) sheet | APPROVED |
| MOTOSIKLET_MASTER | Akifin lyulkalı solğun qırmızı motosikleti, dörd tərəfdən görünüş | APPROVED (istifadəçi, 2027-01-01) |
| ELI_VAZ_2107 | Əlinin qara VAZ-2107-si, Əli Usta fasadı | APPROVED |
| YAGLI_DONGE_EXTERIOR | Həyətin 8 göz səviyyəsi bucağı | APPROVED (məkan üçün əsas mənbə) |
| AKIF_GARAGE_INTERIOR | Akifin qarajı, neytral işıq, yuxarıdan plan | APPROVED |
| AKIF_TEA_CORNER_01 | Çay və nərd küncü, 2 bucaq | APPROVED |
| AKIF_VOICE_MASTER, SEYMUR_VOICE_MASTER | "Barış" və "Tural" nümunə replikaları | APPROVED |
| GOLDEN_REFERENCE_01 | 75222.mp4: Akif və Seymur, 10 san. Yalnız xarakter, mimika və üslub üçün; otağı və səsi əsas deyil | APPROVED |
| AKIF_SMILE_01 | GR-04: Akifin mehriban, bic təbəssümü, istifadəçinin seçdiyi iki an (2026-12-28). Qaş çatmaq və gözü çox qıymaq yoxdur. Səhnədə istənəndə ümumi ifadə lövhəsini əvəz edir | APPROVED |
| GR-05 | Bütöv seriya «Kirvə», 90 san, 16:9: hekayə axını, komediya ritmi, kamera, aktyorluq, səs, montaj üçün etalon. Private saxlanılır, dəyişdirilmir, video referans kimi göndərilmir. Rədd edilmiş K, T (3-cü kadr), P (4-cü kadr) və E-nin əvvəli rədd edilmiş qalır | APPROVED |
| TOYOTA_CAMRY | Gümüşü Camry (müvəqqəti müştəri maşını), yalnız maşın, otaq yox | APPROVED |

### Şəkillərdəki məlum səhvlər (prompt düzəldir, şəkil dəyişdirilmir)
- Geniş həyət şəkillərində Akifin sağında hələ "İCARƏYƏ VERİLİR" yazılıb; düzgünü "ƏLİ USTA".
- PolnuBak şüarı yalnız sağ sıra şəklində düzgündür ("Qarnın da dolsun, bakın da").
- Tağda "Sanaye Sexi" yazılıb, kanon "Sənaye Sexi"dir. İki bucaqda "Motor Hakimi" yazılıb, düzgünü "Motor Həkimi".
- Əli Usta fasadı şəklində Akifin qarajının içi təsdiqlənmiş interyerdən fərqlidir; interyer üçün istifadə olunmur.

### İstifadəçidən aydınlaşdırılmalı fərqlər
- Akifin baş ölçüsü: kanon ~1.3x, master mətn ~1.4x. Şəkil əsasdır. (Yaşı həll olundu: 48, D-66.)
- Aleksandrın sheet-i papaqsızdır və saçı açıq qəhvəyidir, kanonda sarışın və ağ papaqlıdır.
- Əlövsət və Aleksandr sheet-ləri foto kimi realdır, Akif və Seymur stilizədir.
- Əlinin maşını: mətn yalnız arxa şüşənin tünd və arxanın aşağı olduğunu deyir, şəkildə arxa yan şüşələr də tünddür və arxa aşağı görünmür.
