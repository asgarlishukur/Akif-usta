# Səs və musiqi — APPROVED

## Dialoq
- Danışıq Bakı dili, ədəbi deyil; emosional nidalar. Seymur Neftçala ləhcəsi, sakit.
- RETIRED (D-71 ilə əvəz olunub): 2026-12-17-nin "modelin öz səsi saxlanılır" yanaşması. İndi təsdiqlənmiş səs yazısı qalır, klipin öz danışığı istifadə olunmur.
- ElevenLabs: 2026-12-28-dən daimi səslər `eleven_v4` ilə yaradılır (aşağıdakı bölmə); əvvəlki `eleven_v3` qaydasını əvəz edir. multilingual_v2 rədd edilib; "Creative" (stability 0) süni səslənir, stability ~0.5.

## Musiqi — APPROVED (istifadəçi 2026-12-29, D-80)
- Serialın daimi musiqisi **SERIES_MUSIC_01**-dir: sitkom üslubunda qısa keçid səsləri (pizzikato, klarnet, faqot) və danışığın altında çox zəif, oynaq fon. Motiv orijinaldır və bütün seriyalarda eynidir.
- Yerləri: giriş motivi, səhnə keçidləri, zarafatın vurğusu; gərginlikdə yüksəlir, nəsə tərs gedəndə düşür. Ən güclü zarafatda musiqi susur.
- Səviyyə: boşluqlarda danışıqdan ~5-10 dB, danışığın altında ~13-17 dB aşağı. Outronun üstünə musiqi qoyulmur.
- Fayllar private storage-dədir, üzərinə yazılmır. Əvvəlki saz/ud/akkordeon üslubu (2026-12-15) bununla əvəz olunur.

## Daimi səslər (istifadəçi təsdiqi 2026-12-28, D-61) — APPROVED
- **Akif:** ElevenLabs səsi "Barış": yaşlı, mehriban, bir az istehzalı dayı səsi; `eleven_v4`, stability 0.5, montajda temp x1.12.
- **Seymur:** ElevenLabs səsi "Tural": yüngül, maraqlı, sadəlövh; `eleven_v4`, stability 0.5, temp dəyişmir.
- **Əlövsət (30 yaş):** ElevenLabs səsi "Aslan": gənc, canlı, şən, bir az şuluq; `eleven_v4`, stability 0.5, temp və tembr dəyişmir (istifadəçi seçimi 2027-01-02).
- Hər ikisi: danışıq axıcı və iti, mətndə "..." yoxdur; aşağı tezliklər kəsilir, səs səviyyəsi bərabərləşdirilir.
- Əvvəlki səslər ("Akif Usta" və Seymurun klonlanmış səsi) rədd edilib: qalın, yavaş, axıcı deyil. Köhnə Higgsfield səs referansları (AKIF_VOICE, SEYMUR_VOICE) yeni videolarda istifadə olunmur.
- Səs ID-ləri və etalon yazılar yalnız private yaddaşdadır.
- Hazır dialoq yazısı videoya audio referans kimi verilir, dodaqlar ona uyğunlaşdırılır; montajda təsdiqlənmiş orijinal yazı qalır (D-71).

## GOLDEN VOICE REFERENCE (istifadəçi təsdiqi 2026-12-29, D-77) — APPROVED
- Etalon yazılar private storage-dədir (`GOLDEN_VOICE_REFERENCE`): **GV-01 Akif** ("Barış"), **GV-02 Seymur** ("Tural"), **GV-03 "Plyonka" müştərisi** ("İbrahim", yalnız bu epizod üçün, daimi personaj deyil).
- Hər yeni replika bu yazılarla müqayisə olunur: tembr, hündürlük, temp. İstifadəçi cüzi fərqləri hələlik qəbul edir; səsin özü və ya temp nəzərə çarpan dərəcədə dəyişibsə, replika istifadə edilmir.
- Etalon fayllar silinmir və üzərinə yazılmır. Akif və Seymurun səsi istifadəçinin icazəsi olmadan dəyişdirilmir.
- Qalan bütün personajlar üçün yalnız Azərbaycan səsləri seçilir, türk səsi yox.
- Tələffüz və yazılış: "dalni" ("dalnı" yox; rus dilindəki kimi yumşaq "l"), "arjinal" ("orijinal" yox). "BMW" danışıqda "be-em-ve" (BMV) deyilir, "be-em-dablyu" yox; səsləndirmədə "Be-em-ve" yazılır.
- Kadrda deyilən hərəkət (məsələn, "sağı yandırıb, sola döndü") replikadan əvvəl 1-2 saniyə aydın görünməlidir.

## Səs referansları və düzəlişlər (2026-12-19, D-34, D-36)
- Akif və Seymurun səs referansı **APPROVED** (yuxarıdakı bölmə). Şupçelnik və Aleksandrın səs referansı **PENDING**.
- Səhnənin səsi pis olsa bütün səhnə yenidən yaradılmır: yalnız həmin replika dəyişdirilir, video və digər səslər saxlanılır (PROJECT_SPEC §21).

## Multitrack və sinxron (D-44, R-220…R-224; istifadəçi 2026-12-19)
- Məntiqi track-lar: AKIF_VOICE, SEYMUR_VOICE, ALEXANDER_VOICE, CUSTOMER_01, CUSTOMER_02, OTHER_CHARACTERS, ROOM_TONE, AMBIENCE, SFX, MUSIC, ORIGINAL_MIX.
- Generasiyadan gələn bir qarışıq səs `MIXED_AUDIO` kimi qeyd olunur; ayrıca personaj track-ı varmış kimi göstərilmir.
- Müddət sinxronu ≠ zaman xətti sinxronu ≠ vizual fonem-ağız sinxronu. Vizual lip-sync yoxlanmayıbsa: insan baxışı lazımdır.
- Bütün Azərbaycan dialoqu təbii Azərbaycan tələffüzü ilə; türk tələffüzü, robotik ifa yoxdur.
