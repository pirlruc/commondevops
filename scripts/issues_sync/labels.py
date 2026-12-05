"""Managed GitHub labels for authored epics and tasks."""

EPIC_LABELS = ["epic", "ai-architect", "ai-reviewer"]
TASK_LABELS = ["task", "ai-implementer", "ai-reviewer"]
MANAGED_LABELS = set(EPIC_LABELS + TASK_LABELS)
