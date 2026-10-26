# PrintAble build checklist

Source of truth: `PrintAble_Claude_Code_Plan_Simple (1).docx`. Phases follow section 5 of the plan.

## Status

- [x] **Step 1: Inspect and prepare**
  - [x] Inspected `C:\FitPrint`: it held only the plan document. No existing code, tests or CAD templates. It was not a git repository, so one was initialized (nothing committed).
  - [x] Python 3.12.10 on the machine (plan needs 3.11+). Node is not installed (not needed: the frontend is plain HTML/CSS/JS).
  - [x] `requirements.txt` and `requirements-dev.txt`, installed into `.venv`.
  - [x] `.env.example` (no real values) and `.gitignore`.
  - [x] This checklist.
- [x] **Step 2: Specs** — `cad/specs.py`: 5 devices, every parameter with label, unit, range, default, step, help, guide link, fit-critical flag and fix hint. `validate_specs()` plus tests for duplicate IDs, bad bounds, defaults outside bounds, non-finite bounds, bad choices.
- [x] **Step 3: CAD templates** — `cad/templates.py`: `key_turner`, `utensil_handle`, `pen_grip`, `jar_opener`, `universal_grip` in build123d. Every choice variant builds a valid solid resting on Z = 0; each default exports a nonempty STL.
- [x] **Step 4: Validation and tests** — `cad/validate.py`: normalization (fit-critical values fail, comfort values are clamped and reported), checks for shape, wall strength, fit clearance, build plate (200 mm), device notes, template adjustments and export. Failed checks block the STL.
- [x] **Step 5: Preset library** — `cad/library.py`: 10 presets (two per tool), all marked unverified, all run through `generate_design`.
- [ ] Step 6: AI interpretation (`cad/interpret.py`) — not started (user asked to leave the AI part). `POST /api/interpret` answers 503 "not connected yet".
- [x] **Step 7: FastAPI** — `server/main.py`: `GET /api/devices`, `GET /api/library`, `POST /api/generate`, `POST /api/suggest` (rule-based profile suggestions, beyond the plan), `POST /api/interpret` (503 for now). Static site mounted last so it never shadows the API.
- [x] **Step 8: Frontend and style system** — all pages, tokens, dark mode, accessibility.
- [x] **Step 9: Wizard and 3D viewer** — fields generated from `GET /api/devices` (slider + number box, mm/in switch, inline range errors), `web/viewer.js` (Three.js 0.160: build plate with 10/50 mm grid, teal model, mm dimension labels, drag/scroll plus Turn/Zoom/Reset buttons, fade on regeneration that respects reduced motion), live regeneration from the Adjust panel, checks panel, working download.
- [~] **Step 10: Library and guides** — Library done (cards, rendered thumbnails, Customize prefills the wizard via `?preset=`, download). Guide pages still hold "Will cover…" placeholders; each form field's help text explains what to measure.
- [ ] Step 11: Safety, accessibility and disclosure (final pass) — disclosure and credits updated for the new code; full pass still to do.
- [~] **Step 12: README and startup** — `README.md` and `run.ps1` added.
- [ ] Step 13: QA and handoff

Test results (2026-10-25): `.venv\Scripts\python -m pytest` → **82 passed**. Browser checks done: all five tools render in the viewer, failing/attention checks show and block correctly, inch switch, profile suggestions (only grip, hand and checkbox answers sent), preset customize, Library thumbnails, download blob, no horizontal overflow at 390 px on any page, no console errors.

## Template research

Starting values and why. All are starting points; none has been fit-tested.

- **Grip and handle thickness (utensil handle, universal grip):** in a study of 35 people with rheumatoid arthritis using built-up spoons (standard, 25.4 mm, 38.1 mm), finger flexion fell as diameter rose and 29 of 35 chose the 38.1 mm handle ([AJOT abstract](https://sage.cnpereading.com/doi/10.5014/ajot.2020.74S1-PO2714)). In healthy adults, 30–40 mm handles were rated most comfortable, with comfort peaking near 19.7% of hand length, about 35 mm ([NIOSH](https://stacks.cdc.gov/view/cdc/197408), [NIOSH](https://stacks.cdc.gov/view/cdc/196025)). Defaults: 35 mm; profile suggestions 38 mm (reduced grip) and 42 mm (very limited, beyond the tested range, said so in the reason).
- **Pen grip:** an EMG study found 11 mm pens rated easiest to grip among 8–13.8 mm ([Hiroshima](https://ir.lib.hiroshima-u.ac.jp/00025631?locale=ja)); a writing-implement patent reports 18–20 mm enlarged grip sections as least fatiguing ([USPTO](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6848851)). Default 22 mm (plan placeholder), large preset 30 mm.
- **Jar lids:** standard twist-top sizes 38, 48, 53, 58, 63, 70, 82 mm ([supplier chart](https://www.ozfarmer.com/58mm-twist-top-lids)). Default 70 mm with a ±3 mm tapered fit. Longer levers need less force (lever arm); a 200 mm build plate caps the handle.
- **Key turner:** a commercial key turner measures about 4 × 5 in (102 × 127 mm) ([Maddak](https://markdown.wellbefore.com/products/maddak-key-turner-1-4-x-4-x-5-inch)). Default lever width 90 mm; key head 28 × 24 × 2.3 mm (plan placeholder).
- **Printing:** sliding fits commonly use 0.2–0.3 mm clearance; 1.6 mm walls are a common default, 2.4–3.2 mm for load-bearing parts ([PrintPal](https://printpal.io/docs/3d-printing-design-guide), [UConn](https://pocc.techpark.uconn.edu/wp-content/uploads/sites/2880/2020/10/3D-Printer-FDM-Printers-FDM-3D-Printing-Guidelines.pdf)). Checks: wall under 1.2 mm fails, under 2.0 mm needs attention; clearance under 0.2 or over 0.6 mm needs attention.

## Template design notes

- **Key turner:** a flat paddle in the plane of the key head. The pocket opens at the bottom edge where the blade comes out; optional M3 screw hole 6 mm below the top of the head goes through the key's ring hole. Prints flat.
- **Utensil handle:** round or oval (3:4) grip with a rectangular hole through it. Prints upright.
- **Pen grip:** round or three-sided (grip size = across the flats) with a round hole. Prints upright.
- **Jar opener:** a capped ring whose inside tapers from lid + fit (mouth) to lid − fit (plate) with ~6 mm-pitch grip ridges, on a round-ended lever. Printed cap-down. Handedness puts a thumb-rest scoop on the near side of the handle for that hand (lids open the same way for both hands, so this is the meaningful difference).
- **Universal grip:** round, oval or contoured (narrows to 86% in the middle) handle. Straight = hole all the way through; angled = 45° boss with a socket of the chosen depth; sideways = hole across the top.
- Rounding that doesn't fit is reduced and reported as an "Adjusted" check, never silently.

## Changes the user asked for beyond the plan

### Five tools instead of three (user decision, 2026-10-25)

The plan's three devices stay, and two are added. Later steps (specs, CAD templates, validation, presets, AI prompt, guides) must cover all five.

| ID | Tool | Problem it solves | Customization options |
| --- | --- | --- | --- |
| `key_turner` | Key turner | Turning keys with weak grip | Key-head width/thickness, clearance, lever length, body dimensions, wall thickness |
| `utensil_handle` | Utensil handle | Holding forks and spoons | Utensil width/thickness, outer grip size, length, clearance, wall thickness |
| `pen_grip` | Pen grip | Holding pens and pencils | Pen diameter, outer grip size, length, clearance, wall thickness |
| `jar_opener` | Jar and bottle opener | Twisting jar lids and bottle caps with arthritis, weak grip or limited hand mobility | Lid or cap diameter, grip size, handle length, left- or right-handed use |
| `universal_grip` | Universal adaptive grip | Holding thin objects (toothbrushes, pens, paintbrushes, utensils) with limited finger mobility, grip or coordination | Tool diameter, handle thickness, grip length, ergonomic shape, attachment orientation |

With five tools, "two presets per device" means ten presets, or the plan's fallback of one per device.

### Settings and profile

- A Settings tab (top right of every page) replaces the header dark-mode button. It holds the color mode (match device, light, dark) and the user's profile.
- Profile fields, all optional: conditions, medical history, hard everyday tasks, dominant hand, grip strength, what affects holding things (checkboxes), other notes, and "Let the AI read my profile" (on by default).
- The profile is stored only in the browser (`localStorage` key `printable-profile`), never on the server. This follows the plan's rule to store personal data only when necessary and disclosed. The Settings and About pages say where it's kept and that the AI sends it to Anthropic.
- **Step 6 must:** send `{ description, profile }` to `POST /api/interpret` when the user allowed it (`profileForAI()` in `app.js`), validate the profile server-side as untrusted input, never log or store it, and use it only to choose a tool and sizes (for example, dominant hand for the jar opener), never to give medical advice.

### AI helper tab

- `web/helper.html`, linked as "AI helper" in the main nav and footer: a chat where the user describes difficulties and the AI suggests a tool, or tools that work together, and helps set them up.
- Until the AI is connected it replies with a "not connected yet" message and links to all five tools. It never fakes an answer.
- **Steps 6 and 7 must add** `POST /api/chat`, a fifth route beyond the plan's four. It takes `{ messages, profile }` (profile only when allowed, via `profileForAI()`), with the system prompt built from `specs.py`. Replies should be able to link to `design.html?device=<id>` with suggested values. Same rules as interpretation: validate input, never log or store the profile, no medical advice, handle timeouts and provider errors.

### Voice typing

- Every text box (`textarea`, and future `input.input[type="text"]`) gets a "Voice" button with a microphone icon (it switches to "Stop" with a stop icon while listening) from `app.js`, using the browser's Web Speech API. No library or server code.
- Works in Chrome, Edge and Safari. Firefox has no speech recognition, so no button appears there.
- In Chrome and Edge, audio goes to Google's or Microsoft's speech servers. This is disclosed on the Settings and About pages. PrintAble never receives the recording.
- Text boxes added after page load need `initVoiceTyping(field)` called on them. (The generated measurement fields are number boxes with sliders, so they don't get a Voice button.)
- Tested with a stand-in recognizer (live words, stop, append, capitalization, blocked-microphone message). Not yet tested with a real microphone.

### Credits

- Credits are small text (16px) at the bottom of every page, the only text below the 20px minimum. The full credit is in the About page footer.

## Assumptions

- Device IDs are `key_turner`, `utensil_handle`, `pen_grip`, `jar_opener` and `universal_grip`. Step 2 must use the same IDs, or `app.js` and the `?device=` links need updating.
- Guide anchors are fixed now so specs can link to them: `guides.html#measure-<tool>` and `#use-<tool>` for each tool (`key-turner`, `utensil-handle`, `pen-grip`, `jar-opener`, `universal-grip`), plus `#print`.
- The plan gives no color for the `failed` check status. A red token (`#B3261E` light, `#F28B82` dark) was added, paired with the mark ✕ and the word "Failed", like every other status.
- Dark mode values are new tokens derived from the plan palette. Every text pair was measured at WCAG AA or better in both themes.
- All text, including labels and captions, is 20px or larger. The type scale is one step above the plan's 18/22/28/36/48 at the user's request: 20/24/30/40/52 px.
- Light mode uses a warm cream plate (`#F6F0E3`, surface `#FFFBF2`, grid `#E2D8C6`) instead of the plan's cool grey, at the user's request. Ink and teal are unchanged; green (`#2A7449`) and amber (`#A84D08`) are deepened slightly to stay at WCAG AA on cream. Dark mode is unchanged.
- Dark mode follows the system setting unless the user picks light or dark in Settings (remembered in `localStorage` when the browser allows).
