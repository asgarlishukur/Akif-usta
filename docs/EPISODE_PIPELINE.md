# Episode pipeline: from the approved script to the finished video

The owner approves two things: the script and the finished video. Everything between runs by this guide (D-78).
Code: `runner/akif/episode/`. Numbers: `config/episode.yaml`. Everything about a story lives in one private plan file, outside this repo.

## What a new episode needs
1. An approved script and an approved credit cap (the owner's own words; price shown first).
2. Approved voice recordings, one file per line; one track per clip with the lines at their start times.
3. Pictures of temporary people and cars (this episode only), uploaded, their provider ids in a JSON file next to the plan.
4. One scene file per clip (references as in `references.py`, plus the technical card instead of a prompt, see below) and `plan.yaml`. Copy the last episode's plan and change it.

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
| `lines.<id>.seconds` | planned length of a line whose recording does not exist yet: `board` can then check the cards before the voices are paid for; `preflight` still refuses |
| `objects` | WORLD STATE LOCK (D-89): one unique id for every person, car and thing of the episode |
| `story_seconds` | length without the outro (120-180 or what the story needs since D-92); the cut must match it, a plan without it uses the value of the config |
| `clips.<id>.repeats` | other clips that really say the same words again (a running line of the story); without it a repeated line counts as a second version of the same moment |
| `unsaid` | lines of used clips the owner took out. Every other line of a used clip must stand in some `say`, else the cut is refused |
| `formats` | optional, default `["16x9"]` |
| `accept_flaws` | list of known faults; only when the cap is used up, and then told to the owner |

## Steps (run from `runner/`)
```
python -m akif.episode start     PLAN --why "..."    # first step of every work round, free re-edits too: status + 5-minute watch
python -m akif.episode board     PLAN                # all technical cards at once, before the first credit (D-87)
python -m akif.episode card      PLAN CLIP           # one card: faults, the prompt written from it, where the next clip starts, a sketch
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
python -m akif.episode scope     PLAN J-007 general|episode --rule "..."    # is this lesson for every episode or only for this story?
python -m akif.episode costs     PLAN
python -m akif.episode finish    PLAN                # cut, sound, 16:9, outro, final checks, final review sheet
python -m akif.episode deliver   PLAN                # only after this the owner sees the video
```
If it is unknown whether a request went out, look it up at the provider first. Never send it a second time to find out.

## The technical card (D-87)
Every clip that is generated has a `card` in its scene file (YAML or JSON). Complete example: `docs/shot-card-example.yaml`. **Nobody types a prompt: the code writes it from the card**, with the wording that has worked.
A clip without a card, or an episode in which another clip still has none, does not pass the preflight.

| Part | Content |
|---|---|
| `purpose`, `story`, `after`, `before` | why the clip exists, its seconds in the finished story, the clips around it |
| `map`, `light` | the place in `series/<id>/memory/places.yaml`; light source, where it comes from, weather |
| `things` | scene state: `person` (at, faces, pose, left and right hand, clothes with stains), `car` (at, faces, height, bonnet, doors, windows, engine), `prop` (exactly one of `at` point, `rests_on` THING.part, `in` PERSON.right). `call` and `short` are its words in the prompt, `ref` its reference, `words` the text for a state |
| `shots` | seconds, size, who is left, centre, right (or `out`), landmarks `behind`, camera: at, height, aims, lens, focus, background, move, speed, why; optional `foreground` (shoulder), `crosses` (reason to cross the line) |
| `beats` | the second-by-second map: from, to, who, does, `set` (what is different afterwards, e.g. `SUV.height: normal`) |
| `lines` | per line: to (end second), feeling, pace, looks_at, `others` (silent reaction of everybody else) |
| `physics` | entries of the kind suspension, lift, tow (these need `verified`: how it was looked up), liquid, air |
| `continuity`, `jump`, `last_frame` | reasons for differences from the clip before; a jump in time; the last picture of the approved clip before as a reference, or why not |

A thing that goes on from the clip before is written empty (`KAMIL: {}`): its state is taken from the end of that clip.
**Locks**, all computed: nothing changes between two clips without a reason; left and right as this camera really sees them; the camera sees who is named, nothing solid stands in front, it stays on one side of the line;
movements keep their direction over a cut; the visible side of a car; a car rolls along its nose; suspension takes time; a prop is in one place and changes hands only through somebody; actions cover every second; one line = one speaker with a silent rest.
The map is a sketch from the approved canon. Its `metres` scale is an estimate: good enough to find people or cars standing inside each other, never a measure of the real place.

**Extras, hands, motorcycles, one-time places (D-92)**
- `crowd`: extras of a queue or a market in one sentence. They stay blurred in the background and are never named people.
- `hands`: a close-up of hands without a face, said in words.
- `kind: bike` in `things`: a motorcycle, with or without a sidecar; same locks as a car.
- `temporary.places` in the plan: a map for a place of this episode only, in the format of `memory/places.yaml`.
- Name every big standing thing (motorcycle, boxes, bread) in the card of **every** clip of that place: what is not named may be missing or different.
- `finish` renders the picture again only when a cut or a clip has changed; a new sound alone reuses the last picture.

**World State Lock (D-89)**
- One generation is one continuous shot; cuts belong to the edit. More shots need a reason in `several_shots`.
- `camera.move: fixed` is allowed with `camera.why`: what the viewer watches instead. `camera.to` and `aims_to` say where a moving camera ends.
- `plan.objects` gives every thing one id. A thing has the same `call` in every clip. `unseen: true` = it exists but this picture does not show it; `enters` in a shot = who comes in later; `letters` = a writing that belongs to the thing and may be seen; `known: true` = the reference already shows this detail, the prompt does not repeat it.
- A car's sides are its own (driver's seat): `{CAR.right_headlight}`, `{CAR.left_wing}`. The code works out on which side of the picture this camera sees them; nobody types it.
- Found by computing: people, cars and cameras inside each other, somebody called `out` who stands in the picture, a speaker with the back of the head to the camera, a needed action outside the edit (`keep: [from, to]` in the action; `keep: false` = only a handle for the cut).
- The prompt of a one-shot card is short: only what this picture shows. Everything else stays in the card and in the production document.
- Before the first credit, draw the whole episode as a free animatic from the cards and look at every clip: it finds what no rule knows yet.
A passed preflight ends when the card or a neighbour's card changes.

**After the clip** `check` turns the card into rows of the review sheet (first frame, every action, last frame, difficult moments, joins) and makes four pictures in `work/`:
`.beats.jpg` a row per action, `.fast.jpg` every frame of the difficult moments and of the fastest second, `.joins.jpg` next to the neighbours, `.last.png` for the next clip. A FIX or FAIL needs the exact `second`, the `cause` and the `repair`.
`finish` makes `final.cuts.jpg` and asks about every single cut, colour jumps, picture quality, fluency and rhythm. `deliver` refuses while anything is FIX, FAIL or UNCHECKED.

**General and episode rules**: `scope` in `problems.yaml` (general, series, episode) and `cases` for the form a rule takes in one story. A lesson the journal has learned stays with its episode until `scope ... general` says otherwise, in words without that story;
`deliver` waits until every new lesson has a scope.

## Production memory and quality control (D-86)
**What is known** is in `series/<id>/memory/`: `problems.yaml` (every fault: where, cause and how sure we are, repair, result, good and failed prompt, rule, check),
`quality.yaml` (criteria, and who can judge each: `auto`, `eye`, `owner`) and `golden.yaml`. What the pipeline learns by itself goes at once into the private journal
(`memory.journal` in `config/episode.yaml`, shared by all episodes).

**Before**: `preflight` finds out what the scene contains (tags) and applies only the matching lessons: words that failed are blocked, words that repaired a fault are required,
the rest becomes questions. The scene file answers them in a `check` block, which is never sent to the provider:
```json
"check": {"answers": {"<lesson id>": "how this scene deals with it"}, "changes": {"J-007": "what is different from the failed take"}}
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
Without it, or when Telegram is down, production goes on, but the step prints `TELEGRAM IS OFF`: repair it at once, the owner relies on it.
The owner's chat is kept once for all episodes in the private `telegram/` folder; the message id is in `telegram.json` next to the ledger.

### Start and questions (D-91)
- `start --why "..."` sends "İş başladı" once per round, so write `--why` in Azerbaijani, for the owner. Not delivered = tried again at the next step.
- Whenever the owner is asked something (decision card or message), send it to Telegram in the same step:
  `python -m akif.telegram_notify ask KEY "question" --option "A" --option "B" --about "title" --episode PLAN_ID --link THREAD_URL`.
  While it is open, the 5-minute watch says what it waits for. When the answer comes: `answered KEY --answer "..."`.
- Work outside an episode: `python -m akif.telegram_notify started "title" --why "..."`.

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
- **camera** real travel without the people's movement: not flying, and still only when the card plans a fixed camera.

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
