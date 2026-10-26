# PrintAble: project handoff

Everything we've built so far, why it's built that way, how to run it, and what's left. Read this first; `README.md` (setup) and `CHECKLIST.md` (detailed status, research sources) go deeper.

*Last updated: 25 October 2026.*

---

## 1. What PrintAble is

> PrintAble turns a description of a daily struggle into a custom, 3D-printable assistive tool sized to the person who needs it.

A person picks a tool (or describes what's hard), enters measurements of their own object (their key, fork, pen, jar lid…), sees the tool in 3D on a printer build plate, reads automatic fit and printability checks, and downloads an STL file to print at home, school or a library.

**It is not a medical device** and doesn't replace an occupational therapist. That line appears on every page and must stay.

**Audience:** people with arthritis, stroke effects, injury, tremor or weaker grip; caregivers and family; occupational therapists; libraries and makerspaces.

**Source of truth:** `PrintAble_Claude_Code_Plan_Simple (1).docx` in this folder. It sets the build steps, tech stack, design rules and safety rules. Where we changed something from the plan, it's listed in section 7 below.

---

## 2. Current status at a glance

| Area | Status |
| --- | --- |
| Five tool templates (3D models) | ✅ Working |
| Measurement specs (single source of truth) | ✅ Working |
| Fit and printability checks | ✅ Working |
| 10 presets (Library) | ✅ Working, sizes unverified |
| Python server / API | ✅ Working |
| Website: all 7 pages | ✅ Working |
| Design wizard + 3D viewer + download | ✅ Working |
| Settings: dark mode + browser-only profile | ✅ Working |
| Profile-based size suggestions (rules, no AI) | ✅ Working |
| Voice typing on text boxes | ✅ Built, not yet tried with a real microphone |
| Automated tests | ✅ 82 passing |
| AI: "describe your difficulty" | ❌ Not built (shows "not connected yet") |
| AI helper chat | ❌ Page built, AI not connected |
| Guide pages (how to measure / print / use) | 🟡 Outlines only |
| Final accessibility + safety review | 🟡 Partly done |
| Real-world testing (printing actual tools) | ❌ Not done |

---

## 3. How to run it

Needs Windows PowerShell, **Python 3.11+** (we used 3.12) and internet (the font and the 3D library load from the web).

**First time on a new computer:**

```powershell
cd C:\FitPrint            # or wherever the folder is
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
```

(`build123d` is large, so the install can take a few minutes.)

**Start the app:**

```powershell
.\run.ps1
```

Then open **http://127.0.0.1:8765**. Keep the PowerShell window open; Ctrl+C stops it.

> **Important:** the server must be restarted after any change to Python files (`cad/`, `server/`). Changes to `web/` files only need a browser refresh (Ctrl+F5).

**Run the tests:**

```powershell
.\.venv\Scripts\python -m pytest
```

Expected result: `82 passed` (takes about 30 seconds).

**Sharing the folder:** don't copy `.venv` (it's big and machine-specific; recreate it with the commands above). There is a git repository but **nothing has been committed yet**. If you use GitHub, make a first commit and push; `.gitignore` already excludes `.venv`, `.env` and generated STL files.

---

## 4. How it's built

**Stack (set by the plan):** Python backend (FastAPI, Pydantic, build123d for CAD), plain HTML/CSS/JavaScript frontend (no framework), Three.js for the 3D viewer.

```
C:\FitPrint
├── cad/                 Python: the design engine
│   ├── specs.py         every tool and every measurement (ranges, defaults, help text)
│   ├── templates.py     the 3D geometry for each tool (build123d)
│   ├── validate.py      checks input, builds the model, runs checks, exports STL
│   ├── library.py       the 10 presets
│   └── suggest.py       profile → comfort-size suggestions (fixed rules, no AI)
├── server/main.py       FastAPI: the API routes + serves the website
├── web/                 the website
│   ├── index.html       Home
│   ├── design.html      Design wizard (4 steps)
│   ├── library.html     Presets
│   ├── helper.html      AI helper chat (AI not connected yet)
│   ├── guides.html      Guides (outlines)
│   ├── about.html       About & safety, privacy, credits
│   ├── settings.html    Color mode + profile
│   ├── styles.css       all styling and design tokens
│   ├── app.js           all page behavior
│   └── viewer.js        Three.js 3D build-plate viewer
├── tests/               82 pytest tests
├── README.md            setup and architecture
├── CHECKLIST.md         detailed status, research sources, design notes
├── HANDOFF.md           this file
├── run.ps1              starts the server
├── requirements*.txt    Python dependencies
└── .env.example         template for the API key (copy to .env)
```

### The key idea: one source of truth

`cad/specs.py` defines every measurement once. From it come the form fields, sliders, min/max limits, error messages ("Key head width must be between 15 and 40 mm. Measure the widest part of the key."), presets and profile suggestions. **To add or change a measurement, change `specs.py`, never the HTML or JavaScript.**

### How a design gets made

1. The browser sends the tool ID and sizes (in mm) to `POST /api/generate`.
2. `validate.py` checks every value:
   - **Fit-critical** values (measurements of the person's object, plus clearance) that are wrong or missing → **fail**. They are never changed automatically.
   - **Comfort** values out of range → brought into range and reported as **Adjusted**.
3. `templates.py` builds the 3D solid.
4. Checks run: shape is valid, thinnest wall, fit clearance, build plate (200 mm), tool-specific notes.
5. If nothing **failed**, it exports an STL and sends it back (base64) with the checks. If anything failed, no file is sent and the download stays blocked.

Results are cached, so the same design returns instantly the second time.

### API routes

| Route | What it does |
| --- | --- |
| `GET /api/devices` | All tool and measurement specs (the form is built from this) |
| `GET /api/library` | The 10 presets |
| `POST /api/generate` | `{device, params, units}` → checks, size, STL |
| `POST /api/suggest` | Comfort-size suggestions from profile answers (rules only) |
| `POST /api/interpret` | Returns 503 "not connected yet" until the AI is built |

Lengths are millimetres everywhere internally. The website's inch switch converts at the edge only.

### Check statuses

Every check shows **a mark and a word**, never color alone:
✓ Passed · ⚙ Adjusted · ⚠ Needs attention (still downloadable) · ✕ Failed (blocks download).

Current limits: wall under 1.2 mm fails, under 2.0 mm needs attention; clearance under 0.2 mm or over 0.6 mm needs attention; anything over 200 mm fails the build-plate check.

---

## 5. The five tools

| ID | Tool | Problem it solves | What you can adjust | How it's shaped |
| --- | --- | --- | --- | --- |
| `key_turner` | Key turner | Turning keys needs a strong pinch and twist | Key head width / height / thickness, clearance, lever width, handle height / thickness, edge rounding, M3 screw hole on/off | Flat paddle; the key head slides into a pocket at the bottom edge; optional screw goes through the key's ring hole. Prints flat. |
| `utensil_handle` | Utensil handle | Thin fork/spoon handles are hard to hold | Utensil width / thickness, clearance, grip size, round/oval, length, rounding | Round or oval grip with a rectangular hole through it. Prints upright. |
| `pen_grip` | Pen grip | Thin pens are tiring or painful to hold | Pen diameter, clearance, grip size, round/three-sided, length, rounding | Round or three-sided grip with a round hole. Prints upright. |
| `jar_opener` | Jar and bottle opener | Twisting lids with arthritis or weak grip | Lid diameter, fit range, grip depth, ring wall, handle length / width / thickness, left/right hand | A cap with a tapered, ridged inside that wedges onto lids, on a long lever. Left/right puts a thumb-rest scoop on the matching side. Printed cap-down. |
| `universal_grip` | Universal adaptive grip | Holding toothbrushes, pens, paintbrushes, utensils | Tool diameter, clearance, handle thickness, length, round/oval/contoured, straight/angled 45°/sideways 90°, socket depth | Thick handle; straight = hole all the way through, angled = 45° socket, sideways = hole across the top. |

The plan originally had three tools (key turner, utensil handle, pen grip). The jar opener and universal grip were **added by us**; we chose to keep all five.

### Where the default sizes come from

Researched, not guessed. Full sources are in `CHECKLIST.md` → "Template research". Summary:

- **Grip / handle thickness:** in a study of people with rheumatoid arthritis, thicker spoon handles needed less finger bending and most preferred 38 mm over 25 mm. Healthy adults find about 35 mm most comfortable. Default 35 mm.
- **Pen grip:** enlarged grip sections of about 18–20 mm are reported as least tiring. Default 22 mm.
- **Jar lids:** standard sizes are 38, 48, 53, 58, 63, 70 and 82 mm. Default 70 mm with ±3 mm fit.
- **Key turner:** commercial ones are about 100 × 125 mm. Default lever width 90 mm.
- **Printing:** about 0.3 mm clearance; walls 1.6 mm minimum, 2.4 mm+ for parts that take force.

**None of these sizes has been printed and tried on real objects yet.** The site says so.

---

## 6. Website features

- **Home:** headline, the purpose sentence, a breakdown of each tool (problem / how it helps / what you can adjust), how it works, what the checks mean, and a safety note.
- **Design wizard** (4 steps):
  1. *Describe* (AI, not connected) or *choose a tool* (works).
  2. *Measure:* fields generated from the specs, with slider + number box, help text, guide link, mm/inch switch, inline errors, and the optional "Suggest sizes from my profile" button.
  3. *Preview:* 3D viewer (teal model on a 200 mm grid with size labels in mm; drag to rotate, scroll to zoom, plus Turn/Zoom/Reset buttons), the Adjust panel (change a size → model rebuilds in about a second), the checks list, and Download.
  4. *Download:* the STL, a summary of sizes, and printing reminders.
- **Library:** 10 presets with real 3D thumbnails; "Customize" opens the wizard pre-filled; "Download print file" works.
- **AI helper:** a chat layout with suggestion buttons. Replies say "not connected yet" and link to all five tools.
- **Settings** (top right of every page):
  - Color mode: match device / light / dark.
  - **Profile:** conditions, medical history, hard tasks, dominant hand, grip strength, checkboxes (pain, stiff joints, limited bending, tremor, reduced feeling, one hand), notes, and "Let the AI read my profile".
- **Voice typing:** a **Voice 🎤** button under every text box using the browser's speech recognition (Chrome, Edge, Safari; not Firefox).
- **Guides:** table of contents and section outlines for measuring, printing and using each tool.
- **About & safety:** scope, safety line, how AI and the profile are used, privacy, known limitations, credits.

### Privacy decisions (important)

- The profile is stored **only in the user's browser** (`localStorage`), never on our server. We chose this because it's medical information and the plan says not to store personal data unless necessary and disclosed.
- "Suggest sizes from my profile" sends **only** grip strength, dominant hand and the checkbox answers to our server, never the written answers. Nothing is stored.
- When the AI is built, the profile goes to Anthropic **only if** the user ticked "Let the AI read my profile".
- In Chrome/Edge, voice typing sends audio to Google/Microsoft for transcription. This is disclosed on Settings and About.

### Look and feel

"The workshop meets the clinic": calm, sturdy, very readable.

- **Font:** Atkinson Hyperlegible (made by the Braille Institute for low-vision readers).
- **Text sizes:** 20 / 24 / 30 / 40 / 52 px, with 20 px the minimum (credits only are 16 px).
- **Light mode:** cream background with navy text; teal for buttons, links and the 3D model.
- **Dark mode:** built in, with every color checked for WCAG AA contrast.
- **Controls:** buttons and inputs at least 48 px tall, with a thick keyboard focus outline.
- **Not used:** gradients, all-caps labels, emoji icons or drop-shadow cards.

---

## 7. Decisions that differ from the plan

| Change | Why |
| --- | --- |
| **5 tools instead of 3** (added jar opener, universal grip) | Our decision; kept all five |
| **Bigger type** (20 px minimum instead of 18) and a bigger top menu | Our preference for readability |
| **Cream light-mode background** instead of the plan's cool grey; green/amber slightly darker | Our preference; adjusted to keep AA contrast |
| **Settings page + profile** (not in the plan) | Our addition; dark mode moved there from a header button |
| **AI helper tab** (not in the plan) | Our addition; needs an extra `/api/chat` route |
| **Voice typing** (not in the plan) | Our addition |
| **`/api/suggest` route** (5th route) | Rule-based profile suggestions, no AI |
| **Red color for "Failed"** checks | The plan didn't give one |
| **Credits in small text** at the bottom | Our preference |
| **No sign-in / accounts** | Deliberately skipped: storing medical data on a server is a big responsibility; revisit later if needed |

---

## 8. What still needs to be done

In rough priority order:

1. **AI features** (plan Step 6). See section 9.
2. **Guide content** (plan Step 10): real "how to measure", "how to print" and "how to use / clean / inspect" text for all five tools. Print settings must be described as starting points that depend on printer and material. No unsupported safety claims.
3. **Real-world testing:** print each tool, try it on real keys, forks, pens and jars, and tune the defaults and clearances. Then mark presets as verified in `cad/library.py` (`verified=True`) only once they actually are.
4. **Final accessibility and safety pass** (plan Step 11): keyboard-only run-through, screen reader check, 200% zoom, reduced motion, dark mode on every page.
5. **Final QA and handoff** (plan Step 13): full test run, all five tools end to end, phone layout, a list of known limitations.
6. **Small known issues:**
   - The height label in the 3D viewer can overlap the model edge on some shapes.
   - Contoured grips look slightly faceted in the viewer (display only; the STL is fine).
   - Voice typing hasn't been tried with a real microphone.
7. **Demo video** (plan section 8):
   - Use the exact purpose sentence.
   - Mention Atkinson Hyperlegible is used for low-vision readability.
   - Spend most of the time on the wizard, 3D preview and checks.
   - Only claim testing that has actually happened.

### Ideas we discussed but didn't build

- **Sign-in:** postponed. If ever added, use Google/email-link sign-in (not our own passwords), and keep the medical profile on the device unless the user chooses to sync it.
- **Using our own CAD models:** a fixed STL can only be stretched, which ruins the fit (holes and walls stretch too). If we have models from Fusion/Onshape/etc., send a **STEP file plus the key measurements** (or the parametric CAD file) so they can be rebuilt in `templates.py` as resizable.
- **Real pictures** of printed tools on the Home page once they exist.

---

## 9. How to add the AI (planned, not built)

**The plan:**

- **Provider:** Anthropic's Claude API, model **Claude Opus 5.5** (`claude-opus-5-5`).
- **SDK:** the `anthropic` Python SDK is already installed. The key stays on the server.
- **Fallback:** without a key, everything keeps working in manual mode.

**Setting up the API key** (whoever owns the Anthropic account):

1. Sign up at **console.anthropic.com**, add credit ($5 is plenty to start), and create a key under **API Keys**. It starts with `sk-ant-`.
2. Copy `.env.example` to `.env` in the project folder and put the key there: `ANTHROPIC_API_KEY=sk-ant-...`
3. **Never** commit `.env`, paste the key in chat, or put it in website code. (`.gitignore` already excludes `.env`.)
4. The server doesn't read `.env` yet; that's part of building the AI step.

**What to build:**

1. **`cad/interpret.py` + `POST /api/interpret`:**
   - The system prompt is generated from `specs.py`.
   - The AI must answer in a fixed JSON shape (structured outputs): tool ID or none, sizes it heard, reason, missing fields, follow-up question.
   - That answer then goes through the existing `validate.py`.
   - **Rules:** only fill sizes the person actually said, never invent measurements, never give medical advice.
   - **Errors:** 20 s timeout with retries; on rate limits, network errors or AI refusals, fall back to "Choose a tool yourself". Turn on Anthropic's server-side model fallback.
2. **Wizard step 1:** call `/api/interpret` with `{description, profile}`. The profile is sent only if allowed; `profileForAI()` in `app.js` already handles that. Then pre-fill the tool and sizes, show "Here's what I understood", and make the user confirm every measurement on step 2.
3. **`POST /api/chat` + helper page:**
   - The browser sends the capped chat history and the allowed profile.
   - Each reply has text plus an optional suggested tool, shown as a "Design this" button that opens the wizard pre-filled.
   - Replies can stream in word by word.
4. **Tests:** use a fake AI client so tests cost nothing. Cover bad JSON, a wrong tool ID, out-of-range sizes, timeouts and a missing key.
5. **Cost control:** per-visitor request limit and message length cap.

**Rough cost (estimate):** about 2–3 cents per "describe" request and 2–5 cents per chat message, so $5 is very roughly 150–250 requests. Watch real spending in the Anthropic console under **Usage** and set a monthly limit there.

---

## 10. Working on the code

- **Change a measurement, range or default:** edit `cad/specs.py`. The form, checks and messages update automatically. Run the tests.
- **Change a tool's shape:** edit its function in `cad/templates.py`. Return the thinnest walls in `walls` so the wall check works. If you reduce something automatically (like rounding), report it as an `Adjustment`; never change things silently.
- **Add a check:** `cad/validate.py` → `generate_design()`.
- **Add a preset:** `cad/library.py`. Tests automatically check that every preset builds and passes.
- **Styling:** all colors and fonts are tokens at the top of `web/styles.css` (light mode, then dark mode). Don't hard-code colors elsewhere.
- **Page behavior:** `web/app.js` (one file, organized by feature: settings, voice typing, fields, wizard, library, helper).
- **3D viewer:** `web/viewer.js`. Three.js 0.160 loads from a CDN via the import map in `design.html` and `library.html`.
- **After Python changes:** restart `run.ps1` and run `pytest`.
- **Rules from the plan to keep following:**
  - Never claim testing, fit, strength or clinical review that hasn't happened.
  - Never silently change fit-critical measurements.
  - Validate all input (from users and from AI) before building anything.
  - Keep secrets in environment variables only.
  - Every check status needs a mark and a word, not just color.

---

## 11. Credits and AI disclosure

- **AI disclosure:** this code, including the 3D templates and this document, was written with **Claude Code**, an AI coding assistant, directed by the project team. The app's own AI features are not connected yet.
- **Open-source credits:**
  - Atkinson Hyperlegible typeface, Braille Institute (SIL Open Font License 1.1)
  - Three.js (MIT)
  - build123d (Apache 2.0) on Open CASCADE (LGPL 2.1)
  - FastAPI and Pydantic (MIT); Uvicorn (BSD)
  - pytest (MIT) and HTTPX (BSD) for tests
