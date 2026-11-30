# From one analysis to a continuous improvement loop

Every week, find where a specific change would improve outcomes, prove it offline, ship it, and check that it worked.
Examples come from the 90-day analysis in `EDA/output/eda_report.html`.

**Loop:** detect → validate → diagnose → fix → evaluate → ship gradually → measure → keep or roll back.

## 1. Detecting and validating candidates when labels are unreliable

**Principle: labels suggest where to look; system facts and transcripts decide.** In this data 143 of 406 conversations
labelled "resolved by Harmony" (35%) were taken over by IT or reopened. For Concur the label says resolved in 32 of 35,
while 31 of 35 failed.

- **Detect on facts.** Rank intents by takeover and reopen, kept separate because they are nearly independent
  (correlation 0.07). Always drill below sub-category: Concur (89% failure) is invisible inside password reset (26%).
- **Group on text as well as labels.** Cluster the opening message and the operator's fix independently of the label.
  A cluster that disagrees with its label goes to review. "IT keeps applying the same fix" is the strongest signal we found.
- **Version the labels.** Every row carries its enrichment version. A new version first runs in parallel on a fixed
  reference set; trends are not compared across versions until a mapping passes. Our July 11 break renamed most categories.
- **Separate incidents.** A burst of one intent across offices opens an incident: one answer, one parent ticket, and
  exclusion from trends. The July Slack outage produced 70 chats; the agent named it, before IT did, in 11.
- **Validate before anyone works on it.** A candidate needs recurrence across several weeks, a transcript sample that
  confirms the cause, and a check that the "failure" is not the designed process (shared mailbox: 82% takeover, by design). Rank by what one change can fix, not by
  failure count: one Berlin printer (29 failures, one fault) outranks application access (47 failures, 13 apps).

**Trade-offs.** Takeover is reliable but not always bad; reopen is closer to harm but rare and has no recorded reason.
Low thresholds waste reviewer time; high ones miss small, fixable issues such as Concur (35 chats). We would fix reviewer
capacity (say, five candidates a week) and rank by expected preventable failures instead of setting a rate threshold.

## 2. Where LLMs and human review belong

| Step | LLM | Human |
|---|---|---|
| Group conversations, name clusters | does it | audits a sample |
| Read transcripts, propose root cause with quotes | drafts | IT owner confirms or rejects |
| Is the fact true? ("Concur is not on Okta") | never decides | system owner |
| Draft article, flow change, eval set | drafts | knowledge owner edits and approves |
| Grade eval answers | rules first, LLM judge for the rest | audits the judge |
| Ship or roll back | proposes | accountable owner |

- **Use rules where a rule suffices** (was a reset sent? was a ticket opened?). They are cheap and repeatable, but must be
  audited too: our first "closed while pending" rule was right in only 7 of 12 sampled chats, and the finding built on it was dropped.
- **Audit by stratified random sample**, including cases the LLM called fine, with two blind readers on a subset. Reviewing
  only flagged cases measures precision and hides misses.
- **Reviewer decisions become data:** rejected candidates and their reasons suppress repeats and calibrate the next ranking.

**Trade-off.** Review is the bottleneck. Spend it by cost of error: a wrong article makes every future answer worse and
always needs approval; a wrong cluster name costs little.

## 3. Measuring impact, and telling it apart from unrelated change

**Before shipping: an offline gate.** At least 50 phrasings of the issue and 30 near-miss issues whose answers must not
change, three runs each. Ship at recall ≥ 90%, and 48/50 items repeatable (95% CI lower bound 86%). A fix with an action
(Concur reset, printer re-registration) also needs an integration test.

**When shipping: randomise if possible.** Assign by employee, so one person sees one behaviour. Where volume is too low,
roll out by office in stages and compare against unaffected intents over the same weeks (difference-in-differences).

**Pre-register** the primary metric, guardrails, window and stop rule before launch:

- **Primary:** failures per *eligible* conversation, with eligibility decided from the opening message so the fix cannot
  change who is counted.
- **Guardrails:** reopen, thumbs down, neighbouring intents, time to resolution. Fewer takeovers with more reopens is
  deflection, not improvement.
- **Exposure check:** did the agent actually give the new answer? This separates "not used" from "used and did not work".

**What could fool us, and the control:**

| Risk | Control |
|---|---|
| Incident, or an OS release that drives VPN demand | rates rather than counts; incident exclusion; concurrent control |
| Enrichment version change | outcomes from system facts; freeze the eligibility classifier during a test |
| Picking the worst intent, then regression to the mean | holdout; baseline from a period not used for selection |
| Mix or seasonality (Aug 8–16: 25 chats in 9 days, different mix) | compare within intent; show office mix |
| Several fixes at once | stagger launches; one change per intent per window |
| IT changes its own habits (posting after the fix worked) | code takeovers as needed or redundant in a sample |

**Trade-off: power against speed.** Concur has about 12 chats a month. Going from 89% to about 50% is detectable in a couple
of months; a few points never will be. For small intents we rely on the offline gate, exposure and transcript reading,
report the interval, and call the result "consistent with improvement", not proven.

**Closing the loop.** Each intervention ends as *keep*, *revise* or *roll back*, with the observed effect beside the
predicted one. Confirmed failures join the regression set that every later change must pass, and the prediction error
corrects the next ranking. Capturing a reopen reason and IT minutes per ticket comes first: 8 of the 14 Concur chats where
the employee confirmed the fix still reopened, and today nothing records why.
