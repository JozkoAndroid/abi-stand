# Abi-Stand redesign brief (Dec 2026)

For the Claude session that owns the live code (abi-stand.pages.dev, version 16).
Do only what is listed here. Everything else works and stays as it is.

## 0. Hard rules

- Do NOT touch: EduPage login, the sync between devices, stored grades, the user list data, the LunchBell APK file.
- Before any change: back up the current deployed version and all stored data. After deploy: check that grades, exam choices and the user list are still there.
- No AI, no chatbot. All texts are pre-written templates filled with numbers.
- Phone first, then tablet (2 columns), then desktop (3 columns).
- Two phases. **Phase 1 (now):** design and features from this brief, no change to calculations. **Phase 2 (after the teacher meeting):** the owner sends a photo of the answered question sheet (docs/fragen-herr-sauer.pdf). Then move all rules into the one rules file (section 7b), apply the answers, fix calculations where an answer differs, and switch the matching rules from "noch offen" to "bestätigt".

## 0b. Facts the owner has already confirmed

Treat these as settled (status "bestätigt"):

- Halbjahresnote: Klausuren and sonstige Mitarbeit weighted exactly as in EduPage (50/50).
- At most 7 counted half-years under 5 points, none with 0 points.
- A subject counts with 0 half-years or at least 2, never just 1.
- Geschichte: at least 2 half-years.
- Chemie counts exactly like Biologie and Physik. Each student has 2 of the 3.
- Prüfungsfach 1 = Deutsch. Prüfungsfach 2 = Mathe or Englisch.
- Wirtschaft can be an exam subject, but only oral (Fach 4 or 5).
- There is no extra oral exam to improve a written exam.
- Slovak is a separate state Maturita with its own certificate and never appears on the DIA certificate. Open: whether Slovak half-years count among the 36 (question 3).
- Likely, but on the sheet to confirm: every exam counts x4; Prüfungsfächer can be changed until the start of grade 12; the standard grade table (823 = 1,0).

## 1. Design direction

Reference: orbix.studio (feel, not content). Measured from the live site:

- Headings: weight 500, tight letter-spacing (about -0.02em), large. Body text 17-20px, line-height ~1.45, color at 70% opacity instead of grey hex.
- Lots of whitespace, few borders. Cards: white on a very light grey page, radius 16-20px, no or very soft shadow. Pills (radius 999px) for chips and small buttons.
- Floating pill navigation at the bottom on phone (dark, rounded, centered).
- Motion: cards fade up 8px over ~250ms once when they enter. The big grade number may count up once on first load.
- Do NOT copy: Lenis smooth-scroll hijacking and word-by-word text reveals. They look great on a marketing site and get annoying in an app you open every day.
- One color code everywhere: neutral = your numbers, green = fine, amber = getting close, red = broken, grey = rule or info. Each card has one color at most, used for a small marker, not the whole background.
- Alignment: one left edge per screen. Every button, row, link and logo starts on it.

## 2. Settings

Replace the big segmented bars with a grouped list (iOS settings style):

```
Konto
  Oliver ... · 11A                  [Aktualisieren]
  Letzter Abruf 7.12. 18:02
Prüfungen
  Annahme für offene Prüfungen      10 Punkte ›
Darstellung
  Design                            Wie das Gerät ›
  Sprache                           Deutsch ›
Mehr
  App installieren                  ›
  Daten sichern                     ›
  LunchBell für Android (APK, 5 MB) ›
  Nutzerliste                       ›   (admins only)
Abmelden                            (red, last row)
[logo + Abi-Stand, on the same left edge]
```

- Tapping a row with › opens a small sheet with the choices (radio list).
- The exam assumption stays in Settings and stays synced per account. It is also editable per subject on the Prüfung page (section 5).
- Nutzerliste: update the login notice so it says that two people (not "the person") running Abi-Stand see name, exam subjects and forecast.
- Nutzerliste: visible to exactly two accounts, the owner and one second admin (the owner names them in chat). Match by EduPage account ID, never by display name.

## 3. Login

- Eye icon in the password field to show or hide it.
- School is fixed to Deutsche Schule Bratislava. No editable school field.

## 4. Übersicht (adaptive home)

Top stays: grade, points, progress bar, the three tiles. "Noten jetzt abrufen" leaves the page; the date chip in the top right becomes "Stand 7.12. 18:02 · Aktualisieren".

Below: at most 3 cards, picked by fixed rules, in this priority:

1. Warnung (only when a pass condition is close or broken)
2. Ziel (the next grade step)
3. Hebel (where studying pays off most)
4. Neue Note (a grade from the last 7 days and what it did)
5. Alles gut (only when 1 is absent)

### Writing rules for card texts

- A title of 2-3 words, then one or two full, friendly sentences. Max 30 words.
- Speak to the student with "du". Say what it means, then what to do.
- Every number in the text must come from the real calculation. Never promise a result the math does not give.
- No jargon: say "Halbjahre", not "E I"; "Prüfungen", not "E II".

### Templates (fill the braces)

Warnung, under-5 limit:
> **Fast an der Grenze**
> Schon {n} deiner Halbjahre liegen unter 5 Punkten, erlaubt sind höchstens 7. Achte besonders auf {subject}, dort stehst du gerade bei {points}.

Warnung, a condition broken:
> **Hier fehlt noch etwas**
> Im Moment bestehst du die Regel „{rule_plain}" nicht. Mit {fix_plain} wäre sie wieder erfüllt.

Ziel:
> **Dein nächster Schritt**
> Bis zur {next_grade} fehlen dir noch {missing} Punkte. Am meisten bringt dir {subject}: Schaffst du dort im nächsten Halbjahr {target} statt {current} Punkte, holst du {gain} davon.

Ziel, when one step is not enough (gain < missing):
> **Dein nächster Schritt**
> Bis zur {next_grade} fehlen dir noch {missing} Punkte. Das schaffst du nicht mit einem Fach allein, aber {subject_a} und {subject_b} bringen dir zusammen schon {gain}.

Hebel, current half-year:
> **Hier lohnt sich Lernen**
> In {subject} stehst du dieses Halbjahr bei {current}. Das Fach zählt sicher für dein Abitur, also kommt jeder Punkt mehr direkt bei dir an.

Hebel, risk of a weak half-year:
> **Hier lohnt sich Lernen**
> {subject} liegt dieses Halbjahr bei {current} und wäre damit unter 5 Punkten. Mit {needed} Punkten in der nächsten Klausur bist du wieder auf der sicheren Seite.

Neue Note, counts:
> **Neue {points} in {subject}**
> Die Note zählt für dein Abitur und hebt deine Prognose um {delta} Punkte.

Neue Note, does not count:
> **Neue {points} in {subject}**
> Diese Note zählt im Moment nicht mit, weil die App für dich bessere Halbjahre ausgewählt hat. Schaden kann sie also nicht.

Alles gut:
> **Alles im grünen Bereich**
> Du erfüllst alle Bedingungen. Bleibst du in {subject} über {points} Punkten, hältst du deine {grade} sicher.

### How "Hebel" picks the subject

The Abitur exams are more than a year away, so the card is about **now**: the half-year that is running and the next one. No exam advice until the exam period is close (from January of the exam year). Until then, exams never appear in Hebel.

Pick the subject in this order:
1. A subject where the current half-year would end under 5 points (risk for the "max. 7 under 5" rule).
2. A subject that must count all 4 half-years (Deutsch, Mathe, Englisch, the chosen Prüfungsfächer) and is below the student's own average. These cannot be struck out, so they matter most.
3. A subject whose current half-year is just below the cut-off to be counted: a little more lifts it into the 36.
Skip subjects whose current half-year will be struck out anyway.

If the user has not chosen Prüfungsfächer yet, add the line "Wähle deine Prüfungsfächer, dann weiß die App, welche Fächer alle vier Halbjahre zählen müssen." with a small pill button "Prüfungsfächer wählen" that opens the Prüfung tab.

### Bedingungen box

Tapping it opens one row per condition: "Halbjahre unter 5 Punkten · 3 von höchstens 7 · ok". Closest to failing first. Each row links to its place on the Regeln page.

## 4b. Boxes, not loose text (all screens)

- Every content block sits in its own box (card). Loose text on the page is only the page title and at most one intro sentence.
- One idea per box. If a box needs a second paragraph, it is two boxes.
- Boxes keep the tight, polished type from section 1: big tight headings, short muted body text.

## 4c. One subject list for the whole app

Fächer, Was zählt and Prüfung show the same 11 subjects in lists that look different today (different heights, badges in one, plain text in the other). Build one shared list component and use it everywhere:

- Same row height, padding, radius, font size and column header ("Fach") on every page.
- Left side identical everywhere: subject name, then one badge in one style: "Pflicht", "Prüfungsfach 2", "mind. 2", "genau 3", "frei".
- Right side is the only part that changes per page: Fächer = the 4 half-year grades; Was zählt = the 4 half-years counted or struck out + "3/4"; Prüfung = exam slot and points.
- Same legend style at the bottom of each list.
- Number font: turn off the slashed zero. Today "0/4" reads like "Ø/4" and "unter 05" looks odd. Write "unter 5".

## 5. Prüfung

- Remove the repeated "So läuft es ab" links. Under each subject one quiet line: "schriftlich · Mai 2028" (or "mündlich", "Präsentation"). Details live in the Regeln page.
- Replace "10 × 4 = 40 · angenommen" with "10 Punkte (Annahme) · zählt 40 von 60".
- Tap the points to change them for this subject (stepper 0-15). This overrides the default from Settings and is synced.
- Rename "Notan" option to "Pauschal 10 Punkte".

## 6. Fächer and Einbringung

- Rename the tab label "Einbringung" to "Was zählt". Page intro, one sentence: "36 deiner 44 Halbjahre zählen. Die App wählt die besten, die erlaubt sind."
- Tapping a subject on this page opens the same subject view as in Fächer.
- Subject view: four separate boxes instead of running text:
  1. **Halbjahre**: 4 tiles with points, estimates marked.
  2. **Was zählt**: which half-years count or are struck out, each with a short reason ("ersetzt durch eine bessere Note").
  3. **Was brauche ich**: one sentence in the card style from section 4.
  4. **Regeln für dieses Fach**: collapsed by default.

## 7. Regeln

Remove "noch nicht geprüft" checkboxes. No per-rule teacher names.

Page structure:

1. One line at the top: "Stand: Dezember 2026".
2. A simple formula graphic: Halbjahre (bis 600) + Prüfungen (bis 300) = Gesamt (bis 900) → Abiturnote.
3. Five steps as cards, each with:
   - A question as title ("Welche Halbjahre zählen?").
   - One plain answer sentence.
   - A "Bei dir" box with the student's number.
   - A short list instead of the chip cloud: rule · your value · limit · status. Broken or close rules first.
   - "Genauer" to expand the full explanation and an example.
4. Rules not confirmed yet get a small grey tag "noch offen". It disappears once the owner sends the teacher's answers.

## 7b. Regeln as the one place for everything about the DIA

The Regeln page becomes the complete reference for the DIA at this school. Nothing about the Abitur should live anywhere else.

- Keep all rules in one data file (one entry per rule: id, plain sentence, details, status "bestätigt" or "noch offen"). The page, the checks and the Übersicht cards all read from it. When the teacher's answers arrive, only this file changes.
- Add a section "Termine" with only the important dates that are usually NOT in EduPage: choice of Prüfungsfächer, choice of the presentation topic, Vorabitur, Abitur exam period. Dates live in the rules file (the EduPage connection only reads grades, so they are entered there, not fetched).
- The adaptive Übersicht shows a reminder card a few weeks before each of these dates, e.g.:
  > **Bald Prüfungsfächer wählen**
  > Bis zum {date} musst du deine Prüfungsfächer festlegen. Schau vorher, welche Fächer bei dir am besten stehen.
- No reminders for normal Klausuren. Those are in EduPage already.
- Add a search field at the top of Regeln ("Sport", "Ethik", "Vorabitur" jumps to the right rule).
- Order: the 5 steps, then Prüfungen im Detail (written, oral, presentation), then Termine, then Begriffe (Einbringung, E I, E II, Vorabitur, explained in one sentence each).

## 8. Chemie

Students take 2 of Biologie, Chemie, Physik.

- Add Chemie as a science subject (Aufgabenfeld III), same rules as Bio and Physik. Chemie can be Prüfungsfach 3 (like Bio and Physik), but only for students who take Chemie.
- On first login (and under Mehr later): "Welche 2 Naturwissenschaften hast du?" with three chips, exactly two selectable. Pre-fill from the EduPage timetable or subject list, not from grades (a subject can have no grades yet).
- Subjects the student does not take disappear from Fächer, Was zählt and Prüfung. Stored per account and synced.
- Existing users: ask once on next open. Default for existing data: Biologie + Physik.

## 9. Duplicate grade (check, then fix)

Check what happens when a teacher enters a grade that the student had already entered manually.

- Same subject, same value, close date: merge silently, keep the teacher's entry.
- Different value: a small banner, not a blocking pop-up: "Mathe: Lehrer 12, du 11. Welche gilt?" with two buttons.

## 9a. New app icon

New icons are in the repo root of branch claude/nice-edison-od00za: icon-192.png, icon-512.png, icon-512-maskable.png (white background, logo inside the maskable safe zone). Copy them over the live app's icons with the same file names, also use the new logo wherever the app shows its logo, and bump the service worker cache version so installed apps pick them up.

## 9b. Not doing

- No list of upcoming Klausuren and no Klausur reminders (EduPage and Schoolhelp have them).
- No chatbot, no AI texts, no optimistic/pessimistic mode, no forecast for this school year.

## 10. Done when

- Phone 390px, tablet 820px and desktop 1440px screenshots look aligned and calm.
- All existing data still there after deploy.
- Fächer, Was zählt and Prüfung lists are visibly the same component.
- Every card text on Übersicht reads as a normal sentence a student understands on first read.
