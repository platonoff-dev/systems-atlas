# Testing whether an explanation worked

There are two tests. A **reader check** sits inside the product and tells each reader whether they've got it. An **authoring test** is run with real people before an event ships and tells the author whether the writing works. Both test *transfer*: using the mechanism on a case the text didn't spell out. Recall of the text's own sentences is not what they measure. The evidence is in [study.md §1.5](study.md#15-prediction-retrieval-and-testing).

## 1. Reader check (in the product)

At the end of a ladder, offer two or three items. Each item follows the same rules:

- **The case is new:** a change of condition the text did not walk through.
- **It has two tiers:** first "what happens?", then "why?" The reason tier catches readers who guess the right answer for the wrong reason ([Treagust's two-tier format](https://www.dcu.ie/sites/default/files/smec/pdfs/P3%20SMEC%202008%20Treagust.pdf)).
- **Each wrong option is a known misconception or a skipped step.** A wrong answer then tells the reader, and the author, *what* went wrong ([Hestenes et al. 1992](https://davidhestenes.net/modeling/R&E/FCI.PDF)).
- **Feedback for a wrong option points to the rung that covers it.** It does not just reveal the right answer.

### Sample items for "How does the browser know where to send this?"

**Item 1: the cold-cache walk, in a new case**

You type `docs.python.org`. Nothing anywhere has a cached copy. Which server gives the resolver the address?

- a) A root server
- b) A `.org` server
- c) A name server responsible for `python.org` ✔
- d) Your internet provider's resolver

Why?

- i) Root servers hold every name
- ii) Each server only knows whom to ask for the next part of the name, until one is responsible for the name itself ✔
- iii) The resolver already knows all addresses

*Diagnoses:* (a) or (i) means the reader thinks one server holds everything. (d) or (iii) means the reader has merged the resolver with the authoritative server. Either way, point back to rung 1, the parts list.

**Item 2: the warm cache, under changed timing**

A site's record has a TTL of 300 seconds. You visit it, then a minute later your friend on the same home network visits it for the first time on a different laptop. Their browser cache is empty. Who answers?

- a) The site's own name servers, because your friend's laptop has never asked
- b) Most likely the shared recursive resolver, from its cache ✔
- c) Your laptop

Why?

- i) Caches are per person
- ii) The resolver kept the answer it fetched for you, for up to 300 seconds ✔
- iii) Answers propagate between computers on the same network

*Diagnoses:* (iii) is the propagation misconception, so point back to rung 2. (c) means the reader has confused a cache on someone else's machine with a shared cache.

**Item 3: the source detail (engineer track)**

You lower a record's TTL to 5 seconds and switch the address. `dig` shows the new address within 10 seconds. Chrome, which loaded the site 20 seconds ago, still connects to the old one. How long could that last, at most, from Chrome's own cache?

- a) 5 seconds
- b) About 40 more seconds ✔
- c) Until Chrome restarts

Why? (free text, compared against: "Chrome keeps successful answers for at least 60 seconds, so its copy from 20 seconds ago is good for about 40 more.")

### A routing check (optional)

Before rung 1, a single "first step" question can suggest a starting rung: "Your browser has never visited this site. What is the first thing it asks for?" A reader who answers with the resolver/referral idea gets a "skip to rung 3" suggestion. Kalyuga found first-step answers correlated with full tests at up to .92 ([Kalyuga 2007](https://www.uky.edu/~gmswan3/EDC608/Kalyuga2007_Article_ExpertiseReversalEffectAndItsI.pdf)). Make it a suggestion, never a gate.

## 2. Authoring test (before an event ships)

Run it with **three to five people who don't know the topic**, plus **one or two engineers** for rungs 3 and 4. Each session takes about 20 minutes per question.

1. **Prior.** Ask: "How do you think the browser finds where to send the request?" Note their words. These are your real misconceptions; add any new one to rung 2.
2. **Read the story beat only.** Ask: "What problem does the browser have now?" *Pass:* they can name the gap, without jargon.
3. **Read rung 1.** Ask them to explain it back in their own words, with the figure hidden. *Pass:* they give the chain as causes, in the right order, using at least the resolver and referral ideas. If they list the parts but can't say why each step follows from the last, rung 1 is a tour, not a chain.
4. **The prediction on rung 2.** Ask for their choice before they read on, and have them run the command if they can. *Pass:* after reading, they can say why the right option is right. Watch for anyone who skipped the prediction; the prompt may be too easy to scroll past.
5. **The reader check.** Give items 1 and 2 without the text open. *Pass:* both tiers correct on the first try for most readers.
6. **Rejoin.** Ask: "Where are we in the journey, and what happens next?" *Pass:* they give the state ("the browser has an address") and the next event without scrolling up. This is the step with the least prior evidence, so record what readers actually do.
7. **Engineers only.** They read rungs 3 and 4 and are asked: "What would you check next, and is anything here wrong or out of date?" *Pass:* no factual corrections, and they can name a next thing to check.

**Revision rule.** If two or more readers fail the same step, rewrite that rung, not the check. If one reader fails, note it and keep watching.

**Keeping it true.** Each rung-4 permalink has a recheck date. When it comes up, fetch the same file at the current branch head and compare the quoted lines. Rerun every command and replace its pasted output.
