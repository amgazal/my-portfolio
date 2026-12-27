# Abdallah Gazal, portfolio

**[amgazal.com](https://amgazal.com)**. I notice where people get stuck, then I build something that helps, so each project here opens with the moment someone gets stuck. On the home page a line runs from that moment to what I made, with one piece out of place. Point at it and the piece goes back.

It's plain HTML, CSS and JavaScript. There is no build step and nothing to install. [![Checks](https://github.com/amgazal/my-portfolio/actions/workflows/checks.yml/badge.svg)](https://github.com/amgazal/my-portfolio/actions/workflows/checks.yml)

![The home page: a headline beside a working model of Relay, above seven moments where people got stuck](docs/home.png)

## Preview locally

```sh
python3 -m http.server 8000
```

Open http://localhost:8000.

## Structure

- `index.html`: home page content and metadata. It reads fully without JavaScript.
- `settings.js`: a visitor's page settings, applied before the first paint.
- `styles.css`: shared colors, type and layout in light, dark and high contrast. One evergreen palette with a single accent, and orange only for failure. Text keeps at least 7:1 contrast (WCAG AAA). Project layouts stack at 1080px, the introduction at 930px, and navigation and demo controls at 760px.
- `projects/beyond-the-crowds/analysis.css`: styles all five articles. Figures can extend beyond the reading column. Relay and Resolve include job-flow diagrams.
- `script.js`: the Display panel in the header, and section navigation.
- `demos.js`: the home page interactions, each independent of the others.
  - **Relay** is a simplified model of claims, lease expiry and retries. It is not connected to the Go service.
  - **Resolve** uses the Wi-Fi question tree and first suggested fixes from the Resolve repository.
  - **Layer** uses the comfort offsets, activity adjustments and temperature bands from the Layer repository.
  - **What Gets Fixed** runs the study's own rules and rates, from `projects/what-gets-fixed/study.v1.json`, on whatever the visitor types. Nothing is sent anywhere.
  - **What Breaks Linux** shows how many changes in a hundred needed a fix, by size, from the analysis.
  - **Load times** replays the 3.0 and 2.4 second measurements at real speed.
- `assets/`: self-hosted Young Serif and Alegreya Sans fonts (SIL Open Font License), portrait and five of Layer's landscapes, credited on the page.
- `Abdallah_Gazal_Resume.pdf`: the only resume PDF; every resume link uses this filename.
- `CNAME`: custom domain.

### Visitors set the page up

**Display**, in the header of every page, lets a visitor choose the full or short version, light, dark or high-contrast colors, the text size and spacing, and whether anything moves. `settings.js` runs before the first paint and puts the choices on `<html>`; the "Settings" section of `styles.css` has the rules. Choices are kept in the browser and apply to every page.

Defaults follow the device: color scheme, contrast and reduced motion.

### Motion

- Nothing moves by itself. The Relay model waits for Start, and a broken line mends itself once when someone points at or tabs to it.
- With motion set to never, or reduced motion on the device, nothing moves at all. The Relay model runs one event per press of Next step.
- Nothing flashes.

### Accessibility

The target is WCAG 2.2, level AAA where it applies to a page like this: 7:1 text contrast, 3:1 for controls, 44 px targets, no loss at 320 px wide or with wider text spacing, and links that make sense on their own.

The site is deployed through GitHub Pages at https://amgazal.com.

## Checks

`tests/` opens every page the way a visitor would, on each push: accessibility in every look, five screen widths, links and files on this site, each interactive piece, and the page without JavaScript.

```sh
cd tests && npm ci && npx playwright install chromium && npm test
```

## Project pages

| Page | Code, tests and results |
| --- | --- |
| [Relay](https://amgazal.com/projects/relay/) | [relay-queue](https://github.com/amgazal/relay-queue) |
| [Resolve](https://amgazal.com/projects/resolve/) | [Resolve](https://github.com/amgazal/Resolve) |
| [What Gets Fixed](https://amgazal.com/projects/what-gets-fixed/) | [what-gets-fixed](https://github.com/amgazal/what-gets-fixed) |
| [What Breaks Linux](https://amgazal.com/projects/what-breaks-linux/) | [what-breaks-linux](https://github.com/amgazal/what-breaks-linux) |
| [Beyond the Crowds](https://amgazal.com/projects/beyond-the-crowds/) | [national-parks-visitation-analysis](https://github.com/amgazal/national-parks-visitation-analysis) |

`tools/charts.py` draws the static charts on these pages from the analysis repositories' reports:

```sh
python3 tools/charts.py ../national-parks-visitation-analysis ../what-breaks-linux ../what-gets-fixed
python3 ../what-gets-fixed/scripts/web.py projects/what-gets-fixed/study.v1.json
```

### Beyond the Crowds data

The project card links to `/projects/beyond-the-crowds/`, a static analysis page
using the existing shared theme, typography, header and navigation script.
Its scoped `analysis.css` and vanilla `analysis.js` add responsive SVG charts,
keyboard controls and HTML data tables. No runtime libraries or build step were added.

`projects/beyond-the-crowds/data.v1.json` is a 7.6 KB export of verified report
outputs from [the analysis repository](https://github.com/amgazal/national-parks-visitation-analysis),
pinned to commit `5f5bb2fe9fbf08d8a866f92c79e26dae2dac1f22`. Source report hashes
are recorded inside the JSON. No raw visitation dataset is shipped to the browser.
The designation graphic shows only categories with at least five units; the table
and JSON retain all categories. Annual totals include changing reporting coverage.

To regenerate the JSON, real-data SVG thumbnail and static accessible tables:

```sh
python3 tools/export-parks.py /path/to/national-parks-visitation-analysis
node --check projects/beyond-the-crowds/analysis.js
```

The exporter requires clean reports at the pinned source commit and uses only the
Python standard library. Updating the source version is an intentional review:
check the findings and explanatory copy as well as the exported data. The page's
data tables and findings remain usable if JavaScript is disabled or the JSON
cannot load. Local preview and GitHub Pages deployment use the root directory as
before; preserve the existing `CNAME`.

QA for this addition is recorded in [projects/beyond-the-crowds/VALIDATION.md](projects/beyond-the-crowds/VALIDATION.md).
