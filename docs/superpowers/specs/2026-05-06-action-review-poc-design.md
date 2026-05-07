# CTAE Action Review POC Design

## Overview

**Project:** CTAE Action Review System
**Date:** 2026-05-06
**Status:** POC - Workflow Demo Only (no real execution)
**Primary User:** Personal Assistant managing their boss's meeting actions

---

## 1. Concept & Vision

A cohesive, timeline-driven web experience where the primary user uploads a call recording and receives AI-extracted, human-confirmed action items organized by when they need attention. Actions are always centered on the primary user - they track their own tasks and follow-ups on commitments made by others. The interface prioritizes rapid visual scanning: color for action type, shape for responsibility, position for timeline.

**Key Principle:** Everything serves the primary user. Actions involving others are tracked as reminders, not delegated tasks.

---

## 2. Design Language

### Color Palette
| Purpose | Hex | Usage |
|---------|-----|-------|
| Background | `#0f0f0f` | Page background |
| Surface | `#1a1a1a` | Cards, panels |
| Surface Elevated | `#252525` | Hover states, modals |
| Border | `#333333` | Dividers, card borders |
| Text Primary | `#ffffff` | Headlines, important text |
| Text Secondary | `#a0a0a0` | Descriptions, metadata |
| **Email** | `#3b82f6` | Blue - send email actions |
| **Task** | `#22c55e` | Green - tasks to do |
| **Calendar** | `#a855f7` | Purple - calendar events |
| **Follow-up** | `#f97316` | Orange - reminders to chase others |
| **Danger** | `#ef4444` | Deny/delete actions |
| **Warning** | `#eab308` | Pending confirmation |

### Typography
- **Headings:** Inter, system-ui fallback
- **Body:** Inter, system-ui fallback
- **Monospace:** JetBrains Mono (for IDs, technical info)

### Spatial System
- Base unit: 4px
- Card padding: 16px
- Section gaps: 24px
- Timeline header margin-bottom: 12px

### Motion Philosophy
- Subtle fade-in for cards appearing (opacity 0→1, 200ms ease-out)
- No jarring transitions - focus on perceived performance
- Button hover: scale(1.02) with 100ms transition

### Visual Assets
- Icons: Heroicons (outline style)
- Shapes for assignee:
  - Circle (●) = Primary user (you)
  - Square (■) = Other person

---

## 3. Data Models

### 3.1 Action Item (Enhanced from PRD)
```python
class ActionItem:
    id: UUID
    job_id: UUID
    type: ActionType  # email, task, calendar, follow_up_reminder
    description: str
    assignee: str  # "PRIMARY_USER" or speaker name
    recipient: str | None  # email address if applicable
    subject: str | None  # for emails/meetings
    body: str | None  # draft content
    deadline: date | None
    reminder_date: date | None  # when to remind PRIMARY_USER to follow up
    status: ActionStatus  # pending, approved, denied, executed
    inferred_from: str | None  # which transcript line
    created_at: datetime
    decided_at: datetime | None
    decided_by: str | None
```

### 3.2 Decision Log
```python
class DecisionLog:
    id: UUID
    action_id: UUID
    job_id: UUID
    decision: DecisionType  # approved, denied, always_approved, always_denied
    rule_created: bool
    rule_pattern: str | None  # if always_approved/denied created a rule
    timestamp: datetime
```

### 3.3 Rule (Phase 2 foundation)
```python
class Rule:
    id: UUID
    pattern: str  # e.g., "email to *@company.com"
    action_type: ActionType | None
    assignee: str | None
    decision: DecisionType  # always_approve or always_deny
    hit_count: int
    created_at: datetime
```

### 3.4 Action Type Enum
```python
class ActionType(Enum):
    EMAIL = "email"      # Blue
    TASK = "task"        # Green
    CALENDAR = "calendar" # Purple
    FOLLOW_UP_REMINDER = "follow_up_reminder"  # Orange
```

---

## 4. User Flow

### 4.1 Upload Flow (Screens)
1. **Landing/Upload Screen** (`/upload`)
   - Drag-and-drop zone centered on page
   - File type hints (MP3, WAV, M4A, OGG)
   - Recent jobs sidebar (last 5)
   - Subtle branding

2. **Processing Screen** (`/status/{job_id}`)
   - Minimal progress indicator
   - Job ID shown
   - Cancel option
   - Auto-polls status

3. **Results Screen** (`/result/{job_id}`)
   - Transcript viewer (collapsible)
   - Summary panel
   - **"Review Actions" button** (prominent CTA)

4. **Action Review Screen** (`/actions/{job_id}`) - NEW
   - Timeline sections (Today, This Week, Later)
   - Action cards with approve/deny/always controls
   - Mock execute button
   - Link back to full transcript

### 4.2 Timeline Grouping Logic
```
TODAY: deadline == current_date OR (reminder_date == current_date AND assignee != PRIMARY)
THIS WEEK: deadline within 7 days
LATER: deadline > 7 days or null
```

### 4.3 Action Card Display
Each card shows:
- **Shape indicator** (●/■) + Color badge for type
- **Description** (primary text)
- **Metadata line** (deadline, recipient, etc.)
- **Action buttons**: Approve / Deny / Always / Never
- **Hover state**: Show full transcript snippet that generated this action

---

## 5. Component Inventory

### 5.1 ActionCard
**States:**
- Default: neutral surface background
- Hover: elevated surface, subtle border glow matching type color
- Pending: subtle pulsing border animation
- Approved: checkmark overlay, muted colors
- Denied: strikethrough, dimmed

**Elements:**
```
┌─────────────────────────────────────────────────────┐
│ [●/■] [TYPE BADGE]              [Deadline]        │
│ Description text here                             │
│ Metadata: recipient / duration / etc            │
│ [Approve] [Deny] [Always] [Never]               │
└─────────────────────────────────────────────────────┘
```

### 5.2 TimelineSection
- Header with date range + count badge
- Collapsible on mobile
- Empty state: "No actions for this period"

### 5.3 ActionBadge
- Rounded pill shape
- Icon + text label
- Color matches ActionType

### 5.4 DecisionButton
**States:**
- Default: ghost button with border
- Hover: filled with type color
- Active/Pressed: slightly darker
- Disabled: 50% opacity

**Variants:**
- Approve: green tint on hover
- Deny: red tint on hover
- Always: yellow/amber tint on hover (creates rule)
- Never: gray tint (blocks pattern)

### 5.5 MockExecutePanel
- Collapsible panel at bottom
- Shows what WOULD happen for each approved action
- "Execute" button (does nothing in POC - just logs)
- "Download Actions" as JSON fallback

---

## 6. Backend Changes

### 6.1 New Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/v1/actions/{job_id}` | Get all actions for a job |
| POST | `/api/v1/actions/{action_id}/decide` | Submit a decision |
| GET | `/api/v1/actions/{job_id}/decisions` | Get all decisions for job |
| GET | `/api/v1/rules` | List user rules |
| DELETE | `/api/v1/rules/{rule_id}` | Delete a rule |

### 6.2 Decision Request Body
```json
POST /api/v1/actions/{action_id}/decide
{
  "decision": "approved" | "denied" | "always_approved" | "always_denied",
  "job_id": "uuid"
}
```

### 6.3 Database Schema Changes

**New table: `actions`**
```sql
CREATE TABLE actions (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    type TEXT NOT NULL,  -- email, task, calendar, follow_up_reminder
    description TEXT NOT NULL,
    assignee TEXT NOT NULL,  -- PRIMARY_USER or speaker name
    recipient TEXT,
    subject TEXT,
    body TEXT,
    deadline TEXT,
    reminder_date TEXT,
    status TEXT DEFAULT 'pending',
    inferred_from TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    decided_by TEXT,
    FOREIGN KEY (job_id) REFERENCES jobs(id)
);
```

**New table: `decision_logs`**
```sql
CREATE TABLE decision_logs (
    id TEXT PRIMARY KEY,
    action_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    rule_created BOOLEAN DEFAULT FALSE,
    rule_pattern TEXT,
    timestamp TEXT NOT NULL,
    FOREIGN KEY (action_id) REFERENCES actions(id),
    FOREIGN KEY (job_id) REFERENCES jobs(id)
);
```

**New table: `rules`**
```sql
CREATE TABLE rules (
    id TEXT PRIMARY KEY,
    pattern TEXT NOT NULL,
    action_type TEXT,
    assignee TEXT,
    decision TEXT NOT NULL,  -- always_approve, always_deny
    hit_count INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);
```

---

## 7. Modular Architecture

### 7.1 Pluggable Action Executor
```python
class ActionExecutor(ABC):
    @abstractmethod
    def execute(self, action: ActionItem) -> ExecutionResult:
        """Execute an action. Returns result or raises exception."""
        pass

    @abstractmethod
    def validate(self, action: ActionItem) -> bool:
        """Check if action is valid for this executor."""
        pass

# In POC, only MockActionExecutor is implemented
class MockActionExecutor(ActionExecutor):
    """Logs what would happen. Does not actually execute."""
    def execute(self, action: ActionItem) -> ExecutionResult:
        logger.info(f"[MOCK] Would execute: {action.type} - {action.description}")
        return ExecutionResult(success=True, mock=True)
```

### 7.2 Pluggable Rule Engine
```python
class RuleMatcher(ABC):
    @abstractmethod
    def matches(self, action: ActionItem, rule: Rule) -> bool:
        """Check if action matches rule pattern."""
        pass

class LiteralRuleMatcher(RuleMatcher):
    """Exact string matching with wildcards."""
    pass

class SemanticRuleMatcher(RuleMatcher):
    """Phase 2: ML-based pattern matching."""
    pass
```

### 7.3 Config-driven Integrations
```python
# config.py additions
ACTION_EXECUTOR: str = "mock"  # mock, email, todoist, webhook
ENABLED_INTEGRATIONS: list[str] = []  # ["email", "todoist", "calendar"]
```

---

## 8. Prompt Engineering

### 8.1 Enhanced Action Extraction Prompt
The LLM receives the transcript and outputs structured action items:

```
{date_context}

You are a personal assistant analyzing a call transcript for ACTION ITEMS.

CRITICAL CONTEXT:
- The PRIMARY USER is the person whose PA you are assisting
- Actions where PRIMARY USER made a commitment = OWN tasks
- Actions where PRIMARY USER was asked to do something = OWN tasks
- Actions where OTHER PERSONS made commitments = FOLLOW-UP REMINDERS for PRIMARY USER

For each action, infer:
1. TYPE: email, task, calendar, or follow_up_reminder
2. ASSIGNEE: "PRIMARY_USER" or the speaker name
3. RECIPIENT: email address if applicable (null otherwise)
4. SUBJECT: for emails/meetings (null otherwise)
5. BODY: draft content for emails (null otherwise)
6. DEADLINE: DATE_REFERENCE from the rules above
7. REMINDER_DATE: when PRIMARY_USER should be reminded to follow up (for others' commitments)

Date reference format: TODAY, TOMORROW, THIS_FRIDAY, NEXT_MONDAY, IN_3_DAYS, YYYY-MM-DD, or NULL.

Output ONLY valid JSON with this structure:
{{
  "actions": [
    {{
      "type": "email|task|calendar|follow_up_reminder",
      "description": "...",
      "assignee": "PRIMARY_USER|SpeakerName",
      "recipient": "email@domain.com or null",
      "subject": "subject or null",
      "body": "body text or null",
      "deadline": "DATE_REFERENCE",
      "reminder_date": "DATE_REFERENCE or null",
      "inferred_from": "brief quote from transcript"
    }}
  ]
}}

Transcript:
{transcript}
```

---

## 9. Security Considerations

### 9.1 Input Validation
- Action descriptions: sanitized, no HTML injection
- Email addresses: validated format
- Dates: validated against DATE_REFERENCE format

### 9.2 Decision Audit Trail
- All decisions logged with timestamp
- Rule patterns stored but not auto-applied until user confirms

### 9.3 Rate Limiting
- Action decision endpoint: 60 req/min per user

---

## 10. Testing Strategy

### 10.1 Unit Tests
- `resolve_relative_date()` - all date formats
- Action type classification logic
- Rule pattern matching

### 10.2 Integration Tests
- Job completion → actions extracted
- Decision submission → logged correctly
- Rules created and retrievable

### 10.3 E2E Tests (manual POC)
1. Upload audio file
2. Wait for processing
3. View results
4. Review and decide on actions
5. Verify mock execution preview

---

## 11. Out of Scope (Phase 2)

- Real email sending (SMTP)
- Real task creation (Todoist API)
- Real calendar events (Google Calendar)
- ML-based semantic rule matching
- Push notifications
- Mobile app
- Multi-user support

---

## 12. File Structure Changes

```
src/
    models/
        schemas.py      # Add ActionItem, ActionType, DecisionLog schemas
        database.py     # Add actions, decision_logs, rules tables
    services/
        analysis.py     # Enhanced prompt + action extraction
        actions.py      # NEW: Action service (extract, decide, execute)
        rules.py        # NEW: Rule matching engine
    routers/
        actions.py      # NEW: /api/v1/actions/* endpoints
        result.py       # Updated to include actions in response
templates/
    upload.html         # Redesign: cohesive upload experience
    status.html         # Minimal progress tracking
    result.html         # Transcript + summary + CTA to actions
    actions.html        # NEW: Action review screen
static/
    css/
        main.css        # Design system variables + components
    js/
        actions.js      # Action review page logic
        timeline.js     # Timeline grouping + rendering
```

---

## 13. Dependencies (Minimal Additions)

- No new Python dependencies for POC
- Jinja2 templates (already in use)
- No external JS libraries beyond what's already in use

---

## 14. Implementation Priority

1. Database schema additions
2. Enhanced action extraction in analysis.py
3. Actions API endpoints
4. Action review template (timeline UI)
5. Decision flow + logging
6. Mock execute preview
7. Rule creation (always/never)
8. Redesign upload page for cohesive UX

---

*This spec is designed to be modular. Each component can be modified, replaced, or extended based on MVP feedback without affecting other parts of the system.*
