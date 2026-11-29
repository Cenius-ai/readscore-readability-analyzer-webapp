# Using Readscore

Sign in at `/login` with the demo account (`cenius@cenius.ai` / `cenius`) and
you land on the workspace: three tabs - **Analyze**, **Results**, **History**.

## Analyze

1. Paste English prose into the box, or press one of the three sample chips
   (*Privacy policy*, *Release notes*, *Lesson plan*).
2. The counter under the box tracks words and characters and tells you when the
   text is ready. The minimum is 40 words; the maximum is 20,000 characters.
3. Press **Analyze text**. The button reads *Analyzing...* while the run is in
   flight, the analysis is saved, and the Results tab opens.

Invalid input never saves anything: too little text reports how many more words
are needed, and an over-long paste reports how many characters over the limit
it is.

## Results

- **Four score cards.** Flesch Reading Ease with a plain-English label,
  Flesch-Kincaid Grade, Gunning Fog and SMOG with a "who can read this" line.
  A metric that cannot be computed for a very short document says *Not enough
  text* instead of showing a misleading zero.
- **Stat strip.** Words, sentences, average words per sentence and how many
  sentences are difficult or very difficult.
- **Sentence difficulty.** The document re-rendered sentence by sentence in four
  bands, each with a left rule and tint. Hover a sentence to see its grade and
  word count; the grades are also printed at the end of each line. *Only
  difficult sentences* narrows the list to the two hardest bands.
- **Grade-level charts.** The left chart puts all four metrics on one grade
  axis (Flesch ease is inverted, so its bar shows the grade equivalent of that
  ease score); the right chart counts sentences per difficulty band.
- **Long-sentence suggestions.** Sentences above the threshold, longest first,
  each with word count, grade and a concrete instruction such as *Cut at "and":
  end the sentence after "... a week" and start a new one at "the rollback
  plan..."*. The slider re-filters instantly; a tight document reports *No long
  sentences - nice and tight*.

## History

Every analysis is saved for your account. The table lists title, word count,
Flesch Reading Ease and when it was scored, newest first.

- Select a row, then **Open selected** to restore that analysis's scores,
  highlighting, charts and suggestions without re-running anything.
- **Delete selected** asks for confirmation, removes the row, and it stays gone
  after a reload.

## API

Everything the UI does is available over HTTP (see the README for the endpoint
table). A short session:

```bash
# 1. sign in and keep the cookie
curl -s -c jar -X POST http://localhost:7860/api/auth/login \
     -H 'Content-Type: application/json' \
     -d '{"username":"cenius@cenius.ai","password":"cenius"}'

# 2. score a document
curl -s -b jar -X POST http://localhost:7860/api/analyses \
     -H 'Content-Type: application/json' \
     -d '{"text":"The kettle boils water in about four minutes. Our team meets on Tuesday morning to review the release notes and decide what ships next. Nobody expected the migration to take this long, but the schema changed twice and every change needed a backfill that ran overnight."}' \
  | python3 -m json.tool | head -20

# 3. list what you have saved
curl -s -b jar http://localhost:7860/api/analyses | python3 -m json.tool

# 4. open one analysis and delete it
curl -s -b jar http://localhost:7860/api/analyses/1 | python3 -m json.tool
curl -s -b jar -X DELETE http://localhost:7860/api/analyses/1
```

Analysis ids are scoped to their owner: another account asking for the same id
receives `404`, exactly as if the record did not exist.
