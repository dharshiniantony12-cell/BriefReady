Build "BriefReady", a web application that converts messy, incomplete client project requests into structured, editable, and traceable project briefs without inventing assumptions.

### 1. Tech Stack & Architecture
- **Backend:** Python with Flask (`app.py`), using environment variables (`python-dotenv`) for the server-side LLM API key (never expose API keys to the frontend).
- **Validation & Rules Engine:** Pydantic models (`schemas.py`) + custom Python verification logic (`validator.py`).
- **Frontend:** Clean, modern, responsive Vanilla HTML5, CSS3, and JavaScript (`templates/index.html`, `static/style.css`, `static/app.js`). No heavy frontend frameworks.
- **Storage & Privacy:** Zero server-side database storage (stateless API endpoints). Save user session drafts in Browser `localStorage`. Include a clear AI-assistance disclosure badge in the UI.

### 2. Core Data Schema (`schemas.py` using Pydantic)
Define strict Pydantic models for the `/api/analyze` endpoint response:
- `RequirementItem`:
  - `id`: string (unique slug/uuid)
  - `category`: Literal["Deliverable", "Feature", "Timeline", "Budget", "Content & Assets", "Design & UX", "Technical & Hosting", "Definition of Done", "Responsibility"]
  - `summary`: string (clear statement of the point)
  - `status`: Literal["Confirmed", "Unclear", "Missing"]
  - `quote`: Optional[string] (exact substring from the original request; MUST be null if status is "Missing")
  - `quote_verified`: bool (set by Python backend after programmatic verification)
  - `reason`: string (why it is confirmed, why the wording is vague/conflicting, or why this missing decision matters)
- `BriefSection`:
  - `project_title`: string
  - `project_type`: Literal["Website", "Web App", "Mobile App", "E-Commerce", "UI/UX Design", "Other"]
  - `overview`: string (using ONLY confirmed facts)
  - `confirmed_scope`: list[string]
  - `timeline`: string (exact date if confirmed, otherwise "To be confirmed")
  - `budget`: string (exact figure if confirmed, otherwise "To be confirmed")
  - `content_responsibility`: string (if unstated, "To be confirmed")
  - `definition_of_done`: string (if unstated, "To be confirmed")
- `DeliverableItem`:
  - `id`: string
  - `task`: string (derived ONLY from Confirmed items)
  - `completed`: bool (default False)
- `ClientQuestion`:
  - `id`: string
  - `priority`: int (1 = highest impact)
  - `related_item_id`: string
  - `question`: string (polite, direct, ready to send to a client)
- `AnalysisResponse`:
  - `original_text`: string
  - `items`: list[RequirementItem]
  - `draft_brief`: BriefSection
  - `deliverables`: list[DeliverableItem]
  - `questions`: list[ClientQuestion]

### 3. Backend Pipeline (`/api/analyze`)
1. **Input:** Accepts JSON `{ "request_text": "..." }`. Validate non-empty text.
2. **LLM Extraction:** Call the LLM API with strict JSON mode and a system prompt instructing it:
   - Never assume or invent missing details (e.g., do not guess page counts, tech stacks, or deadlines).
   - Extract explicit facts as `Confirmed` with an exact `quote` copied character-for-character from `request_text`.
   - Flag subjective/vague words (e.g., "modern", "simple", "quickly", "ASAP", "clean", "user-friendly", "affordable") as `Unclear` with the exact `quote`.
   - Detect missing critical decisions based on the detected `project_type` (e.g., page count, who provides copy/images, hosting/domain ownership, payment gateway, deadline, acceptance criteria/definition of done) and mark them as `Missing` with `quote: null`.
   - Generate `draft_brief` using ONLY `Confirmed` facts, filling every unresolved field with `"To be confirmed"`.
   - Generate a prioritized list of 4–7 client questions targeting the highest-risk `Unclear` and `Missing` items.
3. **Deterministic Python Verification (`validator.py`):**
   - Run a post-processing check on every `Confirmed` and `Unclear` item: check if `item.quote.lower()` exists inside `request_text.lower()`.
   - If the LLM hallucinated a quote that does not exist verbatim in `request_text`, set `quote_verified = False` and downgrade `Confirmed` items to `Unclear` with a warning note so unverified AI claims are never presented as facts.
   - Run a secondary Python rule-based gap checklist per `project_type` to ensure standard missing items (Timeline, Content Owner, Definition of Done, Scope/Pages) are never overlooked.

### 4. Frontend Workspace UI (`index.html`, `style.css`, `app.js`)
Build a clean, professional two-column split-screen workspace:
- **Top Header:** "BriefReady" logo/title, subtitle ("From unclear client requests to clear project briefs"), "Load Sample Request" dropdown (with 3 realistic presets: Vague Website Request, Conflicting App Request, Detailed E-Commerce Request), and a "Reset / New Request" button.
- **Left Column — Source & Audit Panel:**
  - Textarea to paste the raw client request + "Analyze Request" primary button with loading spinner.
  - Once analyzed, display the **Original Request Box** showing the exact pasted text verbatim.
  - Below it, display the **Requirements Audit List** grouped or filterable by status badges:
    - Green badge: `Confirmed` (displays summary + cited `"quote"`)
    - Amber badge: `Unclear` (displays summary + cited `"quote"` + reason)
    - Red/Slate badge: `Missing` (displays missing decision + why it matters)
  - Allow the user to manually toggle an item's status (e.g., promote `Unclear` to `Confirmed` or dismiss a `Missing` item).
- **Right Column — Editable Outputs (3 Tabs):**
  - **Tab 1: Project Brief:** Clean structured form/document view where every field (`Project Title`, `Overview`, `Confirmed Scope`, `Timeline`, `Budget`, `Content Ownership`, `Definition of Done`) is directly editable (`contenteditable` or clean inputs). Highlight `"To be confirmed"` fields with a subtle amber pill badge so unresolved items stand out visually. Include a **"Copy Brief"** button (copies clean formatted Markdown/plain text) and **"Download .md"** button.
  - **Tab 2: Deliverables Checklist:** Interactive checklist generated strictly from `Confirmed` items. Users can check off tasks, edit task text, add a new deliverable, or delete items. Include a **"Copy Checklist"** button.
  - **Tab 3: Client Questions:** Numbered, prioritized list of questions. Users can edit question wording, reorder or delete questions, and click **"Copy Email Draft"** to copy a ready-to-send message (with greeting and sign-off) to their clipboard with a toast notification.

Make the UI crisp, accessible, high-contrast, and immediately usable on desktop and mobile. Provide complete, runnable code for all files including `requirements.txt` and `.env.example`.