# Font licenses

| Font | Files | License | Source | Redistribute file? | Notes |
|------|-------|---------|--------|--------------------|-------|
| Amiri | `Amiri-Regular.ttf`, `Amiri-Bold.ttf` | SIL OFL 1.1 (`OFL-Amiri.txt`) | https://github.com/google/fonts/tree/main/ofl/amiri | yes (keep OFL text) | Full coverage; PDF text extracts cleanly |
| Scheherazade New | `ScheherazadeNew-Regular.ttf`, `ScheherazadeNew-Bold.ttf` | SIL OFL 1.1 (`OFL-ScheherazadeNew.txt`) | https://github.com/google/fonts/tree/main/ofl/scheherazadenew | yes (keep OFL text) | Full coverage. Has no Arabic presentation-form glyphs, so `arabic_reshaper` output shows as boxes (see README) |
| Noto Naskh Arabic | `NotoNaskhArabic-Regular.ttf`, `NotoNaskhArabic-Bold.ttf` | SIL OFL 1.1 (`OFL-NotoNaskhArabic.txt`) | https://github.com/notofonts/notofonts.github.io/tree/main/fonts/NotoNaskhArabic/hinted/ttf | yes (keep OFL text) | **No `( ) % -` glyphs**, so Chrome falls back to Times for them. Its PDF text layer also extracts badly. Use the static files: the variable `[wght]` file is embedded as Type3 with no font name |

Do **not** add Microsoft or commercial fonts (Arial, Calibri, Sakkal Majalla, …) to this folder.
