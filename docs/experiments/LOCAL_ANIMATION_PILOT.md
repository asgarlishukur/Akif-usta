# Lokal animasiya pilotu: su pompası səhnəsi (yanaşma A)

Tarix: 2026-12-26 · Branch: `experiment/local-animation-engine` · Status: **pilot hazırdır, istifadəçinin baxışı gözlənilir**
Xərc: 0 AZN, 0 kredit. Yeni Higgsfield və ya Veo generasiyası yoxdur. `main`, kanon və mövcud asset-lər dəyişməyib.
Videolar repo-da deyil (repo public-dir), private storage-dədir.

## Nə hazırlandı
15,6 saniyəlik 3 plan: Seymur pompanı qaldırıb danışır → müştərinin səssiz şübhəli baxışı → Akif donub qalır, sonra danışır və çiyin çəkir.
Giriş: 3 mövcud kadr + mövcud iki replika səsi + bir YAML təsviri (`series/akif-usta/animation/pilot_pump.yaml`). Əl ilə maska, rig və 3D model yoxdur.

`runner/akif/localanim/`:
| Fayl | İş |
|---|---|
| `analysis.py` | üz nöqtələri, personajın kəsilməsi, dərinlikdən əldə tutulan əşyanın avtomatik tapılması |
| `face.py` | üz mesh-i, ağız, dişlər, göz qapağı, baxış, qaş |
| `scene.py` | fonun doldurulması, qatlar, baş, bədən, çiyin, əşya, kamera |
| `lipsync.py` | Rhubarb `phonetic` + səs gücü → ağız |
| `motion.py` | emosiya preset-ləri, göz qırpma, nəfəs, vurğu, rejissor açarları |
| `render.py` | paralel, oflayn render → FFmpeg |
| `provider.py` | Gateway adapteri: xərc 0, `config/local_animation.yaml`-da default söndürülü, başqa provider-ə keçid yoxdur |

Provider seçici bərpa sisteminə (`regen`) hələ qoşulmayıb və production onu çağırmır.

## Ölçülənlər
| Göstərici | Nəticə |
|---|---|
| Render, 1080p | 374 kadr / 39 san = 105 ms/kadr (4 vCPU, GPU yox) |
| Render, 720p | 374 kadr / 22–26 san |
| Həftəlik 640 san (15 360 kadr), 1080p | ~27 dəqiqə (yuxarıdakı sürətdən hesab) |
| Təkrarlanma | 720p iki dəfə render olundu, kadrların sha256-sı eynidir |
| Testlər | Runner: 31/31 keçdi (12 yeni + 19 mövcud). Worker kodu dəyişmədi, testləri işə salınmadı |
| Şəbəkə | render prosesində Python şəbəkə bağlantısı bloklanır, cəhd xəta verir |

## Keyfiyyət: Veo klipləri ilə müqayisə
Eyni səhnə yalnız Veo ilə çəkildiyi üçün birbaşa müqayisə Veo klipləri ilədir. **Ballar Claude-un kadrlara baxaraq verdiyi subyektiv qiymətdir**; səslə ağzın uyğunluğunu Claude eşidə bilmir, onu istifadəçi yoxlamalıdır.

| Meyar | Maks. | Lokal | Səbəb |
|---|:-:|:-:|---|
| Kimlik | 30 | 28 | orijinal piksellər, üz sürüşmür |
| Hərəkət | 20 | 11 | kiçik baş və bədən hərəkəti; Veo-da baş real dönür |
| Lip-sync, mimika | 15 | 8 | ağız formaları sadədir, Veo-nun aktyorluğu xeyli canlıdır |
| Üslub, mühit | 15 | 14 | fon dəyişmir |
| Kamera, komediya vaxtı | 10 | 7 | pauza və reaksiya dəqiq idarə olunur |
| Avtomatlaşdırma | 10 | 8 | maska və rig avtomatik, aktyorluq açarlarını Claude yazır |
| **Cəmi** | **100** | **76** | hədəf 80 |

### Mövcud Higgsfield klipləri ilə müqayisə (2026-12-28)
İstifadəçinin Higgsfield tarixçəsindəki 3 köhnə klip götürüldü (Muse Video 2.0: 10 və 26 san, 9:16; Seedance 2.6 Flash: 26 san, 16:9). Yeni generasiya olmayıb, kredit xərclənməyib. **Heç biri su pompası səhnəsi deyil**, ona görə bu, eyni planın yox, ümumi keyfiyyətin müqayisəsidir. Ballar yenə Claude-un kadrlara baxaraq verdiyi subyektiv qiymətdir, səs qiymətləndirilməyib.

| Meyar | Maks. | Lokal | Higgsfield | Səbəb |
|---|:-:|:-:|:-:|---|
| Kimlik | 30 | 28 | 24 | personajlar tanınır, amma üz və baş forması klipdən-klipə dəyişir |
| Hərəkət | 20 | 11 | 18 | yerimə, maşından düşmə, baş dönməsi, telefon tutma |
| Lip-sync, mimika | 15 | 8 | 12 | mimika xeyli geniş və canlıdır |
| Üslub, mühit | 15 | 14 | 12 | dükan klipdən-klipə fərqlidir |
| Kamera, komediya vaxtı | 10 | 7 | 9 | bir klipdə bir neçə plan, fokus keçidi, ön plan |
| Avtomatlaşdırma | 10 | 8 | 5 | manual generasiya, seçim və kredit |
| **Cəmi** | **100** | **76** | **80** | |

Fərqin mənbəyi hərəkət və aktyorluqdur. Bu, HYBRID qərarını dəyişmir, gücləndirir.

## Görünən qüsurlar
- Göz tam bağlı olanda qapaq hamar görünür (1–2 kadr); uzun yumulu göz üçün yaramır.
- Pompa ən yuxarıda olanda sol qolun kənarı bir az qoşalaşır.
- Baş dönməsi 13°-lə məhdudlaşdırılıb; Akif Veo-dakı kimi müştəriyə tərəf dönə bilmir.
- Barmaqlar ayrıca hərəkət etmir; əl və pompa bir qatdır.

## İlkin qərar: HYBRID
A yanaşması Higgsfield-i **tam əvəz etmir** (76 < 80). Ən uyğun yeri: səssiz reaksiya, dinləyən personaj, qısa replika, insert plan. Böyük jest, dönmə, yerimə və əl işi generativ videoda qalmalıdır. Yekun qərar istifadəçinindir.

## Lisenziyalar (pilotda işləyən hissələr)
MediaPipe kodu və işlədilən model kartları (Face Mesh V2, Blendshape V2, BlazeFace, Multiclass Segmentation): Apache-2.0 · Depth Anything V2 **Small**: Apache-2.0 · Rhubarb: MIT · OpenCV: Apache-2.0 · NumPy, SciPy: BSD · ONNX Runtime: MIT · FFmpeg: ayrıca proqram kimi çağırılır. İlkin plandakı ISNet, LaMa və MobileSAM lazım olmadı və istifadə edilmir.

## Yanaşma C: Mac-da lokal generativ model
İstifadəçi lokal, pulsuz sınağa icazə verib. Mac: 2022 MacBook Pro, M2; RAM hələ məlum deyil.
- 13" M2 modeli 8, 16 və ya 24 GB RAM, 10 nüvəli GPU, 100 GB/s yaddaş sürəti ilə satılıb ([Apple](https://support.apple.com/111869)).
- LTX-in Mac proqramı işə düşəndə **ən azı 15 GB boş RAM** istəyir ([LTX](https://ltx.io/blog/how-to-run-ltx-on-a-mac)). 8 GB: yox. 16 GB: praktiki olaraq yox. 24 GB: mümkündür.
- 24 GB-da LTX-2.5 üçün dərc olunmuş ölçü tapılmadı; M3 Max 128 GB-da 4 san 704×480 klip ~620 san çəkib ([modelfit](https://modelfit.io/blog/ltx-2-5-on-mac/)). M2 bundan xeyli yavaşdır, yəni bir qısa klip üçün onlarla dəqiqə gözlənilir **[QİYMƏT]**.
- Nəticə: 24 GB olsa, bir kliplik sınaq məntiqlidir; həftəlik istehsal üçün bu Mac uyğun görünmür. A yanaşması isə GPU-suz işləyir.

## Təkrar işə salmaq
```
cd runner && pip install -e ".[anim]"
python -m akif.localanim.render ../series/akif-usta/animation/pilot_pump.yaml --root ASSETS --models MODELS --rhubarb RHUBARB --out out.mp4 --height 1080
```
`MODELS`: `face_landmarker.task`, `selfie_multiclass_256x256.tflite`, `depth_anything_v2_vits.onnx`. Linux-da `libegl1` lazımdır.
