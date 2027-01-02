# Vendored from pirlruc/github-scaffold@1.23.0 (6147210a9d803e4d94833f325843cd50dc27fa9b).
"""Managed GitHub labels for authored epics and tasks."""

EPIC_LABELS = ["epic", "ai-architect", "ai-reviewer"]
TASK_LABELS = ["task", "ai-implementer", "ai-reviewer"]
MANAGED_LABELS = set(EPIC_LABELS + TASK_LABELS)
