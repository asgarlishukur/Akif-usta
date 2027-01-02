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
