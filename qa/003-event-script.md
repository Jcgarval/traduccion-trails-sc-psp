# QA 003 — Event script round-trip smoke test (AC4)

- **Date:** 2026-12-01
- **Spec:** `specs/003-event-script/spec.md` AC4
- **Build:** `work/SC_disc1_patch003.iso` (disc 1 copy, dt0001 patch002 + e0110 patch003)
- **Patch:** `PSP_GAME/USRDIR/data_sc/map4/e0110.mc1` rebuilt: `e0110.bin` decompressed,
  `tools/script.py` extract/reinsert no-op (identical script), recompressed with `tools/lz.py`,
  container rebuilt with `tools/container_build.py`. ISO dir record size updated (57533→57534).
- **Emulator:** `C:\Program Files\PPSSPP\PPSSPPWindows64.exe`

## Result

- [x] Booted to title/menu
- [x] No regression / crash
- [x] Progressed to Rolent, temporary party member joined, gameplay works (tested with PPSSPP fast-forward)

## Notes

User-confirmed 2026-12-01: game boots, advances to Rolent, temporary character joins, no crashes
or visible regressions observed during early-game smoke test on patch003 ISO.