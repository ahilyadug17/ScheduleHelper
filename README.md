# CourseCraft

*(working name — change it)*

A schedule-building tool for Cornell students. You pick the classes you're
interested in, tell it when you can't have class, and it builds every schedule
that actually works — ranked by difficulty, workload, peer reviews, and whether
your prelims all land in the same week.

---

## The problem

Choosing classes at Cornell means holding five things in your head at once:

- Which courses fit together without time conflicts
- Which ones are reasonable versus brutal
- What people who took them actually say
- When the prelims are, and whether three of them collide in October
- Whether the whole thing is a schedule you'd want to live in

The Class Roster tells you when classes meet. It doesn't tell you whether the
combination is survivable. Everyone solves this by hand, on paper or in a
spreadsheet, every single semester, badly — and then finds out in week eight
that they have three prelims in four days.

CourseCraft does the combinatorics and the judgment in one place.

---

## What it does

**1. Build a shortlist**
Search the roster by subject, level, or keyword. Add anything interesting to a
shortlist — more courses than you could possibly take. That's the point.

**2. Set your constraints**
The stuff you actually care about:
- No class before 10am
- Nothing on Friday
- Protect Tuesday/Thursday afternoons (club, job, practice)
- Credit range: 12–18
- Must include a specific course

**3. Get every valid schedule**
It generates all non-conflicting combinations from your shortlist that satisfy
your constraints, then ranks them. Not one suggestion — all of them, sorted, so
you can see the tradeoffs instead of guessing.

**4. See what each schedule costs you**
Every generated schedule shows:
- Average difficulty and total workload
- Prelim calendar, with collision weeks flagged in red
- Earliest start time, number of days on campus, longest gap
- Requirements satisfied (distribution codes, etc.)

**5. Difficulty and reviews**
Each course carries a difficulty rating and workload estimate contributed by
students who took it, plus short written reviews. Not a 1-to-5 star average —
the useful fields are *hours per week*, *how much the final is worth*, and
*would you take it again*.

**6. Drag it into your real schedule**
Once you pick one, export it so you can actually enroll — a list of course
numbers and section numbers in the order you need them, ready for the enrollment
window.

---

## Where the data comes from

**Course and schedule data: Cornell's public API.**
Cornell publishes a documented, read-only Class Roster API. It returns scheduled
classes as JSON, including meeting times, descriptions, prerequisites, and
distribution codes, and the schedule data is refreshed daily. Base URL is
`https://classes.cornell.edu/api/2.0/`, and the main endpoint is
`search/classes`, which needs a roster code like `FA25` or `SP26` plus a subject
like `AEM`.

**Important: the docs ask for no more than one request per second.** Respect
that. Pull the roster once, cache it locally, and work from the cache. Don't hit
their server every time someone loads the page — that's both rude and the fastest
way to get blocked.

**Difficulty and reviews: contributed by users.**
This has to be its own data, submitted through the site. Don't scrape existing
review sites — their terms generally prohibit it, and it's the kind of thing that
gets a project shut down rather than praised.

**Prelim dates: contributed by users.**
This is the hard one and worth being honest about up front. Prelim dates aren't
in the roster API — they live in syllabi, and most Cornell syllabi require a
NetID to view, with publicly-visible ones becoming NetID-only once a roster is
archived. So prelim dates have to come from students entering them, which means
this feature is empty until people use it.

---

## Scope: what to build first

The temptation is to build all six features. Don't.

### v1 — the conflict solver
Shortlist in, valid schedules out. Hardcode the course data if you have to.
No reviews, no prelims, no accounts, no database. One page.

This alone is useful enough to use yourself for spring enrollment, and it's the
part that definitely works regardless of whether anyone else ever shows up.

### v2 — real roster data
Wire up the Cornell API so you can search live instead of typing course times by
hand. Cache it.

### v3 — constraints and ranking
Time windows, protected blocks, credit limits. Rank the output.

### v4 — the social layer
Reviews, difficulty ratings, prelim dates. Accounts. A database.

v4 is where this stops being a weekend project. It's also where the real value
is, so the question to answer before starting it is below.

---

## The real risk

**Cold start.** Features 5 and 6 are only good if hundreds of students have
already contributed reviews and prelim dates. On day one, nobody has. An empty
review site looks broken and people don't come back.

Options, none of them free:
- Seed it yourself with the courses you and your friends have taken
- Launch to one audience first — a club, a major, a class year — so the data is
  dense in one place instead of thin everywhere
- Make v1 so useful on its own that people come for the solver and contribute
  reviews as a side effect

The third one is the strategy. It's also the reason to build the solver first.

---

## Tech

Keep it boring.

- **v1:** a single HTML file. Opens in a browser, no server, no install. Data in
  the browser's local storage.
- **v2–v3:** add a small script to pull and cache roster data.
- **v4:** needs a real backend and database. Decide that when you get there, not
  now.

---

## Open questions

- How are difficulty and workload actually measured? "Hours per week" is
  answerable; "hard" isn't.
- Does the ranking need to be one score, or is showing the tradeoffs better?
- How do you handle a course that's great with one professor and miserable with
  another?
- What stops review spam once this is public?
- Does it need to handle labs, discussion sections, and multi-section courses in
  v1, or can that wait? (It probably can't — a lot of Cornell courses have them.)

---

## Refreshing the course data

The page loads `courses.json` at startup. Two steps to update it:

```bash
# 1. download the roster (run this on your own machine, one subject at a time)
cd ~/Downloads && mkdir -p roster && cd roster
for S in AEM ECON MATH STSCI ASIAN; do
  curl -s -o "$S.json" "https://classes.cornell.edu/api/2.0/search/classes.json?roster=SP27&subject=$S"
  sleep 1
done

# 2. convert
python3 -I tools/build_courses.py courses.json ~/Downloads/roster/*.json
```

That's it — no build step for the page. `index.html` is edited directly.

The one-second `sleep` is not optional: Cornell's API docs ask for no more than
one request per second.

**Current data:** spring 2027 (`SP27`), 889 undergraduate courses, 2,289
scheduling options, across AEM, AMST, ANTHR, ARTH, ASIAN, BIOG, BIOMG, CHEM,
COMM, CS, ECON, ENGL, GOVT, HADM, HIST, ILRLE, INFO, MATH, MUSIC, NBA, NS, PHIL,
PHYS, PSYCH, PUBPOL, SOC, SPAN and STSCI.

Mostly-graduate subjects come through thin — NBA yields 3 undergraduate courses —
because graduate courses are filtered out.

Supplying the same subject twice is fine — duplicate course codes are merged,
keeping whichever copy has more scheduling options.

**One consequence of fetching the data rather than embedding it:** a page opened
straight from disk (`file://`) can't read a file sitting next to it in most
browsers, so course search needs the hosted version. The page says so plainly
when the fetch fails, and manual course entry still works. Serve it locally with
`python3 -m http.server` from this folder if you want search to work offline.

### How a course is modeled

A Cornell course is not one section. It's an enrollment group that requires one
section of each required component — usually a lecture plus a discussion,
sometimes a lab as well. Taking the course means attending all of them.

So the converter doesn't emit sections. It emits **options**: every combination
of one section per required component, within a single enrollment group, that
doesn't collide with itself. The solver treats an option as atomic — pick it and
you've committed to every meeting in it.

That makes a real difference. 232 of the 889 courses need more than one meeting.
MATH 1110 has 24 options, not 8 sections. And ECON 3030's lecture is Tuesday /
Thursday while every one of its discussion sections is Friday-only — so for
anyone wanting Fridays free, that course does not fit, which a lecture-only model
would get wrong.

**Known gaps in the converter:**

- Courses with no published meeting time — independent study, research credit —
  are dropped. 128 of them in the current pull.
- 31 courses have a required component with no published time. The course is still
  offered, with the components that do have times, and flagged in the shortlist
  so you know something isn't being scheduled.
- Options are capped at 60 per course, which only bites on courses with many
  lecture × discussion combinations (MATH 1920 and several PHYS courses hit it).
- The solver stops after 20,000 valid schedules. That cap truncates in
  enumeration order rather than by score, so a tight one silently hides better
  schedules — at 400 the top-ranked result on a heavy shortlist scored 32 where
  uncapped it scored 38. 20,000 takes about 140ms and the UI says when it's hit.
- Graduate courses are filtered out.

## Status

v3 built and deployed.

- Course search over real roster data, with credits, instructor, section
  numbers and open/closed status
- Conflict solver over lecture + discussion + lab combinations, respecting time
  window, free days, credit range and pinned courses
- Ranking by late starts, compact days, fewest days on campus, or workload
- Prelim collision detection, flagging 3+ prelims in one week
- Weekly grid on desktop, day-by-day list on mobile
- Everything persists in the browser

**Next:** the social layer — contributed difficulty ratings and prelim dates. The
cold-start problem above is still unsolved, and it's the thing to think about
before building that.
