// Embeds the study fonts into each HTML page as base64 @font-face rules, so the
// pages open offline from disk with the intended typography.
//
// The fonts are SIL Open Font License 1.1 families from Fontsource. Fetch them with:
//   mkdir fonts && cd fonts
//   for p in source-serif-4 ibm-plex-sans-condensed ibm-plex-mono fraunces \
//            atkinson-hyperlegible jetbrains-mono newsreader inter; do
//     npm pack @fontsource/$p && mkdir -p $p && tar xzf fontsource-$p-*.tgz -C $p; done
// Then run:  node tools/embed-fonts.mjs <fonts-dir>
//
// Each page holds a block between /* @fonts:start */ and /* @fonts:end */.
// The script replaces only that block, so it can run again after edits.

import { readFileSync, writeFileSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const fontsDir = process.argv[2];
if (!fontsDir) {
  console.error("usage: node tools/embed-fonts.mjs <fonts-dir>");
  process.exit(1);
}
const studyDir = join(dirname(fileURLToPath(import.meta.url)), "..");

// family name -> [package dir, [weight, style] ...]
const FAMILIES = {
  "Source Serif 4": ["source-serif-4", [[400, "normal"], [400, "italic"], [600, "normal"], [600, "italic"]]],
  "IBM Plex Sans Condensed": ["ibm-plex-sans-condensed", [[500, "normal"], [600, "normal"]]],
  "IBM Plex Mono": ["ibm-plex-mono", [[400, "normal"], [500, "normal"]]],
  Fraunces: ["fraunces", [[400, "normal"], [400, "italic"], [600, "normal"]]],
  "Atkinson Hyperlegible": ["atkinson-hyperlegible", [[400, "normal"], [400, "italic"], [700, "normal"]]],
  "JetBrains Mono": ["jetbrains-mono", [[400, "normal"], [500, "normal"]]],
  Newsreader: ["newsreader", [[400, "normal"], [400, "italic"], [600, "normal"]]],
  Inter: ["inter", [[400, "normal"], [500, "normal"], [600, "normal"]]],
};

const PAGES = {
  "a-survey-sheet.html": ["Source Serif 4", "IBM Plex Sans Condensed", "IBM Plex Mono"],
  "b-specimen-plate.html": ["Fraunces", "Atkinson Hyperlegible", "JetBrains Mono"],
  "c-time-ledger.html": ["Newsreader", "Inter", "IBM Plex Mono"],
  "d-future-sheets.html": ["Source Serif 4", "IBM Plex Sans Condensed", "IBM Plex Mono"],
  "index.html": ["Source Serif 4", "IBM Plex Sans Condensed", "IBM Plex Mono"],
};

function fontFace(family) {
  const [pkg, faces] = FAMILIES[family];
  return faces
    .map(([weight, style]) => {
      const file = join(fontsDir, pkg, "package", "files", `${pkg}-latin-${weight}-${style}.woff2`);
      const b64 = readFileSync(file).toString("base64");
      return `@font-face{font-family:"${family}";font-style:${style};font-weight:${weight};font-display:swap;src:url(data:font/woff2;base64,${b64}) format("woff2")}`;
    })
    .join("\n");
}

const START = "/* @fonts:start */";
const END = "/* @fonts:end */";
for (const [page, families] of Object.entries(PAGES)) {
  const path = join(studyDir, page);
  let html;
  try {
    html = readFileSync(path, "utf8");
  } catch {
    console.warn(`skip ${page}: not found`);
    continue;
  }
  const a = html.indexOf(START);
  const b = html.indexOf(END);
  if (a < 0 || b < a) {
    console.warn(`skip ${page}: no font markers`);
    continue;
  }
  const css = families.map(fontFace).join("\n");
  html = html.slice(0, a + START.length) + "\n" + css + "\n" + html.slice(b);
  writeFileSync(path, html);
  console.log(`${page}: embedded ${families.join(", ")} (${Math.round(css.length / 1024)} KB)`);
}
