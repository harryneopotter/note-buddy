import json
from src.evals.dataset import EvalEntry, ExpectedAction, ExpectedEvent


class ScoredAction:
    def __init__(self, expected: ExpectedAction, predicted: dict | None):
        self.expected = expected
        self.predicted = predicted
        self.description_match = 0.0
        self.assignee_match = False
        self.deadline_match = False
        if predicted:
            self._score()

    def _score(self):
        pred_desc = (self.predicted.get("description") or "").lower().strip()
        exp_desc = self.expected.description.lower().strip()
        self.description_match = _word_overlap(pred_desc, exp_desc)

        pred_assignee = (self.predicted.get("assignee") or "").lower().strip()
        exp_assignee = self.expected.assignee.lower().strip() if self.expected.assignee else ""
        self.assignee_match = _loose_match(pred_assignee, exp_assignee)

        pred_deadline = (self.predicted.get("deadline") or "").upper().strip()
        exp_deadline = (self.expected.deadline or "").upper().strip()
        self.deadline_match = pred_deadline == exp_deadline


class ScoredEvent:
    def __init__(self, expected: ExpectedEvent, predicted: dict | None):
        self.expected = expected
        self.predicted = predicted
        self.title_match = 0.0
        self.date_match = False
        self.time_match = False
        if predicted:
            self._score()

    def _score(self):
        pred_title = (self.predicted.get("title") or "").lower().strip()
        exp_title = self.expected.title.lower().strip()
        self.title_match = _word_overlap(pred_title, exp_title)

        pred_date = (self.predicted.get("date") or "").upper().strip()
        exp_date = (self.expected.date or "").upper().strip()
        self.date_match = pred_date == exp_date

        pred_time = (self.predicted.get("time") or "").strip()
        exp_time = (self.expected.time or "").strip()
        self.time_match = pred_time == exp_time


class EvalScore:
    def __init__(self, entry: EvalEntry, raw_output: str, parsed: dict | None):
        self.entry_id = entry.id
        self.raw_output = raw_output
        self.parse_success = parsed is not None
        self.summary = 0.0
        self.actions: list[ScoredAction] = []
        self.events: list[ScoredEvent] = []
        self.action_precision = 0.0
        self.action_recall = 0.0

        if parsed:
            pred_summary = parsed.get("summary", "")
            self.summary = _word_overlap(
                pred_summary.lower().strip(),
                entry.expected_summary.lower().strip(),
            )

            pred_actions = parsed.get("action_items") or []
            pred_events = parsed.get("calendar_events") or []

            self._score_actions(entry.expected_actions, pred_actions)
            self._score_events(entry.expected_events, pred_events)

    def _score_actions(self, expected: list[ExpectedAction], predicted: list[dict]):
        matched_preds = set()
        matched_exp = set()
        for ei, exp in enumerate(expected):
            best_score = 0.0
            best_pi = None
            for pi, pred in enumerate(predicted):
                if pi in matched_preds:
                    continue
                sa = ScoredAction(exp, pred)
                score = sa.description_match * 0.5 + (0.25 if sa.assignee_match else 0) + (0.25 if sa.deadline_match else 0)
                if score > best_score:
                    best_score = score
                    best_pi = pi
            if best_pi is not None:
                matched_preds.add(best_pi)
                matched_exp.add(ei)
                self.actions.append(ScoredAction(expected[ei], predicted[best_pi]))
            else:
                self.actions.append(ScoredAction(exp, None))

        n_correct = len(matched_exp)
        n_expected = len(expected) or 1
        n_predicted = len(predicted) or 1
        self.action_precision = n_correct / n_predicted
        self.action_recall = n_correct / n_expected

    def _score_events(self, expected: list[ExpectedEvent], predicted: list[dict]):
        matched_preds = set()
        for ei, exp in enumerate(expected):
            best_match = False
            for pi, pred in enumerate(predicted):
                if pi in matched_preds:
                    continue
                se = ScoredEvent(exp, pred)
                if se.title_match > 0.3 and se.date_match:
                    best_match = True
                    matched_preds.add(pi)
                    self.events.append(se)
                    break
            if not best_match:
                self.events.append(ScoredEvent(exp, None))


def _word_overlap(a: str, b: str) -> float:
    set_a = set(a.split())
    set_b = set(b.split())
    if not set_a or not set_b:
        return 1.0 if a == b else 0.0
    intersection = set_a & set_b
    return len(intersection) / max(len(set_a), len(set_b))


def _loose_match(a: str, b: str) -> bool:
    return a == b or (a and b and (a in b or b in a))


def aggregate(scores: list[EvalScore]) -> dict:
    if not scores:
        return {}
    n = len(scores)
    parse_rate = sum(1 for s in scores if s.parse_success) / n
    avg_summary = sum(s.summary for s in scores) / n
    avg_precision = sum(s.action_precision for s in scores if s.parse_success) / max(sum(1 for s in scores if s.parse_success), 1)
    avg_recall = sum(s.action_recall for s in scores if s.parse_success) / max(sum(1 for s in scores if s.parse_success), 1)
    avg_f1 = 2 * avg_precision * avg_recall / max(avg_precision + avg_recall, 0.001)

    all_action_scores = []
    for s in scores:
        for a in s.actions:
            all_action_scores.append(a.description_match)
    avg_action_desc = sum(all_action_scores) / max(len(all_action_scores), 1)
    assignee_rate = sum(1 for s in scores for a in s.actions if a.assignee_match) / max(sum(1 for s in scores for a in s.actions), 1)
    deadline_rate = sum(1 for s in scores for a in s.actions if a.deadline_match) / max(sum(1 for s in scores for a in s.actions), 1)

    return {
        "parse_success_rate": round(parse_rate, 3),
        "summary_similarity": round(avg_summary, 3),
        "action_precision": round(avg_precision, 3),
        "action_recall": round(avg_recall, 3),
        "action_f1": round(avg_f1, 3),
        "action_description_match": round(avg_action_desc, 3),
        "assignee_accuracy": round(assignee_rate, 3),
        "deadline_accuracy": round(deadline_rate, 3),
        "num_entries": n,
    }
