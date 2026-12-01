# Prior art and credits

Check this file before building anything from scratch, and update it when a new project
appears. Do not copy code or assets without a compatible licence and a visible credit.

## Trails in the Sky SC — translations

| Project | Language | Platform | Notes |
|---------|----------|----------|-------|
| **Liberl News / SoraNoKisekiFR** (`leliberlnews.fr`) | French | PSP | SC script fully translated and in testing (2026). Tooling credited to *Twn*, *A.isoce*, *SoftBrilliant*. Closest technical sibling — the same PSP build. |
| **Los Abuelos Sky** (`x.com/LosAbuelosSky`) | Spanish (LatAm) | PSP | Announced March 2025, built on the XSEED English script, neutral Spanish, keeps proper nouns, compatible with SORAVOICE. Status must be re-checked before release; we target *castellano* and should coordinate rather than duplicate. |
| **Malakito / TraduSquare** | Spanish (EU) | PC (FC) | Translation of *Trails in the Sky FC*, not SC. Reference for terminology and tone. |
| XSEED official | English | PSP/PC | The source text for this project. |

## Tooling

| Tool | Use |
|------|-----|
| `github.com/ZhenjianYang/EDDecompiler` (fork of Ouroboros) | Falcom script decompiler/recompiler; reference for bytecode and the custom Shift-JIS tables. |
| `github.com/TwnKey/ED6ASDecompiler` | Another decompiler variant; useful for cross-checking. |
| `ghpages.uyjulian.pw/falcom-dumps/tools` | Community index of Falcom modding tools and dumps. |
| PPSSPP texture replacement | Route for image-baked UI text; the EN patch for *Trails in the Sky the 3rd* (Oct 2026) concluded `.itp` images are not re-encodable and shipped textures this way. |

## Lessons already paid for

- `.itp` images: assume not re-encodable until proven otherwise. Plan for a texture pack.
- Falcom LZ on this build is not stock LZSS. Don't burn days on brute force; port a known
  implementation first (`tools/research/brute_lzss.py` documents 640 failed variants).
- Fixed-width boxes: measure before translating, not after.
