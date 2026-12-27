# How Systems Atlas should explain an event

Status: research study, December 2026. Nothing here is implemented.

The question: how should each event in a journey be explained so that a curious newcomer can follow the story and a systems engineer can keep digging down to the implementation? This study answers it, shows a worked sample for the hostname lookup, and checks that the method also fits a future database-commit chapter.

- Worked sample: [examples/dns-lookup.md](examples/dns-lookup.md)
- Transfer check: [examples/db-commit-check.md](examples/db-commit-check.md)
- Authoring guide: [authoring-guide.md](authoring-guide.md)
- Testing understanding: [understanding-test.md](understanding-test.md)
- All sources, with how each was checked: [sources.md](sources.md)

## Recommendation

Build every event the same way: **a one-paragraph story beat on the spine, one to three reader questions, and behind each question the same five-rung ladder, ending in a rejoin line.**

| Rung | Name | What it does | Who it is for |
|---|---|---|---|
| 0 | Story | What happens and why it matters, in two to four plain sentences. It ends on the problem that the next event solves. | Everyone |
| 1 | Mechanism | Names the parts and what each does, then gives the causal chain. One diagram, with a caption that says what to notice. | Newcomers |
| 2 | Edges | A case where the usual path does not happen (a counterexample), one documented misconception stated and refuted, and a prediction the reader can test. | Newcomers, then everyone |
| 3 | Real system | Which components of real software do this, and the commands or tools that let you watch it happen. | Practitioners |
| 4 | Source | One implementation detail with a pinned permalink to code or to an RFC section, and what that detail means for behavior you can see. | Engineers |
| ↩ | Rejoin | One sentence that restates the state the story now has and names the next event. The reader returns to the spine where they left it. | Everyone |

Questions are written in the reader's voice ("How does the browser know where to send this?") and are the only way into the ladder. A reader can stop on any rung, and an expert can jump straight to rung 3 or 4. Interactivity is used for one job: when the lesson is how an output changes as one input changes, and the reader has made a prediction first. Where a real tool can do that job (`dig`, `psql`), the real tool is better than a widget.

What follows separates **what the research found** from **my design judgment**. The research is strong on some rungs and silent on others. I mark which is which.

## 1. Research findings

The source list and how each source was checked are in [sources.md](sources.md). The effect sizes below are reported as the papers report them. Single-lab effects tend to shrink in meta-analyses, so read them as directions, not promises.

### 1.1 Different readers need opposite things

- **Expertise reversal.** Support that helps novices can stop helping, or harm, readers who already know the material ([Kalyuga 2007](https://www.uky.edu/~gmswan3/EDC608/Kalyuga2007_Article_ExpertiseReversalEffectAndItsI.pdf), p. 518: "what is essential for novices could be redundant for more knowledgeable learners"). Hypertext studies show the same reversal, and so do worked examples and integrated text in diagrams.
- **The effect is asymmetric.** A 2025 meta-analysis of 60 studies found that giving novices assistance helps more (d = 0.505) than withholding it from experts helps experts (d = 0.428) ([Tetzlaff et al. 2025](https://doi.org/10.1016/j.learninstruc.2025.102142)).
- **A quick test can sort readers.** Asking learners for only their first step on a task correlated up to .92 with full tests and took far less time (Kalyuga 2007, the "rapid diagnostic" section).

### 1.2 Jargon and prerequisites

- **Pretraining.** Learners understand an explanation of a mechanism better when they already know the names and behaviors of its parts. In three experiments, pretraining improved transfer, and the same material given after the lesson did not match it ([Mayer, Mathias & Wetzell 2002](https://doi.org/10.1037/1076-898X.8.3.147); [Mayer & Moreno 2003](https://www.uky.edu/~gmswan3/575/9_ways_to_reduce_CL.pdf), p. 47: "Students understand a multimedia presentation better when they know the names and behaviors of the components in the system").
- **Jargon lowers fluency, and hover definitions did not fix it.** In one experiment (N = 650), jargon made science text harder to process, and mouseover definitions did not restore fluency ([Bullock et al. 2019](https://doi.org/10.1177/0963662519865687)). This study measured attitudes, not comprehension, so the evidence is weak.
- **Advance organizers have a small effect.** A meta-analysis of 135 studies found ES ≈ .21, with methodological confounds ([Luiten, Ames & Ackerson 1980](https://doi.org/10.3102/00028312017002211)).
- **Prior knowledge varies too much for a general rule.** Prior knowledge strongly predicts post-test scores but not learning gains, and the variation is wide ([Simonsmeier et al. 2022](https://doi.org/10.1080/00461520.2021.1939700)).

### 1.3 Misconceptions

- **Refutation texts work moderately.** A refutation text "states a common misconception about a subject, refutes it, and provides an explanation of the correct conception." The meta-analysis found g = 0.41, or 0.28 after correcting for publication bias, and age and prior knowledge did not moderate it ([Schroeder & Kucera 2022](https://doi.org/10.1007/s10648-021-09656-z)). A preregistered 2025 meta-analysis of 76 studies agrees ([Danielson et al. 2025](https://doi.org/10.1080/00461520.2024.2365628)).
- **Restating the myth rarely backfires.** "Backfire effects are not a robust empirical phenomenon" ([Swire-Thompson et al. 2020](https://doi.org/10.1016/j.jarmac.2020.06.006)).
- **Analogies can create misconceptions.** Analogies help when the text says where they break down ([Richland & Simms 2015](https://learninglab.uchicago.edu/Publications_files/Richland%26Simms_WIREs.pdf), p. 20). A single analogy that is stretched too far planted misconceptions in medical students ([Spiro et al. 1988](https://ideals.illinois.edu/items/18096/bitstreams/64760/data.pdf), p. 11). That evidence is descriptive, not experimental.

### 1.4 Causal explanation

- **People overrate their understanding of mechanisms more than their knowledge of facts or stories** ([Rozenblit & Keil 2002](https://doi.org/10.1207/s15516709cog2605_1)). The story level can feel understood without being understood.
- **Quantitative detail can hurt a qualitative model.** Adding formulas to a lesson on how ocean waves work lowered transfer ([Mayer & Jackson 2005](https://doi.org/10.1037/1076-898X.11.1.13)).
- **Explanations help, and self-explanation helps more.** Prompted self-explanation gives g = .55. Against instructor-provided explanations the gain is smaller (g = .35), so a good provided explanation captures much of the benefit ([Bisra et al. 2018](https://doi.org/10.1007/s10648-018-9434-x)).
- **Segmenting and signaling help moderately.** Breaking material into learner-sized segments ([Rey et al. 2019](https://doi.org/10.1007/s10648-018-9456-4)) and cueing what to look at (transfer g = 0.33, [Schneider et al. 2018](https://doi.org/10.1016/j.edurev.2017.11.001)) both help. Putting words next to the picture they describe helps (g = 0.63, [Schroeder & Cenkci 2018](https://doi.org/10.1007/s10648-018-9435-9)).
- **Seductive details usually hurt, but not always.** Interesting but irrelevant material usually hurts learning ([Sundararajan & Adesope 2020](https://doi.org/10.1007/s10648-020-09522-4)). One study found that marking digressions as separate boxes cancelled the harm ([Wesenberg et al. 2026](https://eric.ed.gov/?id=EJ1496096), which needs replication).

### 1.5 Prediction, retrieval and testing

- **Predicting before a demo works; watching alone does not.** In a physics course, students who only watched a demonstration did no better than students who did not see it. Students who predicted first did better: 61% correct with no demo, 70% after watching, 77% after predicting, 82% after predicting and discussing. Predicting cost about two minutes ([Crouch et al. 2004](https://doi.org/10.1119/1.1707018)).
- **Prediction works through surprise.** Predicting creates "the opportunity for the learner to be surprised", and more surprise went with more learning ([Brod, Hasselhorn & Bunge 2018](https://escholarship.org/content/qt0qn99739/qt0qn99739_noSplash_c8cf6501aac0923a831547b6df257a04.pdf)).
- **Prequestions help only the questioned content.** They help memory for the content they ask about, provided the answer follows. Benefits for other content are inconsistent ([Pan & Carpenter 2023](https://doi.org/10.1007/s10648-023-09814-5)).
- **Testing beats rereading for retention**, even though rereading makes learners feel more confident ([Roediger & Karpicke 2006](https://doi.org/10.1111/j.1467-9280.2006.01693.x); [Dunlosky et al. 2013](https://doi.org/10.1177/1529100612453266) rates practice testing high utility).
- **Measure understanding with transfer tests.** Mayer measures understanding by transfer, meaning solving a new problem with the mechanism, rather than by recall ([Mayer & Moreno 2003](https://www.uky.edu/~gmswan3/575/9_ways_to_reduce_CL.pdf), p. 43). In concept inventories the wrong answers are built from real misconceptions, and "'errors' on the Inventory are more informative than 'correct' choices" ([Hestenes et al. 1992](https://davidhestenes.net/modeling/R&E/FCI.PDF)).

### 1.6 Manipulation and interactivity

- **Manipulation alone is only "active".** In ICAP, manipulating something counts as "active" engagement. Generating your own output, such as a prediction or an explanation, counts as "constructive", which ranks higher ([Chi & Wylie 2014](https://doi.org/10.1080/00461520.2014.965823)).
- **Simulations teach only with feedback and constraints.** "If the simulation simply demonstrates the motion of an object, students rarely develop new ideas", and "the more the students believe they know, the less they engage" ([Adams et al. 2008](https://phet.colorado.edu/publications/archive/PhET%20interview%20Paper%20Part%20I.htm)). Productive exploration needed real-time feedback, views of things you cannot otherwise see, and implicit constraints on what can be changed ([Podolefsky et al. 2010](https://doi.org/10.1103/PhysRevSTPER.6.020117)). These are qualitative interview studies.
- **Unguided discovery hurts; guided discovery helps.** Unassisted discovery is worse than explicit instruction (d = −0.38), and guided discovery is better (d = 0.50) ([Alfieri et al. 2011](https://www.fisme.science.uu.nl/publicaties/literatuur/2011_alfieri_discovery_learning.pdf)). Trying a problem before instruction helps modestly (g = 0.36) when the design is faithful ([Sinha & Kapur 2021](https://doi.org/10.3102/00346543211019105)).
- **Animation adds little unless the change itself is the lesson.** When animations seem better than static pictures, they usually carried more information ([Tversky, Morrison & Bétrancourt 2002](https://hci.stanford.edu/courses/cs448b/papers/Tversky_AnimationFacilitate_IJHCS02.pdf)). A meta-analysis found d = 0.37 overall, largest for procedural-motor skills ([Höffler & Leutner 2007](https://doi.org/10.1016/j.learninstruc.2007.09.013)).
- **Pacing controls help less than they seem to.** Learner pacing is confounded with segmentation in most studies, and most learners given a pause button never used it ([Spanjers et al. 2010](https://repub.eur.nl/pub/19682/201020040109.pdf)).

### 1.7 Navigating branches and returning

- **Hierarchy beats a network for newcomers.** Low-knowledge readers were more disoriented by a network-shaped concept map than by a hierarchical one. High-knowledge readers showed no difference ([Amadieu et al. 2009](https://research.ou.nl/ws/files/1022307/Amadieu-etal_LI_2009.pdf)). A review reports that hypertext helps low-knowledge readers when it is hierarchical and matches the domain ([DeStefano & LeFevre 2007](https://doi.org/10.1016/j.chb.2005.08.012); I saw only a snippet of the abstract).
- **Overview maps are not proven to reduce disorientation** ([Salmerón et al. 2009](https://www.uv.es/lasalgon/papers/2009_graph_overviews.pdf), p. 3).
- **No direct evidence on rejoining a story after a digression.** The closest is task-interruption research, where cues seen just before an interruption shorten the time it takes to resume ([Altmann & Trafton 2004](https://escholarship.org/content/qt18b4r661/qt18b4r661.pdf)). Carrying that over to reading is an inference.

### 1.8 What strong explainers do

From pages I or a research agent opened. Details and quotes are in [sources.md](sources.md#explainers).

- **The thing comes before its name.** Ciechanowski's [GPS](https://ciechanow.ski/gps/) lets you intersect circles before he says "trilateration". Sam Rose's [Bloom filters](https://samwho.dev/bloom-filters/) shows `contains` returning true before naming "false positive".
- **State the wrong belief, then correct it.** Julia Evans lists this as a fix in [Patterns in confusing explanations](https://jvns.ca/blog/confusing-explanations/) ("State an incorrect belief the reader might have"). Her [DNS propagation post](https://jvns.ca/blog/2021/12/06/dns-doesn-t-propagate/) is built on it.
- **Keep the real term, because readers need it to search.** Evans: without the term, "it's impossible for the reader to search & learn more about the concept."
- **Step back down after every abstraction.** Bret Victor, [Up and Down the Ladder of Abstraction](http://worrydream.com/LadderOfAbstraction/): "stepping down is as important as stepping up."
- **Recap after an inline expansion.** Nicky Case's [Nutshell](https://ncase.me/nutshell/) "recaps the sentence afterwards, so your reader never loses context." It is the closest existing pattern to our rejoin.
- **Use real, reproducible artifacts.** [The Illustrated TLS 1.3 Connection](https://tls13.xargs.org/) annotates every byte of one real, deterministic session. Evans runs real `dig` commands.
- **Guide interaction; don't hand over an open sandbox.** Amit Patel prefers to "guide reader through main concepts, not throw them into an open ended simulation" ([talk notes](https://redblobgames.com/x/2306-educ432)). Andy Matuschak: "giving the reader a sandbox at the end of an article... rarely leads to anything interesting" ([note](https://notes.andymatuschak.org/zB5wf5crA1jVZb6CycZSjGRTjSkw2BpsdjG)).
- **Uneven depth is how accumulated references fail.** [alex/what-happens-when](https://github.com/alex/what-happens-when) spends about 137 lines on keyboard input and about 18 on DNS, and still describes RSA key exchange and SPDY. Kosaka's [Inside look at modern web browser, part 2](https://developer.chrome.com/blog/inside-browser-part2) covers DNS and TLS in one clause. The conventional [Cloudflare DNS explainer](https://www.cloudflare.com/learning/dns/what-is-dns/) names no misconception and asks for no prediction.

## 2. Design judgment

Each choice below says which findings it rests on. Where the research is silent, I say so.

### 2.1 Fixed rungs, chosen by question

*Rests on:* expertise reversal (1.1), hierarchy over network for newcomers (1.7), the uneven-depth failure (1.8).

A newcomer gets rung 0 and rung 1 by default. Neither is forced on an engineer. The rungs are the same in every event and every chapter, so the structure stays a predictable hierarchy rather than a web of links, and readers learn where things live. Because every rung has a fixed job, each event must cover the same kinds of content, and that prevents the "137 lines on keyboards, 18 on DNS" failure.

Entry is by question rather than by a "more detail" button. A question says what the zoom will answer, which works as a cue before the interruption, and it lets one event offer several independent ladders. ("How does the browser know where to send this?" and "Why https and not http?" are separate ladders from the same event.)

For experts I would not build adaptive routing up front. A visible "skip to the real system" link on every ladder is cheap. The asymmetry finding (1.1) says the bigger risk is under-supporting novices, not boring experts.

### 2.2 Jargon: a budget, and the thing before the name

*Rests on:* pretraining (1.2), the explainer practice of naming after showing (1.8), the jargon finding (1.2, weak).

- Rung 0 introduces no new technical term. If the story needs one, it goes on rung 1.
- Rung 1 opens with a short "parts" list giving each component's name and what it does (pretraining), then the causal chain that uses those names.
- Each rung introduces at most three new terms. Each is defined in plain words in the sentence where it first appears. A hover definition is a backup, not the definition.
- Keep the real term ("recursive resolver", not "the helper server") so readers can search for it. Give a plain gloss next to it.
- Numbers (TTL values, byte layouts, effect sizes) wait until rung 2 or later. Rung 1 builds the qualitative model (1.4).

### 2.3 Prerequisites are state, not reading lists

*Rests on:* the small effect of advance organizers (1.2) and the pretraining finding.

Each event declares what the reader is assumed to have from earlier events (for example, "the browser has a URL"). The rejoin line of the previous event restates that state, so no event depends on a prerequisite page. Where a concept from another chapter is needed (an IP address, for instance), link it as a question ("What is an IP address?") that opens that concept's own ladder, not a "read this first" banner. The journey map works as the overview. I would not spend design effort on separate organizers, because their measured effect is small.

### 2.4 Misconceptions: only documented ones, in refutation form

*Rests on:* refutation texts (1.3), Evans's practice (1.8).

Rung 2 holds at most one misconception per question, written as: the belief in the reader's words → why it is plausible → why it is wrong → the correct mechanism. Use only misconceptions with evidence: a source that names them, or one that appeared in reader testing. Repeating the myth is acceptable (1.3). Every analogy gets a sentence saying where it breaks down (1.3). The DNS sample retires "DNS is the phonebook of the internet" for this reason: a phonebook does not expire its entries, and expiry is the most important behavior of DNS.

### 2.5 Causal chains, not component tours

*Rests on:* the illusion of explanatory depth and the detail findings (1.4).

Rung 1 is written as a chain where each step says which part acts, what it does, and why that causes the next step. The test is that the chain still makes sense with every "and then" replaced by "so" or "because". A tour that lists components and what they are fails that test. One diagram per rung. The caption says what to notice ("only the last server knows the answer"), not what the diagram is ("DNS lookup diagram").

### 2.6 When the reader should manipulate something

*Rests on:* prediction (1.5), ICAP and simulations (1.6), and explainer practice (1.8).

Add a manipulable only when **all** of these are true:

1. The lesson is a relationship between an input and an output (cache age → whether the network is contacted; `synchronous_commit` → whether COMMIT waits for the disk), not a fixed sequence of steps.
2. The output is normally invisible, and making it visible is the point.
3. The reader is asked to predict before touching it.
4. It has one control and a "notice" cue that points at the output.

A fixed sequence, such as the walk from root to .com to google.com, gets a stepped static diagram that the reader advances, not an animation. Where a real command shows the relationship (`dig` twice, `pg_current_wal_insert_lsn()` before and after), use the real command first. It is truer, it transfers to the reader's own machine, and it costs nothing to build. Build a widget only for readers who cannot run commands, and then copy the real output rather than simulating it.

### 2.7 Rejoining the story

*Rests on:* inference from interruption research and the Nutshell recap pattern (1.7, 1.8). This is the part of the design with the least direct evidence.

- **On the way in:** the ladder header names the event the reader left and the state at that point ("You left at step 3 of 12: the browser has a URL but no address").
- **On the way out:** every rung ends with the same rejoin line, so a reader can leave from any depth. The line restates the new state and names the next event, in the same words the next event's story beat uses.
- **The spine** marks events the reader zoomed into, so the journey map doubles as a record of where they went.

This needs testing with readers (see [understanding-test.md](understanding-test.md)) before it is treated as settled.

### 2.8 Implementation details are pinned and earn their place

*Rests on:* explainer practice (1.8) and the staleness failure of what-happens-when.

Rung 4 contains exactly one detail. That detail must change a behavior the reader can observe; a fact that is merely true does not qualify. It links to code at a commit hash or to a numbered RFC section, quotes at most a few lines, and states when it was checked. Every rung-4 detail is a candidate for an automated staleness check: re-fetch the permalinked file at the current branch head and diff the quoted lines.

## 3. What I could not settle

- **Evidence for rejoining a narrative after a zoom is indirect.** It needs a reader study.
- **Most of the effect sizes come from short lab lessons with students,** not adults reading at their own pace on the web. The direction of a finding is more trustworthy than its size.
- **Some sources were seen only as abstracts or through a research agent's fetch.** [sources.md](sources.md) marks which ones. The Chromium and PostgreSQL code and the `dig` and `psql` runs I checked myself.
- **Chromium has an `OptimisticDnsForTcp` feature, enabled by default** ([features.cc](https://chromium.googlesource.com/chromium/src/+/4d7cb44e0afaacc2d206c01ddb815618aec70275/net/base/features.cc#52)), with a parameter about using stale entries. I did not trace what it does. The DNS sample therefore avoids saying that Chrome never uses an expired entry.
