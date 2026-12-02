# Dashboard redesign review

GATE: DONE (User requested: finish)

The user requested ?finish?. The design gate was closed after its first round, with 22 findings in the last scan. This is not a passing design gate. The checker targets marketing sites; screen-height heroes, visual effects and full-screen sections were not added to this research dashboard.

Validation: 118 backend tests and 8 browser tests passed; production build passed. AAPL discovery returned 25 expirations and 94 contracts for the nearest expiry on December 2, 2026. Counts vary over time.

The final changes correct the empty-state contrast and brand-icon line height. The gate was not rerun after these corrections. No waivers were filed.

## Last scan findings

- **flush** ? section#market > p.market-note "USD prices per share. Standard contracts": its last line sits 3px above the rule on top of the footer
- **cut-text** ? div#app > header.topbar > a.brand > span.brand-icon "âˆ¿": runs past the edge of its box div#app > header.topbar > a.brand > span.brand-icon
- **text-only** ? section#market "Options chain": the closing section is only text: no picture, icon, mock or effect in it
- **button-styles** ? (one screen): 3 button styles on one screen: square, fill #e8f1f2 ("Options chain"); soft, fill #0d7480, outline #0d7480 ("Find options"); soft, outline #c7d2d8 ("Explore sample chain"); the odd one out: "Explore sample chain"
- **button-styles** ? (the page): 3 button styles on the page: square, fill #e8f1f2 x1 ("Options chain"); soft, fill #0d7480, outline #0d7480 x1 ("Find options"); soft, outline #c7d2d8 x1 ("Explore sample chain")
- **text-contrast** ? div#market-result > div.chain-empty > p "Enter a ticker to load its nearest liste": body text in #566772 on #ffffff reads 5.87:1 (needs 7:1)
- **moment-none** ? (the page): a software page (--type) deals no moment: every kind carries one, two on a long page (moments.md)
- **hero-screen** ? section#market "Market researchOptions chainSearch a sym": the hero ends at 766px on a 900px screen, 134px above the fold: it ends at the fold, 1px either way (SR-1)
- **hero-screen** ? main#content > footer "Options Lab Â· Local research workspace M": 102px of the next section shows on the first screen (from 798px on a 900px screen): nothing below the hero shows at load (SR-1)
- **section-height** ? main#content > footer "Options Lab Â· Local research workspace M": the section is 63px tall (0.1 screens), 837px short of one screen (900px): every section after the hero is one screen or two, 2px either way (SR-2)
- **section-height** ? section#market "Market researchOptions chainSearch a sym": the section starts at 116px, 116px below the screen grid (0 x 900px): sections start on whole screens (SR-2)
- **one-section** ? main#content > footer "Options Lab Â· Local research workspace M": the screen at scroll 0px (stride 0) shows 63px of section 2 beside section 1: a screen shows one section (another may peek 8px, 24px WARN) (SR-4)
- **one-section** ? section#market > div.market-search "Stock or ETF symbolFind optionsIndicativ": a band: a box 100% of the section wide on a ground of its own that holds only text: the section's own ground is the band (SR-4)
- **one-section** ? div#market-result "?Find your next contractEnter a ticker t": a band: a box 100% of the section wide on a ground of its own that holds the heading or the intro: the section's own ground is the band (SR-4)
- **one-heading** ? div#market-result > div.chain-empty > h2 "Find your next contract": the hero holds an h2 (1): its heading is the h1, and an h2 opens the next section (SR-5)
- **container-edges** ? div#app > header.topbar "Skip to contentâˆ¿ OptionsLab Strategy wor": the nav's content runs 58px from the left and 70px from the right (read from its outermost blocks: no .wrap): 58 and 70px are not one margin; the margin is 64-120px at 1440px (one container, equal margins, 2px either way) (SR-6)
- **container-edges** ? section#market "Market researchOptions chainSearch a sym": the content of section 1 runs 58px from the left and 58px from the right (read from its outermost blocks: no .wrap): the margin is 64-120px at 1440px (one container, equal margins, 2px either way) (SR-6)
- **container-edges** ? div#app "Skip to contentâˆ¿ OptionsLab Strategy wor": a <div> at the top of the page, outside header.nav, main, footer.closing and nav.actionbar (SR-6)
- **container-edges** ? main#content > footer > span "Model values are estimates. No trading o": 1 text block starts on a left line at x 1051, 994px from the container's left: text starts on the container's left, or on one split line (x 620, 732, 844) (SR-6)
- **container-edges** ? div#market-result > div.chain-empty > span.empty-symbol "?": 1 text block starts on a left line at x 709, 652px from the container's left: text starts on the container's left, or on one split line (x 620, 732, 844) (and 4 more like it: x 594, "Find your next contract", x 548) (SR-6)
- **container-edges** ? div#market-result > div.chain-empty > h2 "Find your next contract": "Find your next contract" is set centred across 1275px, over half the 1325px container: text that wide is set left (and 1 more like it: "Enter a ticker to load i") (SR-6)
- **container** ? page: no .wrap
