"""Playwright e2e (spec §24, few): ask → clarify → approve/reject. Run: npx playwright test."""

go_to = "http://localhost:3000/ask"
scenarios = [
    ("ask", go_to, "What was revenue in September 2025?", "Revenue"),
    ("clarify", go_to, "What was revenue last quarter?", "Clarification"),
    ("approvals", "http://localhost:3000/approvals", None, "Approvals"),
]
