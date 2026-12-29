# Episode pipeline: from the approved script to the finished video

The owner approves two things: the script and the finished video. Everything between runs by this guide (D-78).
Code: `runner/akif/episode/`. Numbers: `config/episode.yaml`. Everything about a story lives in one private plan file, outside this repo.

## What a new episode needs
1. An approved script and an approved credit cap (the owner's own words; price shown first).
2. Approved voice recordings, one file per line; one track per clip with the lines at their start times.
3. Pictures of temporary people and cars (this episode only), uploaded, their provider ids in a JSON file next to the plan.
4. One scene JSON per clip (`references.py` format) and `plan.yaml`. Copy the last episode's plan and change it.

## plan.yaml
| Key | Meaning |
|---|---|
| `cap_credits`, `approved` | the owner's cap and approval. The ledger never passes the cap |
| `credits_before` | optional: approved credits already spent before the ledger (reference pictures). Only shown in the Telegram status, on top of `cap_credits` |
| `ids`, `temporary` | provider ids; people, cars and rooms of this episode (merged into the registry in memory, never into the canon) |
| `faces` | approved face pictures per character, for the identity gate |
| `lines` | id, who, recording |
| `clips` | scene file, start second of every line, optional `use` to choose a take |
| `order` | hardest clip first |
| `edit` | shots: `clip`, `in`, `out` (seconds in the clip), `say` (lines heard); `rewind: seconds`; optional `x` for the vertical window; optional `light: {in, out, rgb}` lets a lamp's colour fill the picture at the edge of a shot, to hide a cut; optional `place: {line: [[from, to, second in the clip, length], ...]}` lays a line by hand, e.g. to shorten a pause instead of speeding up the voice |
| `sounds` | `relay` (indicator clicks) or `file`, placed relative to a shot |
| music | the approved cues of SERIES_MUSIC_01 (D-80, private storage), as `sounds` of kind `file`: `db: 0` in a gap, about `-4` under speech; none over the strongest joke or the outro |
| `story_seconds` | length without the outro (84 since D-84); the cut must match it |
| `formats` | optional, default `["16x9"]` |
| `accept_flaws` | list of known faults; only when the cap is used up, and then told to the owner |

## Steps (run from `runner/`)
```
python -m akif.episode start     PLAN --why "..."    # first step of every work round, free re-edits too: status + 5-minute watch
python -m akif.episode preflight PLAN CLIP           # compulsory: lessons, golden examples, prompt, references, physics, dialogue
python -m akif.episode request   PLAN CLIP           # checked request; quote exactly this with the provider
python -m akif.episode reserve   PLAN CLIP --quote N # blocks: no passed preflight, cap, open operation, same request again, third take, other model
#   the Claude session now sends the request through the provider's MCP tool, ONCE
python -m akif.episode sent      PLAN CLIP --id REQUEST_ID
python -m akif.episode done      PLAN CLIP --file take.mp4
python -m akif.episode check     PLAN CLIP           # gates, contact sheet, lip strips and the review sheet in work/
python -m akif.episode compare   PLAN CLIP           # when an older version of this moment exists
python -m akif.episode verdict   PLAN CLIP PASS|FIX|FAIL
python -m akif.episode fixed     PLAN CLIP --how "..." --result "..."     # after the free repair of a FIX
python -m akif.episode costs     PLAN
python -m akif.episode finish    PLAN                # cut, sound, 16:9, outro, final checks, final review sheet
python -m akif.episode deliver   PLAN                # only after this the owner sees the video
```
If it is unknown whether a request went out, look it up at the provider first. Never send it a second time to find out.

## Production memory and quality control (D-86)
**What is known** is in `series/<id>/memory/`: `problems.yaml` (every fault: where, cause and how sure we are, repair, result, good and failed prompt, rule, check),
`quality.yaml` (criteria, and who can judge each: `auto`, `eye`, `owner`) and `golden.yaml`. What the pipeline learns by itself goes at once into the private journal
(`memory.journal` in `config/episode.yaml`, shared by all episodes).

**Before**: `preflight` finds out what the scene contains (tags) and applies only the matching lessons: words that failed are blocked, words that repaired a fault are required,
the rest becomes questions. The scene file answers them in a `check` block, which is never sent to the provider:
```json
"check": {"start_state": "who and what is where", "end_state": "the same at the end = start of the next shot",
          "answers": {"<lesson id>": "how this scene deals with it"}, "changes": {"J-007": "what is different from the failed take"}}
```
It also measures the recording (at most 5.8 syllables a second, gaps, no line over a cut), shot times and shot sizes, and compares the prompt with every failed one.
Every line in the plan needs its `text`. A pass is bound to the exact request and to the canon and memory of that moment.

**After**: `check` writes `work/<take>.review.yaml`. Each criterion gets its own result and what was seen at which second. UNCHECKED blocks a PASS; the same sentence twice is refused;
each machine mark needs its own answer. PASS = ready, FIX = a free repair does it, FAIL = generate again. `track` measures whether things move together (cake and bonnet, front and rear).
A new version of a moment (`replaces: <clip>` in the plan, or take 2) must beat the old one in `compare`; unsure means the old one stays.

**Learning** is part of `verdict`: a fault opens an entry with the prompt that caused it; the next preflight asks for the cause and the change; when the next take passes that criterion the change
becomes the rule, when it fails it is listed as "did not help". `feedback` does the same with the owner's words. At the end of an episode copy the WORKED entries (`lessons PLAN`) into `problems.yaml` and commit.

**Credits**: write `planned_credits` in the plan. Approved footage, a FIX, or a clip nobody has judged yet cannot be paid for again without the owner's order (`--owner-ok "their words"`).
`costs` shows planned against real, unused footage and the share of clips that were good at once.

## Telegram status
Every step that changes something updates one pinned message in the owner's bot by itself (`akif.telegram_status`): stages, clips, credits.
A new stage also sends one short message. 🔄 = repeated or repaired by itself; ❌ = production has stopped and needs the owner. By hand: `python -m akif.telegram_status PLAN [--note "..."] [--dry-run]`.
The session needs the bot token in `~/.config/akif/telegram_token` or `TELEGRAM_BOT_TOKEN`, never in the repo or in shared files.
Without it, or when Telegram is down, production goes on. The chat id and message id are in `telegram.json` next to the ledger (private).

### Five-minute watch (D-83)
It starts by itself with `start` and with every step that changes something, in the background, one per episode. By hand: `python -m akif.telegram_watch PLAN`.
Every 5 minutes: all well = one plain success message, the previous one is deleted. A problem = its own message that stays, and another one when it is solved.
- Exit 3 = a NEW problem (printed): find the cause, repair it inside the usual rules (never send a request twice to find out, cap and retakes as always), start the watch again. It then reports "solved" by itself.
- Exit 0 with "watch time is over" = start it again. "episode ready" = done.
- It runs only while the producing session is awake. Before ending a turn with the episode unfinished, schedule a wake-up for yourself and tell the owner that the 5-minute messages pause.

## Quality gates
- **technical** size, frame rate, length, frozen frames.
- **speech** the clip's own sound against the recording: letters from a speech recogniser, heard alone and in context. Under `words_min` = look at it, under `words_fail` = fail. Stray voices are listed.
- **lips** the right person's mouth moves during a line and the others' stay still; delay.
- **identity** face likeness to the approved pictures. Clothes, hands, props and continuity: the session looks at the contact sheet.
- **camera** real travel without the people's movement: neither static nor flying.

The machine marks `FAIL`, `LOOK` (needs eyes) or `FREE` (the edit repairs it). It never passes a clip alone: the review sheet does.
After a FAIL: find the cause, change the request; one retake per clip, inside the cap. The hardest clip failing twice stops the production.
- **silent** a mouth that opens and closes as in speech without a line, per person and second; a still mouth while the voice goes on counts under lips.

## The edit
The clip's own sound is never used. Each approved line is laid where the lips are, run by run between its pauses, without stretching the voice.
Only 16:9 is made (D-84). With `formats: ["16x9", "9x16"]` in the plan a vertical version is cut too, full frame on the speaker, no bars. The outro is the approved master (`akif.outro append`).
`finish` listens to the finished file again and refuses to report success when a line is off the lips, the length, loudness or size is wrong.

It calls no provider and publishes nothing.

## Lessons from the first full episode

- The model says the same words at its own pace. The approved recording is moved word by word onto the lips; the clip's own voice is never used.
- After a prop is gone in the story, its reference picture must not be attached any more: the model puts it back.
- "Past the door frame" makes the frame wipe over the face. Say where the door is instead: open, outside the picture.
- The best part of a rejected take may still be used: add a clip without lines and with `use: takes/...`, give it its own verdict.
- A safety refusal can be a false alarm. It is refunded: book it with `failed --credits 0`, reword, reserve again.
- Sounds without voices may come from the takes (`kind: file` with `from` and `seconds`): tyres, foil, doors.
