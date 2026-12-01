# Project charter

## Goal

Produce a complete, playable **Spanish (castellano)** version of *The Legend of Heroes:
Trails in the Sky Second Chapter* for the **PSP USA/PSN release**, shipped as a patch that
applies to the user's own ISO, and verified on PPSSPP.

"Complete" means: every player-visible string — story dialogue, NPC chatter, quests, items,
arts/crafts, menus, tutorials, books, save-slot text, battle barks, and image-baked UI text —
rendered in natural Spanish with no missing glyphs, no clipped lines and no leaked markup.

## Scope

In scope:

- `data_sc/text/*` — menus, items, magic, quests, books, tutorials (English, plaintext tables).
- `data_sc/battle/dat/*` — battle dialogue and barks.
- `data_sc/map4/**` — per-map event scripts (`E####.x` inside `.bin` bundles) and NPC text.
- Image-baked text (`.itp`/`.ipk`-style UI art) — delivered as a PPSSPP texture pack if
  re-encoding proves impractical; decision recorded in a spec.
- Both discs, including the disc-swap boundary.

Out of scope:

- Voice acting (Japanese/English audio stays untouched).
- Gameplay, balance or bug-fix changes.
- Porting to other platforms or other releases (PC, EVO, Japanese PSP).
- Distributing any copyrighted material. Only patches, tools and translation tables ship.

## Definition of done (project level)

1. A full playthrough on PPSSPP, from the prologue to the ending, with no English left in
   dialogue, menus or images.
2. Automated checks pass: every translatable string in the corpus has a translated and
   reviewed counterpart; no line exceeds its measured box limit; every glyph used exists in
   the shipped font.
3. A reproducible build: `python tools/build_patch.py` produces the patch from the source
   ISOs plus the committed translation data, with no manual steps.
4. Credits file lists every upstream tool, font and prior translation used.

## Constraints

- Source ISOs are read-only; all work happens on copies.
- No redistribution of game assets.
- Spanish variant: **castellano (España)**, neutral enough to be readable in Latin America.
- Proper nouns stay untranslated (see `glossary.md`).

## Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| Falcom LZ format not fully understood | Blocks all story text | Known plaintext/compressed pair (`psele.txt`) to test against; upstream decompilers as reference |
| Script bytecode (`.x`) unknown | Blocks story text insertion even after decompression | Reverse-engineer incrementally; keep English structure, swap only string bytes |
| Fixed-width text boxes | Spanish is ~15–25% longer than English | Short-line style guide, measured limits per box type, automated overflow check |
| Overlapping fan projects | Wasted effort / community friction | Track prior art in `docs/research/prior-art.md`; coordinate before public release |
| Font lacks Spanish glyphs (á, ñ, ¿, ¡) | Unreadable text | Inspect `pspfont.dat` and the Shift-JIS mapping tables before translating at scale |
