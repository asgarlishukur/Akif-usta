# Golden Reference — APPROVED (istifadəçi, 2026-12-27)

Bütün yeni Muse klipləri bu etalonla tutuşdurulur. Fayllar private layihə yaddaşındadır (bu public repo-da saxlanılmır), burada yalnız prompt, parametrlər və yoxlama kodları var.

## GR-01 · Şagird su pompası ilə sual verir
| Parametr | Dəyər |
|---|---|
| Model | Muse Video 2.0, "generate" rejimi, Higgsfield MCP |
| Format | 16:9, 720p, 24 kadr/san, 5 san |
| Qiymət | 5 kredit |
| Referanslar (sıra ilə) | @Image1 `kadrlar-v2/k11`, @Image2 `seymur-sheet-v2`, @Audio1 `SEYMUR_VOICE` |
| Replika | "Usta, zibilə niyə? Biz bunları təmizləyib təzə kimi satmırdıq?" |
| Private qovluq | `golden/GR-01-muse-seymur/` (video, prompt, parametrlər, şəkillər, səs referansları, SHA256SUMS) |
| Video sha256 | `308531750b1d799f4c1626077b28a6e650f57f8b7a2d6d3cbf3d9e7afcddcd12` |

### Etalon ölçüləri
- Tələffüz: təmiz Azərbaycan dili, türk tələffüzü yoxdur. Son qərarı istifadəçinin qulağı verir; avtomatik dil tanıma tək sübut deyil.
- Səs: istifadəçi təsdiqləyib. Tembr referansdan bir az yuxarıdır (orta ton təxminən 159 Hz, referans 131 Hz); növbəti kliplər daha uzaq olmamalıdır.
- Temp: danışıq 0,4-cü saniyədə başlayır, cümlələr arası pauza təxminən 0,35 san.
- Final: replika bitəndən sonra təxminən 0,9 san səssiz gözləmə, ağız bağlı.
- Görüntü: kamera tam sabit; üz, geyim, əllər və pompa klip boyu dəyişmir; 9:16 kəsimdə baş, əllər və pompa kadrda qalır.

### Prompt (uğurlu mətn, olduğu kimi)
```text
One continuous locked-off medium close-up, 5 seconds, semi-stylized live-action comedy. The shot starts from the exact composition of @Image1: same framing, pose, face, clothes, prop, light and background. Never mirror or rearrange it.

LANGUAGE, most important: the spoken language is Azerbaijani (az-AZ), exactly like the native speaker recorded in @Audio1. Natural Baku conversational pronunciation, absolutely no Turkish language, vocabulary or intonation. Keep the Azerbaijani open "ə" in zibilə, niyə, təzə and təmizləyib. The word "kimi" starts with a clear K sound.

SETTING: a real, lived-in old car repair workshop, softly blurred behind him: tool wall and workbench on the left, bright open roller door in the centre, one red lift column and stacked black tyres on the right. Cool neutral overcast daylight. Shallow depth of field. No orange or sepia tint.

CHARACTER: identity locked to @Image1 and @Image2, never redesigned: an extremely skinny 19-year-old apprentice with a long thin neck and narrow shoulders, messy curly dark hair, large ears, big brown eyes, thick dark eyebrows, a thin moustache, one small oil smudge on his left cheek, a clean white T-shirt with a small stain, dark blue denim overalls with both straps on. Slightly enlarged head on a normal adult body. He is the only person in frame.

PROP: one old, dirty metal water pump with a rusty round pulley flange, held in both hands in front of his chest. It is heavy and rigid, never changes shape and never leaves his hands.

ACTION:
0.0-0.3 s: head tilted, he looks at his boss, who stands off screen just beside the camera.
0.3-1.4 s: he starts talking right away and asks the first short question, sincerely puzzled, eyebrows going up.
1.4-3.8 s: he says the second sentence at a lively, slightly fast everyday pace, without long pauses, completely innocent. On its first word he lifts the pump about five centimetres and glances down at it once, then looks back up.
3.8-5.0 s: he stops talking and closes his mouth. He blinks once and waits for an answer with wide, honest eyes. He does not smile.

DIALOGUE: only he speaks. @Audio1 is his voice identity reference: imitate its timbre, pitch and Azerbaijani accent, do not replay its words. He says exactly this, once, and nothing else:
"Usta, zibilə niyə? Biz bunları təmizləyib təzə kimi satmırdıq?"
Lip movements match these words precisely and stop when the line ends.

CAMERA: completely locked, eye level, 50mm look, no zoom, no pan, no shake, no cuts. His head, both hands and the whole pump stay inside the central third of the frame, so the shot also works when cropped to vertical 9:16.

SOUND: his voice, clear and close, over a quiet workshop room tone and a faint metallic scrape when he lifts the pump. No music.

FINAL FRAME: mouth closed, eyes wide, waiting, pump held in front of his chest.

No on-screen text, subtitles, captions, logos or letters.
```

## GR-02 · Akif həkim kimi xəbər verir (istifadəçi, 2026-12-27)
Muse Video 2.0, 16:9, 720p, 6 san, 6 kredit. Referanslar: @Image1 `kadrlar-v2/k04`, @Image2 `akif-sheet-v2`, @Audio1 `AKIF_VOICE`. Replika: "Qardaş, əlimizdən gələni elədik. Nasosu itirdik." Private qovluq `golden/GR-02-muse-akif/`, sha256 `92305df92c981387ade34f6cd0903a7366fac36fd17c0bcea2eff3f8cc289117`.
- Etalon: Akifin səs tembri və tələffüzü, pauzada gözlərin enməsi, kədərli susqun final.

```text
One continuous locked-off medium close-up, 6 seconds, semi-stylized live-action comedy. The shot starts from the exact composition of @Image1: same framing, face, clothes, light and background. Never mirror or rearrange it.

LANGUAGE, most important: the spoken language is Azerbaijani (az-AZ), exactly like the native speaker recorded in @Audio1. Natural Baku conversational pronunciation, absolutely no Turkish language, vocabulary or intonation. Keep the Azerbaijani open "ə" in əlimizdən, gələni and elədik. The word "Qardaş" starts with a hard G-like Azerbaijani Q, not a Turkish K.

SETTING: a real, lived-in old car repair workshop, softly blurred behind him: tyre stack and tool wall on the left, a red lift column and a raised silver sedan on the right. Cool neutral overcast daylight. Shallow depth of field. No orange or sepia tint.

CHARACTER: identity locked to @Image1 and @Image2, never redesigned: a short, stocky, broad-shouldered 54-year-old mechanic with a round belly, grey flat cap, neat grey beard, red cheeks, brown eyes, thick dark eyebrows, a thin old pink-red cotton work rag hanging around his neck, a light grey open-collar work shirt with rolled sleeves and a few oil stains. Slightly enlarged head on a normal adult body. He is the only person in frame.

PROP: a plain red rag in his hands.

ACTION:
0.0-0.4 s: he wipes his hands with the red rag and looks at a customer who stands off screen just beside the camera.
0.4-2.4 s: he says the first sentence gravely, exactly like a surgeon coming out of the operating room, but at a natural conversational pace, without dragging the words.
2.4-3.2 s: a heavy pause, he lowers his eyes and breathes out.
3.2-4.6 s: he looks up and says the second sentence with full sorrow.
4.6-6.0 s: he closes his mouth and holds the sad look. He never smiles or winks.

DIALOGUE: only he speaks. @Audio1 is his voice identity reference: imitate its timbre, pitch and Azerbaijani accent, do not replay its words. He says exactly this, once, and nothing else:
"Qardaş, əlimizdən gələni elədik. Nasosu itirdik."
Lip movements match these words precisely and stop when the line ends.

CAMERA: completely locked, eye level, 50mm look, no zoom, no pan, no shake, no cuts. His head and both hands stay inside the central third of the frame, so the shot also works when cropped to vertical 9:16.

SOUND: his voice, clear and close, over a quiet workshop room tone. No music.

FINAL FRAME: mouth closed, sad eyes on the customer, rag in his hands.

No on-screen text, subtitles, captions, logos or letters.
```

## GR-03 · Müştəri ümidlə soruşur (istifadəçi, 2026-12-27)
Muse Video 2.0, 16:9, 720p, 4 san, 4 kredit. Referanslar: @Image1 `kadrlar-v2/k21`, @Image2 `kadrlar-v2/k11`, səs referansı yoxdur. Replika: "Usta, təzəsi var?" Private qovluq `golden/GR-03-muse-musteri/`, sha256 `d3f89ad7348fa322d1774d97d9a571befb0d705184de02204765f7fe604b579a`.
- Müştəri "Təzə detal" epizodunun **müvəqqəti** personajıdır, daimi kanona daxil deyil. Üz kadrı və səs parçası yalnız həmin epizodda sabit referansdır.

```text
One continuous locked-off medium close-up, 4 seconds, semi-stylized live-action comedy. @Image1 is the look reference for the man standing in the background by the open door; bring him into a medium close-up of his own. @Image2 is only the reference for the workshop background and light, not for the person in it.

LANGUAGE, most important: the spoken language is Azerbaijani (az-AZ). Natural Baku conversational pronunciation, absolutely no Turkish language, vocabulary or intonation. Keep the Azerbaijani open "ə" in təzəsi.

SETTING: a real, lived-in old car repair workshop, softly blurred behind him: tool wall and workbench on the left, bright open roller door in the centre, one red lift column and stacked black tyres on the right. Cool neutral overcast daylight. Shallow depth of field. No orange or sepia tint.

CHARACTER: taken from the man in the navy jacket in @Image1: a slim man of about 40 with short dark hair, a neat black moustache, a plain navy jacket over a dark shirt and blue jeans. Slightly enlarged head on a normal adult body, smooth clean skin, in the same semi-stylized look as the other people in @Image1. He is the only person in frame.

ACTION:
0.0-0.6 s: he stands with his hands together in front of him, worried, like a relative in a hospital corridor, looking at the mechanic who stands off screen just beside the camera.
0.6-1.8 s: he asks his short question quietly, with hope.
1.8-4.0 s: he closes his mouth and waits, eyebrows raised. He blinks once.

DIALOGUE: only he speaks. His voice is that of an ordinary Baku man of about 40: medium pitch, calm, dry, close to the microphone. He says exactly this, once, and nothing else:
"Usta, təzəsi var?"
Lip movements match these words precisely and stop when the line ends.

CAMERA: completely locked, eye level, 50mm look, no zoom, no pan, no shake, no cuts. His head and shoulders stay inside the central third of the frame, so the shot also works when cropped to vertical 9:16.

SOUND: his voice, clear and close, over a quiet workshop room tone. No music.

FINAL FRAME: mouth closed, hopeful eyes.

No on-screen text, subtitles, captions, logos or letters.
```

## Dil yoxlaması
Avtomatik dil tanıma GR-02 və GR-03-ü türkcə göstərmişdi, istifadəçinin dinləməsi bunu təsdiqləmədi. Qısa replikada avtomatik nəticə yalnız ipucudur, qərarı istifadəçinin qulağı verir.

## Səs referansları
| Kod | Personaj | Status |
|---|---|---|
| `SEYMUR_VOICE` | SEYMUR | APPROVED; fayl private yaddaşdadır, GR-01-də yoxlanıb |
| `AKIF_VOICE` | AKIF_USTA | APPROVED; fayl private yaddaşdadır, GR-02-də yoxlanıb |

Digər kanon fayllarında bu iki referans üçün "PENDING" və ya "mövcud deyil" qeydi varsa, bu fayl üstündür.

## Yeni klip üçün prompt sırası
LANGUAGE → SETTING → CHARACTER → PROP → ACTION (saniyələrlə) → DIALOGUE → CAMERA → SOUND → FINAL FRAME → "No on-screen text". Dil bloku yuxarıda qalır, hər sözün çətin səsi ayrıca yazılır (məsələn açıq "ə").
