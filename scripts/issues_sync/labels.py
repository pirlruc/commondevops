# Vendored from pirlruc/github-scaffold@1.25.4 (dc4d338a0062671ee3e21fb945ca6c7edddd2408).
"""Managed GitHub labels for authored epics and tasks."""

EPIC_LABELS = ["epic", "ai-architect", "ai-reviewer"]
TASK_LABELS = ["task", "ai-implementer", "ai-reviewer"]
MANAGED_LABELS = set(EPIC_LABELS + TASK_LABELS)
