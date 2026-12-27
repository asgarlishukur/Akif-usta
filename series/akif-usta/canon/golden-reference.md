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

## Səs referansları
| Kod | Personaj | Status |
|---|---|---|
| `SEYMUR_VOICE` | SEYMUR | APPROVED; fayl private yaddaşdadır, GR-01-də yoxlanıb |
| `AKIF_VOICE` | AKIF_USTA | APPROVED; fayl private yaddaşdadır, Muse ilə 16:9 klipdə hələ yoxlanmayıb |

Digər kanon fayllarında bu iki referans üçün "PENDING" və ya "mövcud deyil" qeydi varsa, bu fayl üstündür.

## Yeni klip üçün prompt sırası
LANGUAGE → SETTING → CHARACTER → PROP → ACTION (saniyələrlə) → DIALOGUE → CAMERA → SOUND → FINAL FRAME → "No on-screen text". Dil bloku yuxarıda qalır, hər sözün çətin səsi ayrıca yazılır (məsələn açıq "ə").
