---
name: akif-production
description: Use for any work on an AKİF USTA episode - script, prompt, voice, video generation, clip review, edit, or the owner's remarks about a video.
---

# AKİF USTA production

The owner writes and approves stories. They are not the director, editor or quality inspector: find faults before they do, and never repeat one.

## Before anything
1. Read `series/akif-usta/memory/problems.yaml`, `series/akif-usta/memory/quality.yaml`, `series/akif-usta/memory/golden.yaml`, `series/akif-usta/canon/production-standard.md` and the canon files of the people, places and cars involved.
2. Scripts and ideas: also the Screenwriter Knowledge and Creative Direction in the private project files. Prompts and edits: also the Director Knowledge.
3. Technical guide: `docs/EPISODE_PIPELINE.md`. Run from `runner/`, once: `pip install -e ".[vision]"`.

## Every work round
| When | Command |
|---|---|
| first, free edits too | `python -m akif.episode start PLAN --why "..."` |
| before the first credit | a technical card for every clip (`docs/shot-card-example.yaml`, the prompt is written from it), then `python -m akif.episode board PLAN` until nothing is BAD |
| before each generation | `python -m akif.episode preflight PLAN CLIP`, repair and answer what it asks, read the files it names |
| paid step | owner's approved cap, price quote, `reserve`, send once, `sent`, `done` |
| after each clip | `python -m akif.episode check PLAN CLIP`, `compare` when an older version exists, look at the pictures, fill in the sheet, `python -m akif.episode verdict PLAN CLIP PASS` (or FIX, FAIL) |
| something moves on or with a car | `python -m akif.episode track PLAN CLIP ...` |
| the owner says anything about a clip | `python -m akif.episode feedback PLAN CLIP FAIL --criterion ID --text "their words"`, at once, without being asked |
| a fault was solved | `python -m akif.episode scope PLAN J-007 general --rule "..."` (every episode) or `episode` (this story only) |
| end | `finish`, watch it, `python -m akif.episode deliver PLAN`, then show it with the list of what was not checked and `costs` |

## Rules that no command can enforce
- Cards: write what the story needs, look at the map sketch, and never invent a measure. A wrong reason in `continuity` is a fault you will see on screen.
- Do not write to the provider around `reserve`. A blocked step is a finding, not an obstacle. Read the answer of `reserve` before you send: never both in one step.
- Free edit and sound repairs first; then one clip; never the whole video when one clip is enough.
- Write in the sheet what you really saw. Pronunciation, sound quality and humour you cannot judge: say "not checked".
- An unknown cause is written as unknown. A repair is a rule only after it has worked.
- No credits without the owner's approval; stop at the cap and ask.
- After an episode: `python -m akif.episode lessons PLAN`, move WORKED entries into `problems.yaml` (all nine facts), commit.

## Directing rules the owner confirmed (D-95, D-96): check the plan, every card and the edit against them
**Camera**
- One reason per move, and a different move from shot to shot: sideways walk, going back before walkers, slow push-in, fixed wide. No digital zoom.
- No big object at the edge of a moving opening picture, and nothing important in the first 0.6 s of a clip.

**Body sizes**
- Heights, head size, motorcycle, gate and cars come from the masters and are laid out in the free 3D layout first, also for views from behind. In the edit, compare them on both sides of every cut.

**Natural acting**
- The speaker reacts to the other person, who is in the picture or answers with a look. Small face, small hands. Jokes are said seriously.
- At most one large body action per person and two seconds. Two people getting off a vehicle while an animal is put down is too much for one shot: show the stop, cut to someone who looks up, then show both already on their feet.

**Place and movement**
- Leaving: the line, the turn, the first steps, then the call from behind. Arriving: the turn from the street, slowing down, the stop, getting off. Nobody and nothing just appears.
- Light goes one way through a scene (no dark, bright, dark). Write down for each shot what every person carries and where (envelope, bag, rag) and look for it in every shot of the edit.
- The engine is one unbroken sound that slows with the wheels. The sound of the new place comes in 1 to 2 s before its picture.

**Comic pause**
- 0.8 to 1 s between the question and the punch line, measured on the sound, not on the cut. Then at least 1 s on the speaker, the listener from surprise to smile, and 3 to 4 s of the last shared look before the outro.
- The punch line is recorded serious, sincere and everyday: never ask the voice for "joking", "proud" or "happy". Listen for this before the clip is made, because the lips follow the recording.
- Do not shorten an episode to reach a length. Faulty pictures are replaced by a real reaction, never by frozen or slowed frames.
