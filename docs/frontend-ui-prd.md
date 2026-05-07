# CTAE Frontend UI PRD

**Project:** CTAE (Call Transcription & Action Engine) — Frontend UI Specification
**Date:** 2026-05-08
**Status:** Implemented
**Design System:** Command Center Dark
**Target Users:** Personal Assistants managing their boss's meeting actions

---

## 1. Design Language

### 1.1 Aesthetic Direction
"Command Center Dark" — a professional dark UI optimized for focus and rapid information scanning. Inspired by mission-critical dashboards where clarity and speed matter.

### 1.2 Color Palette

| Token | Hex | Usage |
|---|---|---|
| `--bg-base` | `#09090b` | Page background |
| `--bg-surface` | `#18181b` | Cards, panels |
| `--bg-elevated` | `#27272a` | Hover, modals |
| `--bg-hover` | `#323238` | Interactive hover |
| `--border-subtle` | `rgba(255,255,255,0.06)` | Dividers |
| `--border-default` | `rgba(255,255,255,0.1)` | Card borders |
| `--border-strong` | `rgba(255,255,255,0.15)` | Active borders |
| `--text-primary` | `#fafafa` | Headlines |
| `--text-secondary` | `#a1a1aa` | Descriptions |
| `--text-muted` | `#71717a` | Metadata |
| `--color-email` | `#3b82f6` | Email action type |
| `--color-task` | `#22c55e` | Task action type |
| `--color-calendar` | `#a855f7` | Calendar action type |
| `--color-followup` | `#f97316` | Follow-up action type |
| `--status-pending` | `#eab308` | Pending jobs |
| `--status-approved` | `#22c55e` | Approved |
| `--status-denied` | `#ef4444` | Denied/failed |

### 1.3 Typography
- **Headings:** DM Sans, -apple-system, BlinkMacSystemFont fallback
- **Body:** DM Sans, 15px base, line-height 1.6
- **Monospace:** JetBrains Mono for job IDs, timestamps

### 1.4 Spacing
Base unit: 4px. Scale: xs=4px, sm=8px, md=16px, lg=24px, xl=32px, 2xl=48px.

### 1.5 Motion
- Page load: `fadeIn` 0.4s ease, staggered with `animate-in-delay-N` (0.1s increments)
- Hover transitions: 150ms ease (fast), 200ms ease (base)
- Cards: subtle border glow on hover, 2px translateX

---

## 2. Global Layout

### 2.1 Navigation Header
Sticky header with blur backdrop. Contains:
- **Logo:** "CTAE" text with gradient fill (white → secondary)
- **Nav Links:** Upload, Jobs — with active state (bottom border in email blue)
- **Height:** 56px, padding 16px horizontal

### 2.2 Page Content
Max-width 1200px, centered, padding 48px horizontal, 32px vertical.

### 2.3 Footer
Centered, minimal — "CTAE — Call Transcription & Action Engine" text, muted color.

---

## 3. Screen Specifications

---

### 3.1 Upload Page — `/upload`

**Purpose:** File upload with drag-and-drop, submission, and progress feedback.

**Elements:**

| Element | Description |
|---|---|
| Page Title | "Transcribe Your Calls" — 2.5rem, gradient text |
| Subtitle | "Upload a recording and get AI-powered analysis with speaker detection, summaries, and actionable items." — centered, muted |
| Upload Zone | Dashed border card, centered, contains: |
| → Upload Icon | 64px SVG illustration (cassette tape style) |
| → Heading | "Drop your audio file here" — changes to filename after selection |
| → Subtext | "or click to browse" — changes to "Click to change or drag a different file" after selection |
| → Format Info Row | Three pills: "MP3, WAV, M4A, OGG" / "2–10 minutes" / "Max 50MB" — with inline SVG icons |
| File Input | Hidden `<input type="file">` inside label, accepts .mp3/.wav/.m4a/.ogg |
| Progress Bar | Hidden by default, shows on upload: gradient bar (email→calendar colors), shimmer animation, percentage text |
| Error Message | Hidden by default, red background pill with SVG error icon + message text |
| Success Message | Hidden by default, green background pill with SVG check icon + "Upload successful! Job queued. View status →" (link to /status/{job_id}) |
| Submit Button | "Upload & Process" — primary blue button, centered below form |
| How It Works Section | 4 numbered cards explaining the pipeline: |
| → Card 1 | "Upload Audio" — blue badge with number 1 |
| → Card 2 | "AI Transcription" — green badge with number 2 |
| → Card 3 | "Extract Actions" — purple badge with number 3 |
| → Card 4 | "Review & Execute" — orange badge with number 4 |

**Behavior:**
1. User drags file onto zone OR clicks to browse
2. File name appears in heading, subtext updates
3. User clicks "Upload & Process"
4. Progress bar appears (XHR upload with % updates)
5. On 200: success message shows with link to `/status/{job_id}`; form resets
6. On error: error message shows, progress hides, user can retry

**Drag/Drop States:**
- Default: `--border-default` dashed border
- Dragover: `--color-email` border, `--color-email-glow` background
- Hover (no drag): subtle border color change

---

### 3.2 Jobs Page — `/jobs`

**Purpose:** List all transcription jobs in reverse chronological order.

**Elements:**

| Element | Description |
|---|---|
| Page Title | "Jobs" |
| Jobs List | Vertical stack of job cards, gap 16px |
| → Job Card | Clickable row (full card is link to `/result/{job_id}`), contains: |
| → Job Name | Original filename, truncated with ellipsis, font-weight 600 |
| → Job Meta Row | Status badge (colored pill) + relative timestamp |
| → Arrow | "→" that translates right 4px on hover |

**Status Badge Colors:**
- `queued`: yellow background, warning text
- `processing`: blue background (email color), blue text
- `completed`: green background, green text
- `failed`: red background, red text

**Empty State:** "No jobs yet" message with muted text.

---

### 3.3 Status Page — `/status`

**Purpose:** Poll job status and auto-redirect when complete.

**Elements:**

| Element | Description |
|---|---|
| Status Form | Job ID input field + Check button |
| Result Area | Hidden until status determined, shows: |
| → Status Badge | Colored pill with current status text |
| → Action Link | "View full results →" (if completed) or "Check again →" (if pending) |
| Error Message | "Job not found" — hidden by default |

**Behavior:**
1. Page redirects from upload with `?job_id=` query param — auto-populates and submits
2. Polls `/api/v1/status/{job_id}` every 3 seconds
3. When status is `completed`: shows "View full results →" link
4. When status is `failed`: shows error badge
5. When status is `queued` or `processing`: auto-refreshes every 3 seconds

---

### 3.4 Result Page — `/result/{job_id}`

**Purpose:** Display completed transcription with transcript, summary, action items, and calendar events.

**Elements:**

| Element | Description |
|---|---|
| Page Header | "Transcription Results" + job ID badge (monospace, muted) + status badge (colored) |
| Summary Card | Section titled "Summary" (with document icon), summary text below |
| Transcript Card | Collapsible panel: |
| → Header | "Transcript" with toggle chevron |
| → Body | Stacked paragraphs, each `[Speaker Name]:` in bold secondary color |
| Action Items Card | List with green bullet markers |
| Calendar Events Card | List with event details |
| Review Actions CTA | Bottom card with gradient border (email blue), contains: |
| → CTA Text | "Ready to Review Actions?" + "Approve, deny, or set rules for extracted action items." |
| → CTA Button | "Review Actions" → links to `/actions/{job_id}` |

**Collapsible Transcript:**
- Click header to toggle body visibility
- Chevron rotates 180° when open

**Empty States:**
- Action items: "No action items extracted"
- Calendar events: "No calendar events extracted"
- These show in muted text, not hidden

**Loading/Pending State:**
- Shows spinner + "Job is queued" text with auto-refresh
- HTTP 202 returns `detail` message and page polls

**Error State:**
- Shows error card with red border + message
- HTTP 500 shows "Job failed: {error_message}"

---

### 3.5 Actions Review Page — `/actions/{job_id}`

**Purpose:** Human-in-the-loop review of extracted actions with approve/deny/always/never decisions.

**Elements:**

| Element | Description |
|---|---|
| Page Header | "Action Review" title + "Back to Results" link + job ID badge |
| Loading State | Spinner + "Loading actions..." text |
| Empty State | Icon + "No Actions Extracted" heading + "No action items were found in this transcript." + link to View transcript |
| Actions Container | 3 timeline sections: |

**Timeline Sections (Today / This Week / Later):**

| Section | Grouping Logic |
|---|---|
| **Today** | deadline == current date OR (reminder_date == current date AND assignee != PRIMARY_USER) |
| **This Week** | deadline within 7 days of today |
| **Later** | deadline > 7 days OR deadline is null |

Each section has:
- Header row: title + count badge (e.g., "3") + date range on right
- Action cards in vertical stack

**Action Card:**

| Element | Description |
|---|---|
| Left Color Bar | 3px vertical bar, color matches action type |
| Header Row | Assignee badge (● for PRIMARY_USER in green, ■ for others in gray) + Action type badge + Status badge |
| Type Badge | Rounded pill: email=blue, task=green, calendar=purple, follow_up_reminder=orange |
| Status Badge | Rounded pill: pending=yellow, approved=green, denied=red, always_approved=blue, always_denied=red |
| Metadata Row | Deadline (calendar icon + date) + Recipient (envelope icon + email) — only shown if present |
| Description | Primary text, 0.9375rem |
| Inferred From | Italic muted text in elevated background block — quote from transcript that generated this action |
| Decision Buttons | Approve (green) / Deny (red) / Always (yellow) / Never (gray) — disabled after decision |

**Action Card States:**
- `pending`: normal display, buttons enabled
- `approved`/`denied`/`always_approved`/`always_denied`: buttons disabled, card slightly transparent, strikethrough pattern overlay for denied
- Hover: subtle border glow + 2px translateX

**Mock Execution Panel:**
- Sticky at bottom of page
- Header: "Mock Execution Preview" title + toggle button (Show/Hide Preview)
- Preview Log: monospace text area showing what would be executed
- Action Buttons: "Mock Execute Approved" (primary) + "Download JSON" (ghost)

**Behavior:**
1. Page loads, fetches `GET /api/v1/actions/{job_id}`
2. Actions grouped into timeline sections by deadline
3. User clicks Approve/Deny/Always/Never on any action card
4. Button disabled immediately, `POST /api/v1/actions/{action_id}/decide` sent
5. Status badge updates to reflect decision
6. If Always/Never: rule created, logged in preview
7. "Mock Execute Approved" sends `POST /api/v1/actions/execute-preview` for all approved actions
8. "Download JSON" fetches actions and triggers browser download

---

## 4. API Endpoints Consumed by UI

| Method | Endpoint | Used By | Purpose |
|---|---|---|---|
| POST | `/api/v1/upload` | upload.html | Submit audio file |
| GET | `/api/v1/status/{job_id}` | status.html | Poll job status |
| GET | `/api/v1/result/{job_id}` | result.html | Get full transcript + analysis |
| GET | `/api/v1/actions/{job_id}` | actions.html | Get extracted actions |
| POST | `/api/v1/actions/{action_id}/decide` | actions.html | Submit approve/deny/always/never |
| POST | `/api/v1/actions/execute-preview` | actions.html | Mock execute approved actions |
| GET | `/api/v1/actions/rules/` | (future) | List rules |
| DELETE | `/api/v1/actions/rules/{rule_id}` | (future) | Delete rule |

---

## 5. User Flow Summary

```
/upload
  → POST /api/v1/upload
  → redirect to /status?job_id={job_id}
  → poll /api/v1/status/{job_id} every 3s
  → when completed: "View full results →"
    → /result/{job_id}
      → shows summary, transcript (collapsible), action items, events
      → "Review Actions" CTA
        → /actions/{job_id}
          → approve/deny/always/never each action
          → mock execute approved
          → download actions as JSON
```

---

## 6. Out of Scope (Not Yet Implemented)

- Rule management UI (list/delete rules)
- Real action execution (email sending, task creation, calendar events)
- Mobile-responsive layouts
- Audio playback inline
- Job cancellation
- Search/filter on jobs page
- Bulk decisions

---

*This document reflects the current implementation state as of 2026-05-08.*