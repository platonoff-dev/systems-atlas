# Systems Atlas art direction study

**Question.** What would make Systems Atlas beautiful enough to explore for pleasure and precise enough to study for an hour?

**Moment studied.** A browser resolving `google.com`, with the answer found in a cache nearby or far away.

**Deliverables.** Three art directions for that moment, each a self-contained HTML/SVG study. The recommended direction is then tested on a database commit and a Kubernetes pod start.

Open [index.html](index.html) for the visual summary. Every page works offline from a file: fonts are embedded and nothing loads from the network.

![Direction A, the recommended survey sheet, showing the usual DNS miss](screenshots/a-desktop.png)

---

## Recommendation: build the atlas as survey sheets (Direction A)

Draw every journey as a **sheet in a printed atlas**:

- **The route is a strip map.** Each place that can answer the question is a station on one route, read in the direction of travel.
- **Position along the strip is time,** on a log ruler shared by every sheet.
- **Regions are tinted bands:** your browser, your computer, your network, the internet.
- **One key covers every sheet:** cache, relay, resolver, authority.
- **Detail is an enlargement,** marked on the map with a dashed circle and a number, as printed maps mark their insets.

Colour is held back for the two things that move: the red question going out and the blue answer coming back.

**Take two things from the other directions:**

- **From Direction C, the time–distance chart becomes the "study mode" of every sheet.** It is the exact, scrubbable view a reader opens when they want to measure rather than wander: places stacked from near to far, time to the right, waits drawn as flat strokes.
- **From Direction B, take the magnifier cones and field-of-view tags.** The cones show the moment of zooming in; the tags read like "field ≈ 30 cm · 60 µs". Keep an occasional drawn plate for the few places where a physical object really matters: a disk platter, a NIC, a rack.

### Why A wins

1. **The name becomes a system rather than a label.** An atlas is a set of sheets that share one legend. US Chart No. 1 is a single book of symbols for every nautical chart. swisstopo describes its symbols as "the letters of a language". Direction A has the same structure. The [future sheets](d-future-sheets.html) prove it: the database and Kubernetes journeys reuse the DNS key, ruler, label rail and tints, and each adds one symbol. The next journey costs a sheet, not a new visual language.
2. **"Zoom in, then pick up the story" already has a cartographic grammar.** Maps solved this with insets, locator maps, generalisation rules for each scale, and a fixed "you are here". Ogilby's strip maps, from 1675, show a journey as a run of strips with only the side roads that matter. Reuse those conventions: the reader already knows them, and none of them needs a camera fly-through.
3. **It reads for an hour.**
   - The paper is warm and light, and the measure is held at about 66 characters.
   - Type uses a reading serif for text, a condensed sans for labels and a mono for numbers.
   - The base is quiet, so the route is the only saturated thing on the sheet.
   - Every text colour passes 4.5:1, even on the darkest band (table below).
4. **It is native to phones, not squeezed onto them.** The strip turns 90° and becomes a vertical route that you scroll down. Labels move onto a rail beside it. Scrolling then moves forward through the journey, the way "forward-up" "you are here" maps align with the reader.
5. **It looks unlike other technical writing.** Most technical explainers are dark dashboards, isometric boxes or newsroom charts. An engraved, ruled sheet on paper belongs to this project, and it doesn't copy anyone's artwork or branding.

### What it costs, and the risks

- **A labelling engine.** Stations crowd together on a log ruler: the host cache at 12 µs and the stub resolver at 60 µs are close. A collision-relaxed label rail with dogleg leaders was needed on the first sheet. It also needs per-sheet care: the Kubernetes sheet's kubelet and image cache overlapped until their timings were checked. Treat the rail as a system component, not as per-page hand placement.
- **The log ruler flatters the fast parts.** Direction C turned this up while it was being built. On a log axis, a 50 µs wait inside your computer takes as much width as a 50 ms wait across the internet. Every sheet should therefore offer a linear view, which C demonstrates. The A sheets should say "log scale" in the ruler itself, which they do.
- **Strip maps flatten branching.** A and AAAA queries are asked in parallel, and Kubernetes controllers react to the same object at once. A shows a side road (secure DNS) and dashed errands, but heavy fan-out would need a second form. C's time–distance chart handles parallel lanes better.
- **It is less immediately seductive than B.** A wins on the fifth visit, B on the first. Borrowing B's cones and occasional plates is how A answers that.

### What the future sheets showed

[d-future-sheets.html](d-future-sheets.html) draws two more journeys in A's vocabulary:

- **Sheet 2, committing a transaction.**
  - **Route:** client driver → backend process → WAL buffer → WAL on disk → synchronous replica.
  - **Scenarios:** async commit (0.2 ms, not yet durable), local flush (0.8 ms) and a synchronous replica (2.2 ms).
  - **Why it matters:** the sheet uses the same four-decade window as DNS, so a durable commit can be compared directly with a resolver hit (14 ms) on Sheet 1.
- **Sheet 3, starting a pod.**
  - **Route:** kubectl → API server → etcd → scheduler → kubelet → image cache → image registry → running container.
  - **Key correspondence:** the node's image cache plays the part DNS caches play on Sheet 1. Image already on the node: about 1.5 s. Image pulled: about 16 s.
  - **Ruler:** it slides three decades to the right, and an index strip at the top of the page shows where each sheet sits.

The system carried over with three additions:

- **Two symbols:** a *log* and a *process*.
- **One line style:** a dotted blue status line. kubectl gets its answer at about 50 ms, long before the container runs, and status flows back afterwards.
- **A region band that repeats** ("Back on the node"), because a journey can return to a place, as a road does.

None of the existing symbols changed meaning. That is the test an atlas has to pass.

![Sheet 3, starting a pod, in the dark theme](screenshots/d-k8s-dark.png)

Directions B and C would handle these journeys as follows:

- **B** would need new drawn objects for each system: a write-ahead log, an etcd cluster, a container image. Abstract things have no natural shape in an isometric plate, so B turns into illustration work for every journey.
- **C** handles both journeys with no new design at all, because any list of hops with times is a chart. That is exactly why it should be the study mode rather than the main look: it explains time very well and place hardly at all.

---

## The three studies

All three show the same facts:

- **The same seven stations:** browser host cache, OS stub resolver, home router, recursive resolver, root, `.com` and google.com's nameservers.
- **The same four cases:** a hit in the browser (0.02 ms), a hit at the resolver (14 ms), the usual miss in which the resolver skips the root and `.com` because it remembers them (38 ms), and a cold miss (78 ms).
- **The same 28-byte question,** shown byte for byte.

Each page has real explanatory copy, an overview, at least one close-up, and a written spec for its hierarchy, type, colour, motion, scale, phone layout and contrast. Add `?s=hitBrowser`, `?s=hitResolver`, `?s=warm` or `?s=cold` to any DNS page to open it on that case.

| | [A · Survey sheet](a-survey-sheet.html) | [B · Specimen plate](b-specimen-plate.html) | [C · Time ledger](c-time-ledger.html) |
|---|---|---|---|
| **Idea** | A strip map: stations on a route, a log time ruler, region bands, insets marked E1 and E2 | A scientific plate: one question at three fields of view, from the neighbourhood to the computer cut open to the bytes exploded | A newsroom explainer: a headline states the finding, then time–distance charts prove it |
| **Overview** | The whole route on one sheet | Fig. 1, the neighbourhood, in isometric view | Four small multiples, one per case, each with the cold miss as a grey ghost |
| **Detail** | E1 byte strip, E2 TTL ruler, a story for each case | Fig. 2 with cache drawers that slide out; Fig. 3 with the 56 bytes as slabs and dimension lines | A stepper with a log or linear switch, and a byte ledger table |
| **Type** | Source Serif 4, IBM Plex Sans Condensed, IBM Plex Mono | Fraunces, Atkinson Hyperlegible, JetBrains Mono | Newsreader, Inter, IBM Plex Mono |
| **Colour** | Paper, ink, red question, blue answer, four pale region tints | Colour by material: grey hardware, violet authorities, amber answers | One accent colour; context in grey |
| **Motion intent** | The route draws outward at 280 ms per decade and the answer returns twice as fast; caches fill as the answer passes; a tap finishes it | Drawers slide and arcs draw; the camera never moves | Each step is a pure function of its index; switching log and linear morphs over 400 ms |
| **Scale** | Time is the only true scale; space is topology; bytes are enlargements | A field-of-view tag on every figure (≈ 1,000 km · 78 ms; ≈ 30 cm · 60 µs; 56 bytes), with magnifier cones between figures | Log time by default, linear on request, to show why the log is needed |
| **Phone** | The strip rotates into a vertical route with a sticky case switch | Three stacked figures, each with a locator thumbnail and a lettered legend | The multiples stack; the detail chart keeps time horizontal |
| **Weakness** | Labelling work; branching | Costly for each new journey; abstract things are hard to draw; dark plates are tiring for long reading | Least spatial; least to wander through |

Screenshots, taken with headless Chromium at 1440×900 and 390×844, light and dark:

| A | B | C |
|---|---|---|
| ![A desktop](screenshots/a-desktop.png) | ![B desktop](screenshots/b-desktop.png) | ![C small multiples](screenshots/c-multiples.png) |
| ![A dark, cold miss](screenshots/a-desktop-dark.png) | ![B light](screenshots/b-desktop-light.png) | ![C detail, dark](screenshots/c-detail-dark.png) |
| ![A phone, vertical route](screenshots/a-phone-map.png) | ![B phone](screenshots/b-phone.png) | ![C phone detail](screenshots/c-phone-detail.png) |

Full-page renders: [A](screenshots/a-full.png) · [B](screenshots/b-full.png) · [future sheets](screenshots/d-desktop-full.png) · [database sheet on a phone](screenshots/d-phone-db.png).

### Contrast, measured

Each page computes its WCAG ratios live from its own colour tokens and prints them in its spec section, so they stay correct if the tokens change. For Direction A:

| Token | Light: on paper / on darkest band | Dark: on paper / on darkest band | Needs |
|---|---|---|---|
| Ink (text) | 14.8 / 13.1 | 14.5 / 12.8 | 4.5 |
| Secondary text | 8.2 / 7.2 | 9.6 / 8.5 | 4.5 |
| Tertiary (times, labels) | 5.2 / 4.6 | 6.1 / 5.4 | 4.5 |
| Red route, also used as text | 5.3 / 4.7 | 7.8 / 6.9 | 4.5 as text, 3 as a line |
| Blue answer, also used as text | 6.3 / 5.6 | 8.8 / 7.7 | 4.5 as text, 3 as a line |

**Colour is never the only code.** The question is a solid line and the answer is a thinner line with an arrowhead. Errands are dashed. Caches are squares whose inner square fills when they hold the answer. Authorities are triangles.

**Direction B needed a fix.** Its dark plate first failed non-text contrast, because isometric faces were outlined in near-black. The outline token was raised to `#75838c`, and the outline now carries the 3:1 boundary against the plate. The face shading only models form, and the spec says so.

### Motion rules, the same for every direction

- Motion explains a change of state; it never decorates.
- Under `prefers-reduced-motion: reduce`, every page shows the final state at once.
- A tap or click during any transition finishes it immediately.
- Durations follow the research below:
  - under about 300 ms for feedback;
  - 0.3–1.0 s for a zoom, scaled to the distance travelled;
  - the return trip is faster than the way out.
- Nothing loops on its own. Nothing moves the camera.

---

## Research: what the best work does, and what Systems Atlas should take

Each entry has four parts:

- the work, with a link;
- what it does;
- why that works;
- an **original idea** for Systems Atlas, which is not a feature to copy.

Where an idea is already used in the studies, the entry says so. The sources were read by me and by four research passes. The section *How the sources were checked* at the end lists which works were looked at as images and which were read only as text.

### Interactive technical essays

**Bartosz Ciechanowski, [*Mechanical Watch*](https://ciechanow.ski/mechanical-watch/) (2022) and [*GPS*](https://ciechanow.ski/gps/) (2022)** *(viewed)*
- **What it does.** Each part is introduced as the fix for a problem the previous stage left open. Part names in the prose are bold and coloured, and the slider that drives each part uses the same colour.
  - In *Mechanical Watch*, the crown's "turn" control is `#D87070` and its "pull" control is `#738DC2`, both in the words and on the knobs.
  - *GPS* starts in a toy 2D world and says openly when a demo exaggerates: the bar differences are "greatly magnified to make things easier to see".
  - Demos stop rendering off screen, and one link pauses all of them.
- **Why it works.** The colour *is* the cross-reference: the reader never looks up which thing a word means. Building problem by problem gives every new part a reason to exist.
- **For Systems Atlas.** Coloured nouns that match the map: the prose says "the **resolver**" in the station's ink, and the same word labels the map. A, B and C all link prose to the figure this way. A uses numbered station chips ④ in the story text, and B uses lettered callouts. A future rule could be that every exaggerated scale carries a visible magnification label (see Goodsell below).

**Distill: [*Attention and Augmented RNNs*](https://distill.pub/2016/augmented-rnns/) (2016), [*Research Debt*](https://distill.pub/2017/research-debt/) (2017), and the Distill layout template**
- **What it does.** The grid gives figures semantic widths: body, middle, page, screen, gutter. Diagrams change by one element at a time. Each article has a DOI, citations and a corrections log. *Research Debt* argues that good explanations transform an idea rather than decorate it, and that notation is "the user interface for thinking".
- **Why it works.** The width of a figure tells the reader what kind of thing it is.
- **For Systems Atlas.** *Width as zoom level.* The atlas sheet runs at page width, enlargements at body width, and margin notes in the gutter, so the reader knows how deep they are from how wide the figure is. A and C do this. A *corrections and sources log* on each sheet, with RFC numbers and Chromium source links, makes a sheet trustworthy enough to study from.

**Bret Victor, [*Up and Down the Ladder of Abstraction*](http://worrydream.com/LadderOfAbstraction/) (2011), [*Explorable Explanations*](http://worrydream.com/ExplorableExplanations/) (2011) and [*Magic Ink*](http://worrydream.com/MagicInk/) (2006)**
- **What it does.**
  - *Ladder* views one system at a concrete level, then abstracted over time, then abstracted over a parameter. Hovering an abstract view drops back down to the concrete instance under the pointer, and insight lives "in the transitions between them".
  - *Magic Ink* says information software is "initially and primarily a graphic design project", and that interaction "should be used judiciously and sparingly".
- **Why it works.** Moving between levels is one gesture, so context never has to be rebuilt.
- **For Systems Atlas.** *The resting state must answer the question without a click.* Every case in A reads correctly before any interaction, so zooming is a bonus, not a gate. *The ladder*: the sheet is the "abstracted over time" rung, C's stepper is the concrete rung, and hovering a station on either should light up the same station on the other. *Reactive assumptions* go in study mode: drag "your resolver is **7 ms** away" and every total on the sheet recomputes.

**Amit Patel, Red Blob Games, [*Hexagonal Grids*](https://www.redblobgames.com/grids/hexagons/)**
- **What it does.** One orientation toggle redraws every figure on the page *and rewrites the prose*: 17 text bindings flip from "north" to "northwest". The measure is fixed at 66 characters by computing the font size from the column width.
- **Why it works.** The figures, the code and the text can never disagree about which variant you are reading.
- **For Systems Atlas.** *Page-wide case switches.* In all three studies, the hit/miss switch redraws the map, the story, the key statuses and the URL together. Later switches could be IPv4/IPv6, cold/warm, or secure DNS on/off.

**[*The Illustrated TLS 1.3 Connection*](https://tls13.xargs.org/)** *(viewed)*
- **What it does.**
  - It shows one real, deterministic capture with every byte explained.
  - Client records are green with `❱`, server records blue with `❰`.
  - Records start collapsed, and each one has a deep-link hash.
  - There are buttons to open everything, to annotate each byte run and to show the commands behind it, plus a print mode.
- **Why it works.** Every claim bottoms out in an artefact the reader can check, so the deepest zoom has no hand-waving.
- **For Systems Atlas.** *A bedrock layer.* The deepest enlargement of every sheet is real bytes: A's E1 strip, B's Fig. 3 and C's byte ledger all show the same 28-byte question, `3c 5a 01 00 …`, and the 16-byte answer record. The direction of travel is coded with a glyph and a hue, never hue alone. Every zoom state should get a URL; the studies already accept `?s=`, and C accepts `&step=`.

**Sam Rose, [*Load Balancing*](https://samwho.dev/load-balancing/) (2023)**
- **What it does.** All 15 figures are one simulator with different presets set by attributes. Each figure has a one-sentence description that works as alt text.
- **Why it works.** The reader learns the visual vocabulary once, and each new figure changes one variable.
- **For Systems Atlas.** *One sheet engine, many presets.* The future sheets are the same drawing function with a different station list. Making the one-sentence description a required field for each figure gives accessibility and an editorial check at once.

**Jay Alammar, [*The Illustrated Transformer*](https://jalammar.github.io/illustrated-transformer/) (2018)**
- **What it does.** The model starts as one black box. The box then opens into an encoder and a decoder, then stacks, then sub-layers, and each view reuses the shapes of the one above.
- **Why it works.** Zooming feels like opening a lid, not changing the picture.
- **For Systems Atlas.** *Same-object zoom.* The E1 circle on A's map *is* the question: the byte strip it opens has the same outline and the same red. B's magnifier cones carry this idea between figures.

**Mike Bostock, [*Visualizing Algorithms*](https://bost.ocks.org/mike/algorithms/) (2014)**
- **What it does.** It shows one algorithm three ways, as animation and as static "time as space". It also notes that four maze algorithms look the same when animated, and that static views reveal how they differ.
- **Why it works.** Animation shows causality; static views let the reader compare and study.
- **For Systems Atlas.** *Story mode and study mode.* This is the core of the recommendation: A's sheet animates the route for the story, and C's chart is the static study view of the same events. Reduced motion defaults to the static state.

**Mariko Kosaka, [*Inside look at modern web browser*, part 2](https://developer.chrome.com/blog/inside-browser-part2)**
- **What it does.** It gives the clearest public account of the process and thread choreography of a navigation. DNS appears only as a name: no resolvers, caches or TTLs.
- **For Systems Atlas.** That gap is the atlas's opening. The browser host cache, station 1 on Sheet 1, is where Kosaka's network thread meets the wire-level view. A should link to the process view from that station, not redraw it.

**Other works consulted for the DNS story:**
- [Kaspar Etter's *The Internet Explained from First Principles*](https://explained-from-first-principles.com/internet/): folded asides that keep the main story moving.
- [Colin Scott's interactive latency numbers](https://colin-scott.github.io/personal_website/research/interactive_latency.html) *(viewed)*: a colour per order of magnitude and a count of squares within it.
- [Julia Evans's *Mess With DNS*](https://messwithdns.net/): a real DNS sandbox, with no visual model of the resolver chain.
- [alex/what-happens-when](https://github.com/alex/what-happens-when): the full path in text, with no diagrams and uneven depth.

These confirm that nobody yet draws the whole path at every scale with the same objects. That is the gap Systems Atlas fills.

### Scientific illustration

**David S. Goodsell, [colour sectors for cell landscapes](https://ccsb.scripps.edu/goodsell/cellspace-colors), the [PDB-101 gallery](https://pdb101.rcsb.org/sci-art/goodsell-gallery) *(viewed)*, and Goodsell, Franzen & Herman, ["From Atoms to Cells"](https://ccsb.scripps.edu/goodsell/wp-content/uploads/sites/14/2020/08/2018Goodsell-JMBLandscape.pdf) (J. Mol. Biol., 2018)**
- **What it does.**
  - The colour wheel is split into five sectors for the "broad strokes of the story". Small shifts within a sector mark siblings. The subject of the image gets "bright warm tones", and earth tones fill space without dominating it. Small molecules and water are left out "for clarity".
  - The 2018 paper describes changing the level of detail across scales, and keeping "recognizable features that bridge scale levels" in a zoom.
- **Why it works.** Each colour variable has one job: sector means category, a shift means instance, saturation means focus. So a crowded scene still splits into a few regions the eye can sort at a glance.
- **For Systems Atlas.**
  - *Saturation means focus.* Only the route and the answer are saturated on A's sheet; regions are pale earth and sea tints.
  - *Bridging features.* The red question line, the cache square and the triangle authority keep the same form at every zoom.
  - *A "concurrency density" control* for study mode. At zero, only your request is drawn. Raised, the sheet fills with the other queries really in flight: the AAAA query, other tabs, background updates. This teaches crowding without making it the default view.

**Charles & Ray Eames, [*Powers of Ten*](https://www.loc.gov/exhibits/eames/science.html) (1977); Josh Worth, [*If the Moon Were Only 1 Pixel*](https://joshworth.com/dev/pixelspace/pixelspace_solarsystem.html)**
- **What it does.**
  - *Powers of Ten* keeps a fixed centre and zooms at a constant rate, one power of ten every 10 seconds. The return trip is faster, and the film keeps one readout.
  - Worth makes you scroll through true-scale emptiness, with commentary placed in the void: "Pretty empty out here."
- **Why it works.** A constant rhythm turns a jump in scale into something felt rather than a shock. Effort spent scrolling stands in for distance.
- **For Systems Atlas.**
  - *Constant time per decade.* A's route draws at 280 ms per decade of time, and the answer returns at twice that speed.
  - *An honest linear corridor.* C's linear view shows everything inside your computer collapsing into the first pixel. A future "walk it at true scale" mode could make the 78 ms cold miss a long scroll with notes in the empty stretches, for example "your CPU core could have run hundreds of millions of instructions by now".

**US patent drawing rules, [37 CFR §1.84](https://www.ecfr.gov/api/renderer/v1/content/enhanced/current/title-37?part=1&section=1.84)**
- **What it does.**
  - Lead lines are as short as possible, start at the reference character and never cross.
  - Arrows have exactly three meanings.
  - Exploded parts are "embraced by a bracket".
  - A partial view needs a smaller view of the whole that marks where the part sits.
  - Every numeral in the text must appear in the drawing, and the other way round.
- **Why it works.** A closed, unambiguous set of signs lets a reader decode a drawing they have never seen.
- **For Systems Atlas.**
  - *The callout grammar.* A's leaders never cross; the label rail enforces this. Station numbers in the prose and on the map always match.
  - B's Fig. 3 uses a bracket for its exploded slabs, and its phone figures carry locator thumbnails.
  - A build-time test could check that every reference in the text has a mark in the figure.

**Santiago Ramón y Cajal, [*Information Flow in Retina*](https://3d.nih.gov/entries/3DPX-002123)**
- **What it does.** Flow arrows sit over static anatomy. NIH notes that some of Cajal's arrows were later shown to be wrong.
- **Why it works.** Structure and the claim about flow sit in separate layers, so the claim can be corrected without spoiling the structure.
- **For Systems Atlas.** *Separate the structure layer from the flow layer.* Stations and spine are thin ink. The route and the answer are a distinct layer that can be switched on and off. *Simplified flow gets its own style*: the dashed errands in A mean "this happens on your behalf, and is drawn simplified".

**Fritz Kahn, [*Der Mensch als Industriepalast*](https://www.ngv.vic.gov.au/explore/collection/work/126504) (1926), via Michael Sappol's critique**
- **What it does.** It draws the body as a chemical plant, a "human flowchart". Sappol warns that the lessons are often "a pretext" for showing off modernity.
- **For Systems Atlas.** *Metaphor only as a doorway.* Direction B's buildings and towers are a metaphor, and the risk is that the metaphor becomes more fun than the mechanism. This is one reason B is not the main look. Any analogy panel should get a distinct frame and always be followed by the literal mechanism.

**Stephen Biesty's cross-sections and Jen Christiansen at [*Scientific American*](https://www.scientificamerican.com/blog/sa-visual/visualizing-science-illustration-and-beyond/)**
- **What they do.**
  - Biesty puts small people at work in every room, so readers search the picture for pleasure. Reviewers also note callouts that "point to the wrong area" and dense scenes with no path through them.
  - Christiansen arranges the composition to follow "the flow of information". She lists ways to show uncertainty, and lets the detailed level take the main canvas instead of a small inset.
- **For Systems Atlas.**
  - *A guided path over a field to explore.* A's route is the guided path. Side roads (the hosts file, secure DNS) are the corners to explore.
  - *Detail takes the canvas.* When a reader zooms in, the enlargement gets the full width and the sheet shrinks to a locator.

### Maps and cartography

**John Ogilby, [*Britannia*](https://mapdesign.icaci.org/2014/04/mapcarte-118365-britannia-by-john-ogilby-1675/) (1675)** *(viewed)*
- **What it does.** Roads are drawn as ribbons cut into strips at one inch to the mile, and each strip is oriented by the traveller's direction, not by north. Mileage is marked along the road, side roads are only started, and hills are drawn as climbs or descents.
- **Why it works.** No mental rotation is needed, and each strip reads as one self-contained step.
- **For Systems Atlas.** This is the root of Direction A.
  - The route reads in the direction of travel, left to right on desktop and top to bottom on a phone.
  - Its edge carries a ruled time scale, like Ogilby's mileage.
  - Side roads are started but not followed: secure DNS and the hosts file.
  - An original extension for later: costly steps, such as a TLS handshake or a cold miss, could be drawn as climbs, with hachures along the route.

**Harry Beck, [London Underground diagram](https://mapdesign.icaci.org/2014/01/mapcarte-1365-london-underground-pocket-railways-map-by-harry-beck-1933/) (1933)**
- **What it does.** It keeps only topology and order, on straight segments at fixed angles. The dense centre is enlarged, and one real feature, the Thames, anchors the distortion.
- **For Systems Atlas.** *Keep one real anchor.* In A, time is the only true scale and space is pure topology. The boundaries between regions (your computer, your network, the internet) play the part of the Thames. Avoid a literal subway look: the journey, not the line, is the unit.

**Charles Joseph Minard, [*Napoleon's Russian campaign*](https://mapdesign.icaci.org/2014/08/mapcarte-237365-carte-figurative-des-pertes-successives-en-hommes-de-larmee-francaise-dans-la-campagne-de-russie-1812-1813-by-charles-minard-1869/) (1869)** *(viewed)*
- **What it does.** The width of the band is the size of the army, and it uses two colours only. In the image I viewed, the advance is a tan band and the retreat a black one, with temperature on a shared axis below.
- **For Systems Atlas.** *Two colours for out and back.* This became A's red question and blue answer. Band width could later encode bytes on the render journey: HTML bytes → tokens → DOM nodes → layers → pixels.

**Eduard Imhof and [aerial perspective](https://ikgrelief.ethz.ch/design/aerial-perspective/)** *(viewed)*
- **What it does.** Contrast sharpens towards the peaks and softens towards the lowlands. Light comes from the upper left. Colour tints the shading without destroying form.
- **For Systems Atlas.**
  - *Depth haze for abstraction.* The region in focus is crisp, and far regions fade.
  - *Form and status in separate channels.* Hue is identity and lightness is form. B's isometric faces follow this, with three lightness steps per material and light from the upper left.
  - A's skipped stations fade back to 35% opacity rather than disappearing.

**swisstopo, the ["Map reading" brochure](https://www.swisstopo.admin.ch/dam/en/sd-web/LQOiovlrcX-c/Broschuere_Kartenlesen_Internet_2025_E.pdf); [Natural Earth](https://www.naturalearthdata.com/about/)**
- **What they do.**
  - swisstopo calls symbols "the letters of a language". Its maps at 1:10k to 1:100k all derive from one landscape model, each scale with fixed rules (contour interval per scale), and "selected, simplified, summarised or emphasised" content.
  - Natural Earth stores importance ranks and scale ranges on every feature.
- **Why it works.** Every sheet is derived from one model, so sheets never contradict each other, and zooming is predictable.
- **For Systems Atlas.**
  - *Named scales from one model.* Define the atlas's scales, for example machines, processes, functions and bytes. Write down for each what it selects, simplifies and drops.
  - *Rank and minimum scale as data* on every station and label, so the renderer only filters. A's phone layout is a manual version of this today: it re-sets labels such as the secure DNS note into short lines, and a ranked model would decide this automatically.

**Charles Booth, [poverty maps](https://booth.lse.ac.uk/learn-more/what-were-the-poverty-maps); Cynthia Brewer, [ColorBrewer](https://colorbrewer2.org/learnmore/schemes_full.html)**
- **What they do.**
  - Booth colours each street by an ordered set of classes. I viewed the legend: seven classes from black to yellow. Mixed streets get two colours, and the City is left blank because almost no one lived there.
  - Brewer separates sequential, diverging and qualitative schemes. A Penn State course on her method calls rainbow schemes "almost always the wrong choice".
- **For Systems Atlas.** *Three colour roles, fixed for the whole atlas:*
  - hue for identity (question and answer, region);
  - lightness for order (cost);
  - a diverging scheme centred on a stated budget (hit against miss, or a 16.7 ms frame).
  - *Blank means "does not apply".* The empty part of A's database sheet beyond the replica is honest empty time, not grey filler.

**USGS [US Topo symbol guide](https://www.usgs.gov/ngp-standards-and-specifications/us-topo-map-symbol-guide) and NOAA [U.S. Chart No. 1](https://nauticalcharts.noaa.gov/publications/us-chart-1.html)**
- **What they do.** One published legend covers every sheet, and colour means a class of information.
- **For Systems Atlas.** *An "Atlas Chart No. 1"*: a lettered, versioned symbol book. New journeys add symbols and never redefine existing ones. The [future sheets'](d-future-sheets.html) key table is the first page of it.

**[Axis Maps on labelling](https://axismaps.com/guide/labeling); Stamen, [*What we map in the shadows*](https://stamen.com/what-we-map-in-the-shadows)**
- **What they do.** Water is labelled in italic and regions in letter-spaced capitals. Figure and ground are separated mainly by lightness. Stamen's Toner splits lines, fills and labels into separate layers, so the base can be turned down.
- **For Systems Atlas.** *Label by kind.*
  - Upright condensed caps for things that exist: stations.
  - Italic serif for things that flow or happen: "known, so skipped", "pulling layers".
  - Letter-spaced caps for regions.
  - All three directions follow this, and A most strictly.

**Liben, Myers & Kastens, ["Locating oneself on a map"](https://www.ldeo.columbia.edu/~kastens/pubs/SC6_2008.pdf) (2008), citing Levine**
- **What it says.** Misaligned "you are here" maps send people the wrong way.
- **For Systems Atlas.** *Forward is always the same way.* On a phone, A's route runs down the screen in the direction of scrolling, and enlargements never rotate it.

### Editorial and information design

**Shneiderman, ["The Eyes Have It"](https://drum.lib.umd.edu/items/cd983adb-568a-47d3-b43a-1d8d8b8c72f4/full) (1996); Cockburn, Karlson & Bederson, ["A Review of Overview+Detail, Zooming, and Focus+Context Interfaces"](https://www.microsoft.com/en-us/research/wp-content/uploads/2008/01/cockburn-ComputingSurveys09.pdf) (2008)**
- **What they say.**
  - "Overview first, zoom and filter, then details-on-demand" is "only a starting point". The tasks that follow it include *relate* and *history*.
  - Cockburn et al. find zoom animations of 0.3–1.0 s appropriate, and that overview+detail beat every other technique for understanding documents.
  - Distortion (fisheye) harms spatial judgment.
  - "Desert fog" is losing your bearings at high zoom.
  - Semantic zoom means drawing objects differently at each scale.
- **For Systems Atlas.**
  - *The sheet is the permanent overview;* an enlargement never replaces it.
  - *Semantic zoom, not optical zoom.* E1 is a byte strip, not a magnified dot.
  - *No distortion.*
  - *No zooming into empty regions.* Enlargements exist only where there is content.
  - *History* means Back restores both the case and the step, which `?s=` and `&step=` already do.

**Furnas, generalised fisheye views (1986), as quoted by Cockburn et al.**
- **What it says.** Degree of interest = a-priori importance − distance from focus.
- **For Systems Atlas.** *A fisheye made by leaving things out, not by distorting them.* When the reader is focused on the resolver, distant low-importance stations shrink to ticks on the spine.

**The New York Times, *Snow Fall* (2012), via ["How We Made Snow Fall"](https://source.opennews.org/articles/how-we-made-snow-fall/); The Pudding, ["Responsive scrollytelling best practices"](https://pudding.cool/process/responsive-scrollytelling/)**
- **What they say.**
  - Graphics go where words are weak. Flashy transitions were "toned down or removed".
  - The *Snow Fall* team chose not to offer "the exact same experience across all browsers/devices".
  - Readers jump ahead, so every step must render correctly on its own.
- **For Systems Atlas.**
  - *A "words fail here" test before anything is drawn.*
  - *Steps as pure functions of their index.* C's stepper works this way, which is also why reduced motion and print need no extra work.
  - *A different composition on phones, not a shrunk one.* A rotates, and B re-composes into three figures with legends.

**Hohman, Conlen, Heer & Chau, ["Communicating with Interactive Articles"](https://distill.pub/2020/communicating-with-interactive-articles/) (Distill, 2020)**
- **What it says.** Animation is effective for state transitions. Predicting before a reveal improves recall. There is no clear engagement advantage for scrollytelling.
- **For Systems Atlas.** *"Guess first" moments in study mode*, for example: "How many servers does a usual miss ask?" Tap to reveal the answer, which is one.

**Marie and Otto Neurath, Isotype, via ["The Missing Legacy of Marie Neurath"](https://nightingaledvs.com/the-missing-legacy-of-marie-neurath/)**
- **What it says.** The "transformer" decides what is worth saying before the artist draws, acting as "the trustee of the public".
- **For Systems Atlas.** *A transformer spec for every sheet.* It fixes the one claim, the actors, the colours and the caption before drawing begins. Each study's headline sentence is that claim, for example C's "Most lookups never leave your computer".

**Tufte, micro/macro readings ([review in *Eye*](https://eyemagazine.com/review/article/images-and-information)) and [sparklines](https://www.edwardtufte.com/notebook/sparkline-theory-and-practice-edward-tufte/)**
- **What it says.** A design should be readable as a whole and in detail. Sparklines are "data-intense, design-simple, word-sized graphics".
- **For Systems Atlas.**
  - *Macro:* the whole journey fits one phone column, as A's vertical route shows.
  - *Micro:* every station carries a real arrival time.
  - *Word-sized time chips in prose,* for example "a resolver hit ▮▮ 14 ms", drawn on the same ruler as the sheet.

**Interaction craft: Rauno Freiberg, ["Invisible Details of Interaction Design"](https://rauno.me/craft/interaction-design); Emil Kowalski, ["Great animations"](https://emilkowal.ski/ui/great-animations)**
- **What they say.**
  - Animations must be interruptible, because waiting one out "feels broken".
  - Feedback animations are usually under 300 ms and ease out.
  - Things should open from where they live.
- **For Systems Atlas.** *A tap finishes any transition* (A does this). *Enlargements open from their circle on the map, and close back into it.*

### Type, reading and accessibility numbers

| Concern | Value | Source | Used in the studies |
|---|---|---|---|
| Measure | 45–75 characters, 66 ideal | [Bringhurst via webtypography.net](https://webtypography.net/2.1.2) | Prose held at about 44rem, roughly 66 characters |
| Line spacing | 120–145% of the type size | [Butterick](https://practicaltypography.com/line-length.html) | 1.5–1.62 for body text, which is looser on purpose for long reading |
| Body size, web | 15–25 px | Butterick | 17–18 px |
| Text contrast | 4.5:1 | [WCAG 1.4.3](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) | Measured live on each page |
| Contrast of lines and controls | 3:1 | [WCAG 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html) | Route, answer and outlines (B's fix) |
| Body text, APCA | Lc 75 minimum, 90 preferred | [APCA in a Nutshell](https://git.apcacontrast.com/documentation/APCA_in_a_Nutshell) | Advisory: dark themes keep text at about 14:1 because WCAG 2 overstates dark-mode readability |
| Motion from interaction | Can be disabled | [WCAG 2.3.3](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) | `prefers-reduced-motion` shows the final state |
| Touch targets | 24 px AA, 44 px AAA; Apple 44 pt; Material 48 dp | [WCAG 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) | Case switches are 52 px tall (A) and 50 px (future sheets); B's pills are 44 px; theme buttons are 40 px, which passes AA but not the 44 px AAA target |
| Durations | 50–200, 250–400, 450–600, 700–1000 ms | [Material motion tokens](https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md) | 280 ms per decade; 400 ms log/linear morph |
| Zoom | 0.3–1.0 s, scaled to distance | Cockburn et al. | Planned for enlargements |
| State in the URL | Deep-link expanded panels and state | [Vercel Web Interface Guidelines](https://vercel.com/design/guidelines) | `?s=`, `&step=`, `&x=lin` |
| Reduced motion | Prefer fades to movement | [Josh Comeau](https://www.joshwcomeau.com/react/prefers-reduced-motion/) | Final state, no movement |

---

## Ten rules for Systems Atlas, distilled

1. **One sheet per journey, one key for all sheets.** New journeys add symbols and never redefine existing ones (Chart No. 1, swisstopo).
2. **Time is the only true scale.** Use one shared log ruler and slide its window rather than changing it, and always offer a linear view (Powers of Ten, Worth, the C finding).
3. **Space is topology, with one anchor:** the region boundaries (Beck).
4. **The route reads in the direction of travel,** with side roads started but not followed (Ogilby).
5. **Two signal colours for out and back; everything else is quiet** (Minard, Goodsell, Toner).
6. **Upright for things, italic for events, spaced caps for regions** (Axis Maps, swisstopo).
7. **Detail is an enlargement marked on the sheet,** opened from where it lives, drawn for its own scale, and backed by real bytes (patent rules, Alammar, TLS illustrated, Cockburn).
8. **The resting state answers the question without a click.** Interaction is for going deeper (Magic Ink).
9. **Story mode animates, study mode measures.** Every state can be reached by URL (Bostock, Pudding, Vercel).
10. **Write the claim before drawing,** and never let a metaphor outshine the mechanism (Neurath, Kahn).

---

## How the sources were checked

- **Viewed as images,** through screenshots in headless Chromium:
  - Ciechanowski's *GPS*;
  - *The Illustrated TLS 1.3 Connection*;
  - Imhof's aerial perspective page (ikgrelief);
  - the interactive latency numbers;
  - the Goodsell gallery;
  - Booth's map legend;
  - Ogilby's *Britannia* and Minard's map on MapCarte.

  A screenshot of Beck's MapCarte page was captured but not reviewed.
- **Read as text or source code only:** every other work, including Goodsell's colour notes, Kahn, Biesty, Macaulay, Cajal, *Powers of Ten*, Beck, swisstopo and Natural Earth. Where a description of how a work looks rests on text, I have tried to phrase it as what the source says.
- **Could not be reached:**
  - nytimes.com and reuters.com (403; *Snow Fall* is cited through its makers' Q&A);
  - the ACM Digital Library (403; Cockburn et al. is cited from the author copy, and Furnas only as quoted there);
  - the Eames Office (403);
  - Radical Cartography (expired certificate);
  - shadedrelief.com (403).
- **Not claimed:**
  - The time–distance chart in C is a classic railway timetable form, described at [Time–distance diagram](https://en.wikipedia.org/wiki/Time%E2%80%93distance_diagram). I do not attribute it to a specific inventor here.
  - No artwork, logos or branding were copied. Every diagram in the studies was drawn from scratch in SVG for this study.

### The DNS facts behind every study

- **Stations:** browser host cache → OS stub resolver (for example, systemd-resolved) → home router, which forwards and may cache → recursive resolver → root → `.com` → google.com's nameservers (ns1–ns4).
- **How long answers are kept:**
  - Chromium keeps answers it got from the operating system for about a minute.
  - Answers from its own DNS client keep the record's TTL.
  - google.com's A record has a TTL of 300 s.
  - The `.com` and google.com delegations last 172,800 s (two days). That is why the usual miss skips the root and `.com`.
- **Message sizes:**
  - The question is 28 bytes of DNS: a 12-byte header, the name as `06 google 03 com 00`, then type A and class IN.
  - IP and UDP headers add 28 more, for 56 bytes in total; EDNS would add 11.
  - The answer record is 16 bytes: a 2-byte pointer to the name, the type, the class, a TTL of `00 00 01 2c` (300) and the address.
- **Example address:** `142.250.185.78`. Google's address differs by location.
- **Queries drawn:** A and AAAA are asked in parallel; only A is drawn.
- **Times are illustrative,** for Wi-Fi at home: about 7 ms to the resolver and 10–12 ms from the resolver to each nameserver. Real values can be ten times higher or lower.
- **Future sheets:** their timings are illustrative too. The database sheet assumes a primary and a replica in one data centre on NVMe storage. The Kubernetes sheet assumes a small cluster and an image of a few hundred megabytes.

---

## Files

| File | What it is |
|---|---|
| [index.html](index.html) | Visual summary: the recommendation and the three directions side by side |
| [a-survey-sheet.html](a-survey-sheet.html) | **Direction A, recommended.** Strip map, key, E1 byte strip, E2 TTL ruler, art direction spec |
| [b-specimen-plate.html](b-specimen-plate.html) | Direction B. Isometric plate at three fields of view, plate notes |
| [c-time-ledger.html](c-time-ledger.html) | Direction C. Small multiples, a stepper with a log/linear switch, byte ledger, spec |
| [d-future-sheets.html](d-future-sheets.html) | Direction A extended to a database commit and a Kubernetes pod start, with the shared key table |
| [screenshots/](screenshots/) | Desktop, phone and dark renders of every page |
| [tools/embed-fonts.mjs](tools/embed-fonts.mjs) | Embeds the fonts into each page between the `/* @fonts:start */` and `/* @fonts:end */` markers |

**Fonts.** All fonts are under the SIL Open Font License, embedded as WOFF2 from the Fontsource packages: Source Serif 4, IBM Plex Sans Condensed, IBM Plex Mono, Fraunces, Atkinson Hyperlegible, JetBrains Mono, Newsreader and Inter. To rebuild, fetch the packages with `npm pack @fontsource/<name>`, unpack each into `<dir>/<name>/`, then run `node tools/embed-fonts.mjs <dir>`. The script's header comment lists the exact packages. It only replaces the block between the markers, and running it twice gives the same result.

**Theme.** Every page follows the system light or dark setting, and its button cycles through auto, light and dark.

This is research only. Nothing here is product code, and nothing has been committed, pushed or deployed.
