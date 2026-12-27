# Explanations research

How should Systems Atlas explain each event so that a newcomer can follow the story and an engineer can dig down to the implementation?

**Recommendation.** Every event is a short story beat on the journey, followed by reader questions. Each question opens the same five rungs:

1. How it works
2. When it doesn't happen that way: a counterexample, one misconception, and a prediction to test
3. In real software
4. In the source: one pinned detail

Every rung ends with a rejoin line back to the story.

| File | What it is |
|---|---|
| [study.md](study.md) | The study. The recommendation comes first, then research findings and design judgment in separate sections. |
| [examples/dns-lookup.md](examples/dns-lookup.md) | Publishable sample: the Enter key, then "How does the browser know where to send this?", down to Chrome's 60-second DNS TTL |
| [examples/db-commit-check.md](examples/db-commit-check.md) | The same method applied to "You run COMMIT" in PostgreSQL, with a prediction that was actually run |
| [authoring-guide.md](authoring-guide.md) | The shape of an event, 22 rules, and a pre-publish checklist |
| [understanding-test.md](understanding-test.md) | An in-product reader check (two-tier transfer items) and an authoring test with real readers |
| [sources.md](sources.md) | Every source, and how much of each was checked |
