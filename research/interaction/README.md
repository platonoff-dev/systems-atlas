# Dive and return: interaction and navigation research

Research for the Systems Atlas journey "What happens when you type `google.com` and press Enter". The question: how can a reader follow the whole journey, dive through many layers, and come back without losing their place?

Scope is behaviour and orientation only; a separate study covers art direction. All data in the examples is illustrative. Research date: 2026-12-26.

## Recommendation

**Use a story spine with step-in layers.** The model is a debugger's call stack, written for readers.

1. **Every layer is a story of numbered steps (the spine).** The journey is layer 1. "Find google.com's address" is a step in it. Inside that step is a new layer, Name resolution, with its own steps.
2. **Looking inside is a step into, not an expander.** The new layer takes over the main view with its own heading and spine. It does not open as another accordion inside the old one. NN/g finds that more than two levels of disclosure get people lost. Here every level has the same shape, so depth costs nothing extra.
3. **The path you took is always visible as a stack.** "Layer 1 google.com journey, step 3 of 7 › Layer 2 Name resolution, step 3 of 5 › …". On wide screens the parent layers also stay visible as columns on the left, with "▸ inside" marking the step you entered from. This combines overview and detail, as in Miller columns. On narrow screens the stack collapses to "↩ Back to parent" plus the current layer, and it expands on request.
4. **Stepping out returns to the exact step, with focus on the control you left from, and a one-line recap** of what you saw inside: "google.com is 192.0.2.10. It took about 13 ms."
5. **Alternate paths stay on the spine.** Where a step forks (cache hit, miss or cold), the steps that did not happen stay in the list, crossed out and dashed, with the reason: "Skipped on this path: the cache had the answer." Arrow keys and Next follow the path actually taken. The fork and the point where the paths rejoin are marked.
6. **Concurrency appears only where it is real.** A step can hold parallel lanes, such as the A ∥ AAAA queries, or CNI networking ∥ image pull in the Kubernetes sketch. The spine stays one line.
7. **There are two time views, each with its own job.** The spine shows order and is how you move. A to-scale waterfall below it shows duration and is for understanding. A step that has an inside is exactly as long as the whole layer inside it, which ties the layers together.
8. **The URL is the stack.** For example, `#/google:resolve/resolution:recursive/resolver:lookup/cache:find?sc=miss`. Each step into or out of a layer adds a history entry; moving between steps replaces the current one. So Back, Forward, reload and shared links all land on the same moment. Step IDs are content keys, not indexes.
9. **The path you came by is not the topic's home.** Under the title, "Topic home: Networking › DNS › Caching" gives the topic's one stable place in the encyclopedia, plus "Also part of: …". "Where you are" shows the path this reader took. These are two concepts with two controls, which is what lets a topic be shared by several journeys.

The rest of this document explains why this approach, what it was compared against, and what the Kubernetes check found.

## Feel it

- **[dive-and-return-study.html](dive-and-return-study.html)** is the interaction study. It is a single file with no dependencies. Open it in a browser.
  - Press **Enter** in the address bar, then **→ →** to reach *Find address*.
  - Press **Look inside** (or **↓** on the step list) to step into *Name resolution*. Continue into *Ask resolver*, then *Check cache*. That is layer 4.
  - Switch **Cache hit / Cache miss / Cold miss**. Skipped steps change in every layer, including the parent columns and the waterfall.
  - Press **Esc** three times, or use the browser's Back. You land on *Find address*, with a recap and focus on *Look inside*.
  - The **Study controls** strip has three more things: arriving from a future Kubernetes chapter, opening a topic directly with no journey, and simulating a 360 px screen and reduced motion.
- **[time-representations.html](time-representations.html)** draws the same lookup five ways (ordinal steps, waterfall, stack chart, sequence lanes, branch map) with the same path switch.
- **[screenshots/](screenshots/)** holds captures of the states described below. The script that drove them is [screenshots/flow-check.js](screenshots/flow-check.js).

### What was verified

A headless Chromium script ([flow-check.js](screenshots/flow-check.js)) drove the study through 37 checks, and all of them passed:

- Enter starts the journey, and the arrow keys reach Find address.
- ↓ steps into a layer and focus moves to the new heading. Four layers deep works.
- The path choice is stored in the URL. With a cache miss, the parent column shows Root and .com as skipped.
- Each Esc returns focus to the exact Look inside button and shows a recap.
- Browser Back undoes a return and Forward redoes it, recap included.
- Deep links restore the stack and the step. A link whose layers don't connect is cut back to the part that does.
- Arriving from Kubernetes: the context label is Pod-specific, the cache verdict is Pod-specific, Cold miss is hidden, and Esc returns to the Pod story.
- Arriving directly: there is no Back control, and choosing a journey builds the stack.
- At 360 px with reduced motion emulated: no horizontal scroll, the rail is hidden, the stack collapses to two rows, the transition is a fade instead of a zoom, and the Back/Next bar is sticky.
- No console errors.

Screen-reader output was not tested with a real screen reader.

## What changes on a narrow screen, with a keyboard, and with reduced motion

| | Wide | Narrow (container width ≤ 620 px, also real phones) |
|---|---|---|
| Parent layers | Columns on the left, with the step you are inside highlighted ([03](screenshots/03-cache-hit-wide.png)) | Hidden. Only the stack shows them. |
| Where you are | Every layer listed | "↩ Back to Layer N, parent" plus the current layer. "All N layers" expands it ([09](screenshots/09-narrow-cache-miss.png), [10](screenshots/10-narrow-depth-open.png)) |
| Spine | Numbered labelled steps | Numbered buttons. The step's name is in the panel heading, and every button has a full accessible name. |
| Back / Prev / Next | Inline bar | A sticky bottom bar within thumb reach. The back label is shortened to the parent's name with an ellipsis. |
| Cache table | Table | Each row becomes a two-line card, so there is no horizontal scroll (WCAG 1.4.10) |
| Waterfall | Label, bar and value on one line | Label above the bar |

Narrow layout uses a CSS container query on the app, so the simulated phone in the study controls and a real phone use the same rules.

**Keyboard.**
- ← and → move to the previous or next step on the path taken. Home and End jump to the first or last step.
- ↓ on the step list, or Enter on Look inside, steps in. Esc, or ↑ on the step list, steps out.
- The step list is a single Tab stop that you move through with the arrow keys.
- Stepping in moves focus to the new layer's heading. Stepping out moves it back to the button you left from (WCAG 2.4.3).
- Each move is announced in a polite live region, e.g. "Stepped in: Inside the recursive resolver. Layer 3 of 3. Step 1 of 6: The question arrives. Escape returns to Name resolution."
- Changing the path is announced as a status message and does not move focus (WCAG 4.1.3).
- Next on the last step of a layer becomes "Done, back to parent", so the end of a layer leads back up to where you came from.

**Reduced motion.** With full motion, stepping in zooms in from the step (scaling 0.9 → 1 over 0.32 s) and stepping out zooms out (1.08 → 1). Under `prefers-reduced-motion`, or the study's checkbox, both become a 0.12 s cross-fade with no scaling. The returned-to step gets a still outline instead of a pulse ([11](screenshots/11-narrow-returned.png)). None of the orientation depends on motion: the stack, the spine, the heading and the recap carry it. The animation only reinforces direction. This follows Cockburn et al.: animation helps people build a spatial model but does not improve task performance. It also follows MDN's warning that scaling large objects can trigger vestibular symptoms.

## Kubernetes check: arriving from a future chapter

The study includes a sketch of "A Pod starts and finds its database". Its step 6, "The app looks up `db`", steps into the **same** Name resolution topic, which then steps into the **same** cache topic ([06](screenshots/06-k8s-arrival.png)).

**What works unchanged:**
- The stack and URL carry the arrival thread. Esc returns to the Pod story's step 6, not to the google.com journey.
- "Topic home" stays the same and "Also part of: google.com journey" appears, so the topic visibly belongs to both.
- A link that arrives without any journey ([08](screenshots/08-direct.png)) says so and offers both journeys as ways in. Choosing one builds the stack.
- Links are checked: a frame is kept only if the frame below it actually steps into it.

**What the check forced, already built into the study:**
- **A topic must take context, not be a fixed page.** Name resolution from a Pod is a different story:
  - There is no browser cache.
  - The kubelet-written `resolv.conf` sets search domains and `ndots:5`.
  - `db` expands to `db.shop.svc.cluster.local`.
  - The resolver is CoreDNS, not your network's resolver.
  - On a cache miss, CoreDNS's kubernetes plugin answers from the Services it watches, and nobody outside the cluster is asked.

  A single shared page would be wrong in one journey or the other. In the study each topic is `steps(context)`: one shared shape, with steps and facts bound per journey. A "Seen from: …" label says which binding you are reading.
- **Paths can get deeper.** If the Pod resolves `google.com`, `ndots:5` first makes it try three wrong search-list names, each queried for both A and AAAA. CoreDNS then forwards the name upstream, and the reader would step into the recursive resolver and its cache: five layers deep. This is why each layer re-roots with its own overview instead of nesting, and why the narrow stack collapses.
- **Some steps are parallel.** The Pod story's "Prepare" step runs CNI networking and the image pull at once, so the spine needs steps that can hold lanes. The study supports this.

**Open for the Kubernetes chapter:**
- Much of that story is asynchronous control loops reacting to watched state. "The scheduler notices", "the kubelet notices" is cause and effect, not just order. A future layer about control loops will probably need cause-and-effect arrows between lanes, like Perfetto flows or OpenTelemetry span links, shown by default rather than only when something is selected. The study does not build this.
- Step IDs from one chapter are linked from another, so they must stay stable once published. Perfetto deep-links slices by timestamp and duration, not by ID, for the same reason.

## Four ways to navigate, compared

| Approach | Exemplars | Place kept on return? | Depth beyond 2? | Narrow screens | Verdict |
|---|---|---|---|---|---|
| **Expand in place** | [Illustrated TLS 1.3](https://tls13.xargs.org/#client-hello), accordions, VS Code [Peek](https://code.visualstudio.com/docs/editing/editingevolved#_peek) | Yes, you never leave | Poor. NN/g: [beyond 2 levels "users often get lost"](https://www.nngroup.com/articles/progressive-disclosure/#toc-usability-criteria-for-progressive-disclosure-3) | Good | Use for small inline details (what is a TTL?), not for layers |
| **Continuous zoom canvas** | Powers of Ten, Scale of the Universe, map apps | Partly; you can zoom out | Good, if levels differ only in scale | Poor: pinch conflicts and little room | Rejected. [Cockburn et al. §8](https://www.microsoft.com/en-us/research/wp-content/uploads/2008/01/cockburn-ComputingSurveys09.pdf): users "had to reorient themselves with each zoom action". Our levels differ in kind, not size. A vestibular risk too. |
| **Linked pages and Back** | [alex/what-happens-when](https://github.com/alex/what-happens-when#dns-lookup), Wikipedia | Only via browser history, with no recap and no shown target | Unlimited, but invisible | Good | Rejected as the main model: Back is unlabelled and nothing shows depth |
| **Step-in layers with a stack (recommended)** | Debugger [step into / out](https://developer.chrome.com/docs/devtools/javascript/reference#stepping) and [call stack](https://developer.chrome.com/docs/devtools/javascript/reference#call-stack), Firefox Profiler [committed ranges](https://profiler.firefox.com/docs/#/./guide-ui-tour-timeline?id=the-committed-range-selections), Chrome Performance [breadcrumbs](https://developer.chrome.com/docs/devtools/performance/reference#breadcrumbs), Honeycomb ["(part of a larger trace)"](https://docs.honeycomb.io/investigate/analyze/explore-traces#use-a-span-as-the-root-span), [column views](https://developer.apple.com/design/human-interface-guidelines/column-views#Best-practices) | Yes: exact step, focus and a recap | Good. Every layer has the same shape. | Collapses to a stack like Android [list-detail](https://developer.android.com/develop/adaptive-apps/guides/canonical-layouts#list-detail) | **Recommended** |

## Time, nesting, concurrency, alternate paths: five representations

See [time-representations.html](time-representations.html) ([screenshot](screenshots/20-reps-cold.png)). It uses the same data and the same path switch for every view.

| Representation | Time | Nesting | Concurrency | Alternate paths | Role in the Atlas |
|---|---|---|---|---|---|
| **Ordinal steps** (debugger, [Raft](http://thesecretlivesofdata.com/raft/#election)) | Order only | One layer at a time | Needs a lane mark | Skipped steps stay visible | **The navigation backbone** |
| **Waterfall** (Chrome [Network timing](https://developer.chrome.com/docs/devtools/network/reference#timing-explanation), Honeycomb) | To scale | Indentation | Overlapping bars | Missing bar (DevTools omits DNS Lookup when none is needed) | Secondary view in each layer |
| **Stack chart** (Chrome [flame chart](https://developer.chrome.com/docs/devtools/performance/reference#flame-chart), Firefox [stack chart](https://profiler.firefox.com/docs/#/./guide-ui-tour-panels?id=the-stack-chart)) | To scale | Depth on the y axis; a parent is as wide as its children | Separate tracks per thread | Invisible | A whole-journey minimap at most. Labels don't fit without zoom. |
| **Sequence lanes** (Wireshark [Flow Graph](https://www.wireshark.org/docs/wsug_html_chunked/ChStatFlowGraph.html#ChStatFlowGraph), Perfetto [flows](https://perfetto.dev/docs/instrumentation/track-events#flows)) | Order (rows) | Flat | Natural: two arrows leave at once | A shorter conversation | The body of a layer where several machines talk |
| **Branch-and-bottleneck map** ([Ashwell](https://heterogenoustasks.wordpress.com/2015/01/26/standard-patterns-in-choice-based-games/)) | None | One layer | None | **Every path drawn; the taken one highlighted; they rejoin** | Folded into the spine as fork and rejoin marks plus skipped steps |

Aggregated views (flame graph, speedscope's [Left Heavy and Sandwich](https://github.com/jlfwong/speedscope#views)) were left out on purpose. They remove time and answer "where did the time go", not "what happened next". Brendan Gregg makes the same distinction ([flame graphs vs flame charts](https://www.brendangregg.com/flamegraphs.html#Variations)).

## Sources and what each teaches

Each page was opened during research and its anchors were checked against the fetched page. JavaScript-generated anchors were checked in the page's script or with headless Chromium.

### Interactive explainers
- **Bartosz Ciechanowski, [GPS #time-of-flight](https://ciechanow.ski/gps/#time-of-flight), [#do-i-hear-you](https://ciechanow.ski/gps/#do-i-hear-you); [Mechanical Watch #the-size-of-it-all](https://ciechanow.ski/mechanical-watch/#the-size-of-it-all).**
  - What you see: clickable phrases put the figure next to them into a named state, and the watch article ends by zooming back out to the whole watch at real size.
  - Teaches: text and figure share one state, and a final return to the whole re-orients the reader.
  - Limit: detail is only one level deep, with no return problem to solve and no depth cue.
- **The Illustrated TLS 1.3 Connection, [#client-hello](https://tls13.xargs.org/#client-hello), [#open-all](https://tls13.xargs.org/#open-all); Illustrated QUIC, [#client-initial-packet](https://quic.xargs.org/#client-initial-packet).**
  - What you see: records expand in place, with Annotate and Show code as further depths. The hash updates through `replaceState`.
  - Teaches: every expanded state can be linked, and the datagram → packet → message nesting shows protocol layers.
  - Limit: Back does not undo a dive, and there are no branches.
- **Bret Victor, [Up and Down the Ladder of Abstraction](http://worrydream.com/LadderOfAbstraction/)** (sections "Abstracting Over Time" and "Stepping Back Down").
  - What you see: the "Stepping Back Down" section overlays the concrete car on the abstract view; hovering any point of the path shows the car at that moment.
  - Teaches: every point on an overview should map to a concrete moment. "Stepping down is as important as stepping up."
- **Distill, [Communicating with Interactive Articles #reducing-cognitive-load](https://distill.pub/2020/communicating-with-interactive-articles/#reducing-cognitive-load), [#connecting-people-and-data](https://distill.pub/2020/communicating-with-interactive-articles/#connecting-people-and-data).**
  - Details on demand should appear "in the context of the whole".
  - Teaches: research does not settle stepper versus scroll, so choose on other grounds.
- **[The Secret Lives of Data: Raft #election](http://thesecretlivesofdata.com/raft/#election).**
  - What you see: a narrated, steppable timeline with concurrent actors and visible timers, plus chapters reachable by hash.
  - Teaches: the strongest example found of concurrency under one story.
  - Limit: chapters are flat.
- **Julia Evans, [DNS trace tool](https://dns-lookup.jvns.ca/trace.html) and [Mess With DNS](https://messwithdns.net/).**
  - What you see: the trace tool repeats the same Request/Answer card for root, then TLD, then authoritative. Mess With DNS's negative-caching experiment shows caching as queries that never arrive.
  - Teaches: draw recursion as a repeated card, and draw caching as what didn't happen.
- **DNSimple, [How DNS Works, ep. 6](https://dnsimple.com/comics/how-dns-works/ep6/).** Correction: this comic is by DNSimple, not Julia Evans.
  - What you see: on the way back, the resolver recaps each stop in a sentence.
  - Teaches: this is the model for the study's return recap.
- **[alex/what-happens-when #dns-lookup](https://github.com/alex/what-happens-when#dns-lookup).**
  - What you see: a flat table of contents. Alternate paths are sibling sections ("If a packet is dropped"). The DNS section stops at "ask the configured server" and never covers recursion.
  - Teaches: it is a ready outline for the spine, and its DNS section is where the Atlas can add the most.
- **The Pudding, [Responsive scrollytelling best practices](https://pudding.cool/process/responsive-scrollytelling/)** ("To scroll or stack?").
  - Don't depend on hover on mobile, and avoid `vh` units.
  - The study uses buttons for steps rather than scroll position, because a branching, layered story needs explicit stops. This goes against the Pudding's anti-stepper advice, which assumes a straight story.
- **Wikimedia, [Page Previews A/B tests](https://www.mediawiki.org/wiki/Page_Previews#2017-2018_A/B_tests_on_English_and_German_Wikipedias).**
  - Readers explored more distinct pages, and Back-button use fell.
  - Teaches: evidence for peeking before diving. The study's "Inside this step" list is a peek that doesn't need hover.

### Developer tools
- **Chrome DevTools Network, [#timing-explanation](https://developer.chrome.com/docs/devtools/network/reference#timing-explanation).**
  - DNS Lookup is "shown only when a new DNS lookup is needed", so a skipped phase is how a cache hit shows.
  - Correction: there is no separate SSL phase; Initial connection includes it.
- **Chrome DevTools Performance, [#breadcrumbs](https://developer.chrome.com/docs/devtools/performance/reference#breadcrumbs), [#event-initiators](https://developer.chrome.com/docs/devtools/performance/reference#event-initiators).**
  - Zoom levels build a clickable chain of breadcrumbs, and arrows show what initiated what.
  - Limit: the crumbs are labelled by time range, not meaning. Our stack is labelled by meaning.
- **Firefox Profiler, [committed range selections](https://profiler.firefox.com/docs/#/./guide-ui-tour-timeline?id=the-committed-range-selections), [share a profile](https://profiler.firefox.com/docs/#/./guide-getting-started?id=share-a-profile).**
  - "The current view and all of the filters … will be encoded into the URL".
  - Teaches: the view state is the URL.
- **Perfetto, [#flows](https://perfetto.dev/docs/instrumentation/track-events#flows), [#pinning-tracks](https://perfetto.dev/docs/visualization/perfetto-ui#pinning-tracks), [#selecting-a-slice-on-load](https://perfetto.dev/docs/visualization/deep-linking-to-perfetto-ui#selecting-a-slice-on-load).**
  - Tracks hold concurrent work and flows connect causes across them.
  - Deep links avoid slice IDs because they "are not stable", which is why our step keys must be stable.
  - Limit: flows appear only after you select something.
- **Honeycomb, [#use-a-span-as-the-root-span](https://docs.honeycomb.io/investigate/analyze/explore-traces#use-a-span-as-the-root-span), [#collapse-and-expand-spans](https://docs.honeycomb.io/investigate/analyze/explore-traces#collapse-and-expand-spans).**
  - The "(part of a larger trace) → View full trace" placeholder is the best "you are inside X" cue found.
- **Grafana trace view, [#timeline](https://grafana.com/docs/grafana/latest/visualizations/explore/trace-integration/#timeline)** (critical path), and **OpenTelemetry [span links](https://opentelemetry.io/docs/concepts/signals/traces/#span-links)** (cause and effect that isn't parent and child).
  - Both are needed later for the Kubernetes control loops.
- **Chrome debugger, [#stepping](https://developer.chrome.com/docs/devtools/javascript/reference#stepping), [#call-stack](https://developer.chrome.com/docs/devtools/javascript/reference#call-stack); VS Code [#_debug-actions](https://code.visualstudio.com/docs/debugtest/debugging#_debug-actions).**
  - Step into, over and out, and a call stack you can click.
  - This is the recommended model. Its limits: the stack exists only while paused, and there is no time view. The Atlas adds both.
- **VS Code, [#_peek](https://code.visualstudio.com/docs/editing/editingevolved#_peek), [#_breadcrumbs](https://code.visualstudio.com/docs/editing/editingevolved#_breadcrumbs).**
  - Peek is inline and Escape closes it. Go to Definition plus Back is the full move.
  - Teaches: two kinds of zoom, and breadcrumbs with sibling lists.
- **Wireshark, [Flow Graph](https://www.wireshark.org/docs/wsug_html_chunked/ChStatFlowGraph.html#ChStatFlowGraph).** Hosts as lifelines and packets as arrows: the sequence-lane form.
- **speedscope, [#views](https://github.com/jlfwong/speedscope#views)** and **Brendan Gregg, [#Variations](https://www.brendangregg.com/flamegraphs.html#Variations).**
  - One set of data, several lenses. A journey needs the time-ordered lens.

### Navigation, HCI and accessibility
- **Cockburn, Karlson & Bederson, ["A review of overview+detail, zooming, and focus+context interfaces"](https://www.microsoft.com/en-us/research/wp-content/uploads/2008/01/cockburn-ComputingSurveys09.pdf)**, §8, §4.3 and §7.2.3.
  - Zooming costs reorientation, and overview+detail is preferred.
  - "Changes in the detail view should be immediately reflected in the overview", which is why switching the path updates the parent columns.
  - Transitions of 0.3–1 s work well. Animation helps build a spatial model but not task speed.
- **Furnas & Bederson, [Space-scale diagrams](https://www.cs.umd.edu/projects/hcil/jazz/learn/papers/chi-95-spacescale.pdf)** (sections "Optimal pan-zooms and shortest paths" and "Showing semantic zooming").
  - To move between two deep points, rise to their shared ancestor and descend again. That is clicking a stack row.
  - A topic should look different at different depths: one line in the parent's peek, the full layer when you are inside it.
- **NN/g, [Breadcrumbs guidelines](https://www.nngroup.com/articles/breadcrumbs/#toc-guidelines-for-using-breadcrumbs-on-desktop-1)** ("current location … not the session history"; with several parents, pick a canonical path) and **[Polyhierarchy](https://www.nngroup.com/articles/polyhierarchy/#toc-wayfinding-and-polyhierarchies-can-conflict).**
  - Together they are the basis for keeping "Topic home" (where the topic lives) separate from "Where you are" (the path you took).
- **NN/g, [User control and freedom](https://www.nngroup.com/articles/user-control-and-freedom/#toc-meet-users-expectations-when-using-a-back-link-2)**: Back means "from whichever direction the user came". **[You Are Here](https://www.nngroup.com/articles/navigation-you-are-here/#toc-typical-you-are-here-mechanisms-2)**: any page can be the first page.
- **NN/g, [Progressive disclosure](https://www.nngroup.com/articles/progressive-disclosure/#toc-usability-criteria-for-progressive-disclosure-3).** More than two levels gets people lost. This is the main argument against nested expanders.
- **Apple HIG, [Column views](https://developer.apple.com/design/human-interface-guidelines/column-views#Best-practices)** and **[Split views](https://developer.apple.com/design/human-interface-guidelines/split-views#Best-practices)** ("persistently highlight the current selection in each pane"); **SwiftUI, [collapsed split views](https://developer.apple.com/documentation/swiftui/navigationsplitview#Collapsed-split-views)**; **Android, [list-detail](https://developer.android.com/develop/adaptive-apps/guides/canonical-layouts#list-detail)** and **[back behaviour](https://developer.android.com/develop/ui/compose/layouts/adaptive/list-detail#backnavigationbehavior_options).**
  - Columns on wide screens collapse to a stack on narrow ones, and resizing keeps the selection.
- **Sam Kabo Ashwell, [Standard Patterns in Choice-Based Games](https://heterogenoustasks.wordpress.com/2015/01/26/standard-patterns-in-choice-based-games/)** (Branch and Bottleneck; spoke and hub).
  - Hit, miss and cold are branches that rejoin. A dive and return is a spoke and hub.
  - Branches "rely on heavy use of state-tracking", which is why the recap says which branch you took.
- **MDN, [History API in single-page apps](https://developer.mozilla.org/en-US/docs/Web/API/History_API/Working_with_the_History_API#single-page_applications_and_session_history)** and **Baymard, [Back-button expectations](https://baymard.com/blog/back-button-expectations#how-users-expect-the-back-button-to-work).**
  - When most of the view changes, people see a new page and expect Back to undo it. So stepping in or out pushes a history entry, and moving between steps replaces it.
- **Chrome, [view transitions and reduced motion](https://developer.chrome.com/docs/web-platform/view-transitions/same-document#react_to_the_reduced_motion_preference)** ("reduced motion doesn't mean … no motion") and **MDN, [prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion)** (scaling as a vestibular trigger).
  - Hence a cross-fade instead of a zoom.
- **Gatsby and Fable user testing, [accessible client routing](https://www.gatsbyjs.com/blog/2019-07-11-user-testing-accessible-client-routing/#recommendations-finding-common-ground).**
  - On a route change, focus a small target and announce the change.
- **WAI-ARIA APG, [Breadcrumb](https://www.w3.org/WAI/ARIA/apg/patterns/breadcrumb/#wai-ariaroles,states,andproperties)** and **[Tree View keyboard](https://www.w3.org/WAI/ARIA/apg/patterns/treeview/#keyboardinteraction)**.
- **WCAG 2.2 [2.4.3 Focus Order](https://www.w3.org/WAI/WCAG22/Understanding/focus-order.html#examples), [2.4.8 Location](https://www.w3.org/WAI/WCAG22/Understanding/location.html#benefits), [2.4.11 Focus Not Obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html#intent), [2.3.3 Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html#intent), [1.4.10 Reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html#intent), [4.1.3 Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html#intent).**

### DNS and Kubernetes facts behind the illustrative data
- **Chromium, [net/dns README](https://chromium.googlesource.com/chromium/src/+/HEAD/net/dns/README.md).** It covers the host cache first, then either the system resolver (`getaddrinfo`) or Chrome's built-in client, with A and AAAA as separate transactions.
  - [`host_resolver_manager_job.cc`](https://chromium.googlesource.com/chromium/src/+/HEAD/net/dns/host_resolver_manager_job.cc) sets a 60 s minimum cache time.
  - The study simplifies this by always showing the OS step.
- **[RFC 1034 §5.3.3](https://www.rfc-editor.org/rfc/rfc1034.html#section-5.3.3)** (the resolver checks its cache first, then follows referrals), **[RFC 2308 §5](https://www.rfc-editor.org/rfc/rfc2308.html#section-5)** (negative caching), and **[RFC 8305 §3](https://www.rfc-editor.org/rfc/rfc8305.html#section-3)** (AAAA and A sent back to back).
  - The study draws the A and AAAA queries as parallel without fixing an order.
- **Latency orders of magnitude: [PowerDNS](https://powerdns.org/dns-latencies/) and [Google Public DNS #cache_misses](https://developers.google.com/speed/public-dns/docs/performance#cache_misses).**
  - A cache hit takes well under a millisecond.
  - Authoritative servers answer in tens to hundreds of milliseconds.
- **A full walk from the root is rare.** The root and `.com` referrals are cached for days; a live `dig` on 2026-12-26 showed a 172800 s TTL for the `.com` referral. That is why the study has both *Cache miss* (ask ns1 only) and *Cold miss*.
- **Kubernetes, [DNS for Services and Pods #namespaces-of-services](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/#namespaces-of-services)** (resolv.conf, search domains, `ndots:5`), **[CoreDNS ConfigMap options](https://kubernetes.io/docs/tasks/administer-cluster/dns-custom-nameservers/#coredns-configmap-options)** (`cache 30`, `forward`), and **[NodeLocal DNSCache](https://kubernetes.io/docs/tasks/administer-cluster/nodelocaldns/#introduction).**
- **[mrkaran.dev on ndots](https://mrkaran.dev/posts/ndots-kubernetes/#playing-around-with-ndots).** A capture of search-list expansion producing NXDOMAIN answers before the real name resolves.
- **[jamiehannaford/what-happens-when-k8s](https://github.com/jamiehannaford/what-happens-when-k8s#cni-and-pod-networking).** DNS appears in one line, the resolv.conf setup. A future chapter would need to add the lookup itself.

### Not verified
- Furnas's 1986 fisheye paper: the scan could not be read, so the degree-of-interest (DOI) idea is cited through Cockburn §5.1.
- The m3.material.io pages did not render, so the Android pages were used instead.
- Scale of the Universe refused automated fetches, so its behaviour comes from Wikipedia.
- There is no measured source for in-cluster CoreDNS latency. The "about 1 ms" figure is an estimate.
- The study has not been checked with a real screen reader.

## Open questions

1. **Narrow-screen return position.** When the step you return to has a long panel, focus lands on Look inside and the compact "Where you are" line scrolls out of view ([11](screenshots/11-narrow-returned.png)). One fix is a one-line sticky "where you are" header with `scroll-padding-top`, to satisfy WCAG 2.4.11. That would mean two sticky bars on a phone. This needs testing.
2. **Spine length.** Seven steps fit as numbered buttons at 360 px. A layer with 12 or more steps would need grouping, which suggests a rule of about seven steps per layer.
3. **Peek versus dive.** The study has only the full dive, plus a list of what is inside. A peek inside the layer that you can close with Escape, like VS Code's Peek, could suit small layers. It is worth testing whether readers miss it.
4. **Cause and effect across lanes** for the Kubernetes control loops: flow arrows shown by default, plus a critical-path highlight. Neither is built yet.
5. **Usability test** with the NN/g method: interrupt a reader four layers deep and ask "Where are you, and how do you get back?", then repeat on a phone.

## Files

- [README.md](README.md): this report.
- [dive-and-return-study.html](dive-and-return-study.html): the interaction study.
- [time-representations.html](time-representations.html): five representations of the same data.
- [screenshots/](screenshots/): the states referenced above, plus [flow-check.js](screenshots/flow-check.js), the headless check. To run it, install Playwright first, then run `node flow-check.js <absolute path to the study> <output dir>`.
