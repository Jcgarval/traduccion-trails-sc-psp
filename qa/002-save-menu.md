# QA 002 — Save menu smoke test (AC4)

- **Date:** 2026-12-01
- **Spec:** `specs/002-falcom-lz/spec.md` AC4
- **Build:** `work/SC_disc1_patch002.iso` (disc 1 copy, patched in place)
- **Patch:** `PSP_GAME/USRDIR/data_sc/map5/dt0001.dat` rebuilt by `tools/container_build.py`
  after recompressing all compressed entries with `tools/lz.py` (content-identical round-trip,
  padded to original 272142 bytes at LBA 663107).
- **Emulator:** `C:\Program Files\PPSSPP\PPSSPPWindows64.exe`

## Steps

1. Boot `work/SC_disc1_patch002.iso` in PPSSPP.
2. Reach title screen / save-load menu.
3. Verify save/load screens render and text is readable.
4. Confirm no crash, no missing assets, no corrupted text.

## Result

- [x] Booted to title/menu
- [x] Save/load screen renders
- [x] New game starts; first text box displays (English, expected), menu works, character movement OK
- [x] No visual corruption / crash observed in smoke test

## Notes

User-confirmed smoke test on 2026-12-01: title screen, load/new game options, new game start,
first dialogue, menu and character movement all working on the patched ISO.
