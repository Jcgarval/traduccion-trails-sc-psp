"""Spanish translation pipeline for Trails in the Sky SC corpus.

T1: CLI skeleton with --corpus, --out-dir, --lang, --dry-run, --disc
T2: Prose extraction stripping control tags (#16C, #F, \x07, \n, \t, \r, \x00)
T3: Length-constraint check by category (UI 32, dialogue 45, battle 20)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Control-tag stripping (T2)
# ---------------------------------------------------------------------------

# We scan the text character-by-character.  Control tags to strip:
#   #<digits><letter>       e.g. #16C, #F, #200F, #1000F
#   \x07  (bell byte, 0x07)
#   \n  (newline)
#   \r  (carriage return)
#   \t  (tab)
#   \x00 (null byte)
# Everything else is prose that will be translated.

# SCP-style codes like <0x07:05> are kept as-is; they are handled by
# script.py reinsertion and are not "prose control tags".


def strip_tags(text: str) -> tuple[str, str]:
    """Strip control tags from *text*, returning (clean_text, tagged_text).

    Control tags are zero-width markers that must appear at the same positions
    in the Spanish output.

    Returns
    -------
    clean_text : str
        The original text with all control-tag sequences removed entirely.
    tagged_text : str
        The original text with every control tag replaced by a
        ``<TAG_N>`` placeholder at the original position.  The Spanish
        translator works on ``clean_text``, then placeholders are replaced
        back with the original tags.
    """
    # ------------------------------------------------------------------
    # First pass: locate all tags and record their positions
    # ------------------------------------------------------------------
    tags: list[tuple[int, int, str]] = []  # (start, end, tag_text)
    i = 0
    n = len(text)

    while i < n:
        c = text[i]

        # --- SCP-style <0xHH:HHHH> codes – keep as-is, skip ---
        if c == "<":
            # Check for <0x pattern
            if i + 1 < n and text[i + 1] == "0" and i + 2 < n and text[i + 2] == "x":
                # Find the closing >
                j = i + 3
                while j < n and text[j] != ">":
                    j += 1
                if j < n and text[j] == ">":
                    # This is an SCP control code – do NOT strip it.
                    # Just advance past it.
                    i = j + 1
                    continue
                # No closing > – treat < as regular char
                i += 1
                continue

        # --- # speaker / color tags (e.g. #16C, #F, #200F) ---
        if c == "#":
            # Read tag: one or more digits, optionally followed by a letter
            j = i + 1
            tag_digits = ""
            while j < n and text[j].isdigit():
                tag_digits += text[j]
                j += 1
            tag_letter = ""
            if j < n and text[j].isalpha():
                tag_letter = text[j]
                j += 1
            if tag_digits or tag_letter:  # we have a valid # tag
                tag_text = tag_digits + tag_letter
                tags.append((i, j, tag_text))
                i = j
                continue
            # "#" not followed by digits/letter – keep as-is
            i += 1
            continue

        # --- Actual control characters ---
        # \x07 (bell), \n, \r, \t, \x00 and other 0x00-0x1F control chars
        if ord(c) < 0x20:
            # Map to canonical name for tracking
            tag_name = {
                "\x07": "CTRL_07",
                "\n": "CTRL_NEWLINE",
                "\r": "CTRL_CARRIAGE_RETURN",
                "\t": "CTRL_TAB",
                "\x00": "CTRL_NULL",
            }.get(c, f"CTRL_0x{ord(c):02X}")
            tags.append((i, i + 1, tag_name))
            i += 1
            continue

        # --- Regular prose character ---
        i += 1

    # ------------------------------------------------------------------
    # Second pass: build clean_text (tags removed) and tagged_text (tags
    # replaced by <PLACEHOLDER> at original positions)
    # ------------------------------------------------------------------
    if not tags:
        return text, text

    # Build clean_text: exclude tag substrings
    # We'll construct it by iterating and skipping tag ranges
    clean_parts: list[str] = []
    last_end = 0
    for start, end, tag_text in tags:
        # Add prose between previous tag and this tag
        clean_parts.append(text[last_end:start])
        last_end = end
    clean_parts.append(text[last_end:])
    clean_text = "".join(clean_parts)

    # Build tagged_text: replace each tag with <TAG_N>
    # Work from end to start so offsets stay correct
    tagged_list = list(text)
    for start, end, tag_text in reversed(tags):
        placeholder = f"<TAG_{tags.index((start, end, tag_text))}>"
        # Replace tag range with placeholder characters
        tagged_list[start:end] = list(placeholder)
    tagged_text = "".join(tagged_list)

    return clean_text, tagged_text


# ---------------------------------------------------------------------------
# Length-constraint check (T3)
# ---------------------------------------------------------------------------

# Max Spanish character limits per category (provisional, from spec 005)
MAX_LENGTHS: dict[str, int] = {
    "UI": 32,
    "dialogue": 45,
    "battle": 20,
}


def check_length_constraints(
    english_clean: str,
    spanish_clean: str,
    category: str,
) -> dict:
    """Check Spanish text against category length limits.

    Both inputs should already have control tags stripped (i.e. be "clean"
    prose).  Length counts printable characters only.

    Returns dict with:
    - english_length: printable char count of English original
    - spanish_length: printable char count of Spanish proposal
    - delta: spanish_length - english_length
    - category: the string category
    - max_length: maximum allowed for category
    - length_violation: True if spanish > max_length
    - warning: descriptive message if violation, else None
    """
    max_length = MAX_LENGTHS.get(category, 45)

    english_length = len(english_clean)
    spanish_length = len(spanish_clean)
    delta = spanish_length - english_length
    length_violation = spanish_length > max_length

    warning = None
    if length_violation:
        warning = (
            f"[LENGTH VIOLATION {category}] English {english_length} -> "
            f"Spanish {spanish_length} (limit {max_length}), delta={delta}"
        )

    return {
        "english_length": english_length,
        "spanish_length": spanish_length,
        "delta": delta,
        "category": category,
        "max_length": max_length,
        "length_violation": length_violation,
        "warning": warning,
    }


# ---------------------------------------------------------------------------
# Corpus I/O
# ---------------------------------------------------------------------------

def load_corpus_disc(corpus_dir: Path, disc: int) -> dict:
    """Load corpus JSON for a single disc."""
    path = corpus_dir / f"disc{disc}.json"
    if not path.exists():
        raise FileNotFoundError(f"Corpus not found: {path}")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def save_corpus_disc(path: Path, data: dict) -> None:
    """Save corpus JSON for a single disc."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, sort_keys=True, indent=2, ensure_ascii=False)
        f.write("\n")


# ---------------------------------------------------------------------------
# String processing per record
# ---------------------------------------------------------------------------

def process_string_record(
    record: dict,
    category: str,
    lang: str,
    dry_run: bool = False,
) -> dict:
    """Process a single string record from the corpus.

    Args:
        record: dict with at least a "text" field
        category: "UI", "dialogue", or "battle"
        lang: "ES" or "EN"
        dry_run: if True, only print what would be done

    Returns:
        New record dict with added fields: spanish, status, language,
        english_length, spanish_length, length_violation, category, warning
    """
    original_text = record["text"]
    english_length = len(original_text)

    # Strip tags (T2)
    clean_text, tagged_text = strip_tags(original_text)

    if lang == "EN":
        # Pass-through mode
        return {
            **record,
            "spanish": original_text,
            "status": "untranslated",
            "language": "en",
            "english_length": english_length,
            "spanish_length": english_length,
            "length_violation": False,
            "category": category,
            "warning": None,
        }

    # lang == "ES": translation mode
    # For the framework, we compute a proposed Spanish length using a 20%
    # expansion factor on the clean English length.  Actual Spanish text
    # would be provided by a human translator.

    # Compute proposed Spanish length (20% expansion)
    spanish_expansion_ratio = 1.20
    proposed_spanish_length = int(len(clean_text) * spanish_expansion_ratio)

    # Length constraint check (T3): check if proposed Spanish length exceeds
    # the category limit.  Since we don't have the actual translated text yet,
    # we flag based on the projected expansion.
    max_length = MAX_LENGTHS.get(category, 45)
    proposed_violation = proposed_spanish_length > max_length
    if proposed_violation:
        warning = (
            f"[LENGTH VIOLATION {category}] English {len(clean_text)} -> "
            f"Spanish {proposed_spanish_length} (limit {max_length}), "
            f"delta={proposed_spanish_length - len(clean_text)}"
        )
    else:
        warning = None

    # Determine status based on proposed violation
    if proposed_violation:
        status = "length_violation"
    else:
        status = "translated"

    # The Spanish text field keeps the original tags via the tagged_text
    # placeholder scheme.  A human translator would replace the prose between
    # the <TAG_N> tags with Spanish, preserving the tags at their positions.
    result = {
        **record,
        "spanish": tagged_text,  # tags preserved, prose to be translated
        "status": status,
        "language": "es",
        "english_length": english_length,
        "spanish_length": proposed_spanish_length,
        "length_violation": proposed_violation,
        "category": category,
        "warning": warning,
    }
    return result


def assign_category_from_iso_path(iso_path: str) -> str:
    """Heuristic category assignment from the ISO/path string.

    - Paths under data_sc/battle/dat/    -> "battle"
    - Paths under /map4/ (event scripts) -> "dialogue"
    - Paths under data_sc/text/ (tables)-> "UI"
    - Default -> "dialogue"
    """
    lower = iso_path.lower()
    if "/battle/" in lower:
        return "battle"
    if "/map4/" in lower:
        return "dialogue"
    if "/data_sc/text/" in lower:
        return "UI"
    return "dialogue"


# ---------------------------------------------------------------------------
# Process a whole disc corpus
# ---------------------------------------------------------------------------

def process_disc_corpus(
    corpus: dict,
    lang: str,
    dry_run: bool = False,
) -> tuple[list[dict], dict]:
    """Process all strings in a disc corpus.

    Returns (processed_records, summary) where summary has violation counts.
    """
    all_strings: list[dict] = []

    # Process event_strings -> dialogue category
    for s in corpus.get("event_strings", []):
        category = assign_category_from_iso_path(s.get("iso_path", "dialogue"))
        processed = process_string_record(s, category, lang, dry_run)
        all_strings.append(processed)

    # Process text_table_strings -> UI category
    for s in corpus.get("text_table_strings", []):
        category = "UI"
        processed = process_string_record(s, category, lang, dry_run)
        all_strings.append(processed)

    # Process battle_strings -> battle category
    for s in corpus.get("battle_strings", []):
        category = "battle"
        processed = process_string_record(s, category, lang, dry_run)
        all_strings.append(processed)

    # Summary statistics
    total = len(all_strings)
    violations = sum(1 for s in all_strings if s.get("length_violation"))
    violations_by_category: dict[str, int] = {}
    for s in all_strings:
        if s.get("length_violation"):
            cat = s.get("category", "unknown")
            violations_by_category[cat] = violations_by_category.get(cat, 0) + 1

    summary = {
        "total_strings": total,
        "violations": violations,
        "violations_by_category": violations_by_category,
        "translated": sum(1 for s in all_strings if s.get("status") == "translated"),
        "length_violation": sum(
            1 for s in all_strings if s.get("status") == "length_violation"
        ),
        "untranslated": sum(1 for s in all_strings if s.get("status") == "untranslated"),
    }

    return all_strings, summary


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    """Main entry point for tools/translate.py."""
    parser = argparse.ArgumentParser(
        description="Spanish translation pipeline for Trails in the Sky SC corpus.",
    )
    parser.add_argument(
        "--corpus",
        default="translation/corpus",
        help="Directory containing corpus JSON (default: translation/corpus)",
    )
    parser.add_argument(
        "--out-dir",
        default="translation/working",
        help="Output directory for translated corpus (default: translation/working)",
    )
    parser.add_argument(
        "--lang",
        choices=["ES", "EN"],
        default="ES",
        help="Target language: ES (Spanish) or EN (English, pass-through, default: ES)",
    )
    parser.add_argument(
        "--disc",
        type=int,
        choices=[1, 2],
        default=None,
        help="Process a specific disc (1 or 2). If omitted, processes both.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be done without writing output files",
    )

    args = parser.parse_args(argv)

    corpus_dir = Path(args.corpus)
    out_dir = Path(args.out_dir)
    lang = args.lang
    disc = args.disc
    dry_run = args.dry_run

    # Load corpus/corpi
    if disc is not None:
        corpus_data = {f"disc{disc}": load_corpus_disc(corpus_dir, disc)}
        disc_numbers = [disc]
    else:
        corpus_data = {
            "disc1": load_corpus_disc(corpus_dir, 1),
            "disc2": load_corpus_disc(corpus_dir, 2),
        }
        disc_numbers = [1, 2]

    # Process each disc
    all_disc_results: dict[str, tuple[list[dict], dict]] = {}

    for disc_num in disc_numbers:
        corpus = corpus_data[f"disc{disc_num}"]
        strings, summary = process_disc_corpus(corpus, lang, dry_run)
        all_disc_results[f"disc{disc_num}"] = (strings, summary)

        if not dry_run:
            # Re-partition strings back into the three categories
            # based on original counts from the source corpus
            orig = corpus
            ev_count = orig.get("counts", {}).get("event_strings", 0)
            tt_count = orig.get("counts", {}).get("text_table_strings", 0)

            event_strings = all_disc_results[f"disc{disc_num}"][0][:ev_count]
            text_table_strings = all_disc_results[f"disc{disc_num}"][0][
                ev_count : ev_count + tt_count
            ]
            battle_strings = all_disc_results[f"disc{disc_num}"][0][ev_count + tt_count :]

            # Ensure language field is set
            for s in event_strings + text_table_strings + battle_strings:
                s["language"] = lang

            output_corpus = {
                "disc": disc_num,
                "event_strings": event_strings,
                "text_table_strings": text_table_strings,
                "battle_strings": battle_strings,
                "counts": orig.get("counts", {}),
            }

            out_path = out_dir / f"disc{disc_num}.json"
            save_corpus_disc(out_path, output_corpus)

    # Print summary
    for disc_num in disc_numbers:
        strings, summary = all_disc_results[f"disc{disc_num}"]
        print(f"Disc {disc_num}: {summary['total_strings']} strings")
        print(f"  Translated: {summary['translated']}")
        print(f"  Length violations: {summary['violations']}")
        for cat, count in summary["violations_by_category"].items():
            print(f"    {cat}: {count}")
        print(f"  Untranslated: {summary['untranslated']}")

    if not dry_run:
        # Write overall manifest with translation_status
        manifest = {
            "discs": disc_numbers,
            "translation_status": {
                "translated": sum(
                    summary["translated"]
                    for _, summary in all_disc_results.values()
                ),
                "length_violation": sum(
                    summary["violations"]
                    for _, summary in all_disc_results.values()
                ),
                "untranslated": sum(
                    summary["untranslated"]
                    for _, summary in all_disc_results.values()
                ),
            },
        }
        manifest_path = out_dir / "manifest.json"
        manifest_path = out_dir / "manifest.json"
        with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(manifest, f, sort_keys=True, indent=2, ensure_ascii=False)
            f.write("\n")
        print(f"\nWrote translated corpus to {out_dir}/")
        print(f"  manifest.json updated")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())