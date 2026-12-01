# Spanish style guide

Applies to every player-facing string. Reviewers reject work that ignores it.

## Variant and register

- **Castellano (Spain)** spelling and grammar: *tú* for the player, *vosotros* for groups that
  in English say "you guys". No *voseo*, no heavy regionalisms.
- Register follows the character, not the translator: Estelle is warm, impulsive and colloquial;
  Joshua is dry and precise; Scherazard is theatrical; Olivier is florid and deliberately
  over the top. Keep that voice instead of flattening everyone into neutral narration.
- Contractions are normal (*del, al*). Avoid stiff constructions (*"el mismo"*, *"realizar"*
  where *"hacer"* works, passive *"ser + participio"* where an active verb reads better).

## Terminology

- One term, one translation, everywhere. `docs/project/glossary.md` is authoritative; add new
  terms there *before* using them.
- Proper nouns (people, places, organizations, titles) are **not** translated:
  Estelle, Joshua, Scherazard, Liberl, Grancel, Ruan, Bose, Zeiss, Rolent, Bracers.
- Genre terms follow Spanish Trails convention: *orbment*, *sepith*, *craft* stay; *quartz* →
  *cuarzo*; *arts* → *artes*. See the glossary for the full table.

## Formatting and control codes

- Never translate or reorder control codes (`#16C`, `#F`, `#12x`, `\x07`, `\n`). They are markup,
  not text. Copy them verbatim, and keep them attached to the same word they decorate.
- Keep spacing rules of the source: no space before `, . ; : ! ?` in Spanish either.
- Spanish punctuation is mandatory: `¿...?`, `¡...!`, and `«»`/`"..."` per the source's quotes.
- Numbers, dates and times follow Spanish convention (*1.500*, *12:30*) unless the UI is too narrow.

## Length

Text boxes are fixed-width. Spanish runs 15–25% longer than English, so:

1. Cut filler first (*"Bueno,"*, *"Ya sabes,"*, redundant subjects).
2. Prefer short verb forms (*"Vamos"* over *"Deberíamos irnos"*).
3. Never shrink font size or edit layout to fit a translation.
4. If a line cannot fit after two rewrites, flag it in the spec with a screenshot and propose a
   layout change — do not silently overflow.

Limit measurement is automated (see `specs/`), but the final judge is a screenshot.

## Quality gates

A line is accepted only if it is: faithful to the English meaning, natural when read aloud,
consistent with the glossary, within the measured length, and free of leftover markup.
Machine translation is allowed as a first draft only; every line gets a human/agent edit pass.
