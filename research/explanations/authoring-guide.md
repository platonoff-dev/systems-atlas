# Authoring guide: explaining one event

Short rules for writing a Systems Atlas event. The reasons, and the evidence behind them, are in [study.md](study.md). The worked sample is [examples/dns-lookup.md](examples/dns-lookup.md).

## The shape

```
Step N · <what happens, as a verb phrase>
  Story beat (2–4 sentences, no new terms, ends on the problem the next step solves)
  Ask: <question in the reader's voice> · <question> · <question>

  <Question>
    You left the story at step N: <state so far>.
    1 · How it works        parts (name + what it does), then the causal chain, one figure
    2 · When it doesn't     counterexample · one misconception · predict, then check
    3 · In real software    components in a named real system · how to watch it
    4 · In the source       one detail, pinned permalink, what it changes
    ↩ Back to the journey   new state + "Next, step N+1: …"
```

## Rules

**Story beat**
1. Describe what happens and why it matters. Introduce no technical term.
2. End on the gap the next event fills ("…it needs the number that belongs to that name").

**Questions**
3. Write questions as a curious reader would ask them, not as section titles ("How does the browser know where to send this?", not "DNS resolution").
4. Each question opens its own ladder. Write one question at a time. An event can ship with only one.

**Rung 1: how it works**
5. List the parts first, each as its name plus what it does. Then write the chain, using only those names.
6. Write the chain as causes. Read it with every "and then" replaced by "so" or "because"; if it stops making sense, it's a list, not an explanation.
7. Introduce at most three new terms per rung. Define each in plain words in the sentence where it first appears, and keep the real term so readers can search for it.
8. Leave out numbers, byte layouts and config values. They belong on rung 2 and below.
9. Use one figure. Its caption starts with what it shows and then says what to notice ("Notice that only the last server knows the answer.").
10. If you use an analogy, say where it breaks down in the next sentence.
11. Flag every simplification you will correct later ("Roughly. Section 4 shows that Chrome bends this rule.").

**Rung 2: when it doesn't happen that way**
12. Give one counterexample: a common case where the expensive or expected step is skipped (a warm cache, a read-only transaction).
13. Give at most one misconception, written as the belief in the reader's words, why it's plausible, why it's wrong, and what actually happens. Use only misconceptions that a source names or that came up in reader testing.
14. Ask for a prediction before showing the result. Make it multiple choice with plausible wrong options, then show real output (with its date and machine) and explain the right option. Add the caveats that would make a reader's run look different.

**Rung 3: in real software**
15. Name one real system (Chrome on Linux, PostgreSQL 17) and map the parts from rung 1 onto its components. Use the code's own names for classes and functions.
16. Give at least one way to watch it happen on the reader's own machine, and say what output to look for.

**Rung 4: in the source**
17. Show exactly one detail. It must change something the reader could observe, ideally correcting a simplification flagged on rung 1.
18. Link it to a commit hash or a numbered RFC section, quote at most about ten lines, and give the date checked.
19. Say what you did not verify.

**Rejoin**
20. Put the rejoin line under every rung, not only the last. It restates the new state and names the next event in the words the next story beat begins with.

**Interactivity**
21. Build a manipulable only when all four hold: the lesson is how an output changes with an input; that output is normally invisible; the reader predicts first; and there is one control with a "notice" cue.
22. Prefer a real command that shows the relationship to a widget that simulates it. Fixed sequences get stepped static figures, not animation.

## Before you publish

- [ ] The story beat reads on its own, with no ladder opened.
- [ ] Every term on rung 1 is in the parts list.
- [ ] The chain passes the "so/because" test.
- [ ] The misconception is sourced, or was seen in testing.
- [ ] The prediction was actually run and the output pasted, with date and environment.
- [ ] The rung-4 link is pinned, and the quoted lines match the linked file.
- [ ] The rejoin line matches the next event's opening.
- [ ] Three readers who don't know the topic have taken the [understanding check](understanding-test.md), and you've fixed what they got wrong.
