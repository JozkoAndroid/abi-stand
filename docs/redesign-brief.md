# Abi-Stand redesign brief (Dec 2026)

For the Claude session that owns the live code (abi-stand.pages.dev, version 16).
Do only what is listed here. Everything else works and stays as it is.

## 0. Hard rules

- Do NOT touch: EduPage login, the sync between devices, stored grades, the user list data, the LunchBell APK file.
- Before any change: back up the current deployed version and all stored data. After deploy: check that grades, exam choices and the user list are still there.
- No AI, no chatbot. All texts are pre-written templates filled with numbers.
- Phone first, then tablet (2 columns), then desktop (3 columns).
- Rules still open: the owner sends the teacher's answers later. Do not change calculations now, only presentation.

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

Hebel, exam subjects chosen:
> **Hier lohnt sich Lernen**
> Deine Abiturprüfungen zählen vierfach. Ein Punkt mehr in der Abiturprüfung in {subject} bringt dir 4 Punkte, ein Punkt mehr in einem Halbjahr nur gut einen.

Hebel, half-years:
> **Hier lohnt sich Lernen**
> {subject} zählt in allen vier Halbjahren für dein Abitur, und dort liegst du mit {avg} unter deinem Schnitt. Jeder Punkt mehr kommt direkt bei dir an.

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

Score each subject = how much the total grows per extra point (half-year counted: 10/9 ≈ 1.1; exam: 4) times how much room there is (15 minus current value). Prefer future half-years and open exams. Only subjects that actually count right now.

"Exams" here always means the 5 DIA Abitur exams (Prüfungsfächer 1-5), never the Slovak Maturita and never normal Klausuren.

If the user has not chosen exam subjects yet: ignore exams in this card (do not guess) and add the line "Wähle deine Prüfungsfächer, dann werden die Tipps genauer." with a small pill button "Prüfungsfächer wählen" that opens the Prüfung tab.

### Bedingungen box

Tapping it opens one row per condition: "Halbjahre unter 5 Punkten · 3 von höchstens 7 · ok". Closest to failing first. Each row links to its place on the Regeln page.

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

## 8. Chemie

Students take 2 of Biologie, Chemie, Physik.

- Add Chemie as a science subject (Aufgabenfeld III), same rules as Bio and Physik.
- On first login (and under Mehr later): "Welche 2 Naturwissenschaften hast du?" with three chips, exactly two selectable. Pre-fill from the EduPage timetable or subject list, not from grades (a subject can have no grades yet).
- Subjects the student does not take disappear from Fächer, Was zählt and Prüfung. Stored per account and synced.
- Existing users: ask once on next open. Default for existing data: Biologie + Physik.

## 9. Duplicate grade (check, then fix)

Check what happens when a teacher enters a grade that the student had already entered manually.

- Same subject, same value, close date: merge silently, keep the teacher's entry.
- Different value: a small banner, not a blocking pop-up: "Mathe: Lehrer 12, du 11. Welche gilt?" with two buttons.

## 10. Done when

- Phone 390px, tablet 820px and desktop 1440px screenshots look aligned and calm.
- All existing data still there after deploy.
- Every card text on Übersicht reads as a normal sentence a student understands on first read.
