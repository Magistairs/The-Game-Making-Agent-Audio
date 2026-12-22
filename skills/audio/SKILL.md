---
name: audio
description: Use when planning or reviewing sound design, music, audio feedback or mixing.
---

# Audio

Read the project's decisions, current milestone, stack and relevant code first.
Open only the guides that apply. For a design question, offer alternatives with trade-offs.
For implementation or review, use the rules and verification sections. Follow the project's
chosen processes. Keep human steps with the owner. In unattended runs stay within the ticket
and existing permissions, and report any missing decision or required process.

| Discipline | Question | Guide |
|---|---|---|
| Audio | sound effects, feedback sounds, variation, producing them | [sound-design.md](sound-design.md) |
| Audio | music style, loops, transitions, adaptive music, producing it | [music.md](music.md) |
| Audio | buses, volumes, ducking, loudness, spatial sound, audio settings | [mixing.md](mixing.md) |

Agents cannot listen. They can wire, name and measure sounds, but every
  judgement of how something sounds goes to the human: say so in each PR that adds audio.

## Establish the audio direction

Ask for reference clips and what each conveys. Record the intended mood and sound
sources, the events that need a cue and how music responds to play. Agree on which
sounds should lead the mix and which should stay in the background. Plan a short
listening pass with the owner for the busiest scene and for repeated cues.
