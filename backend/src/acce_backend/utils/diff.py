from __future__ import annotations

import difflib
from typing import Literal

EditType = Literal["addition", "deletion", "modification"]


def compute_diff(old_content: str, new_content: str) -> list[dict[str, str | int]]:
    """
    Compute diff between two text contents.

    Returns:
        List of diff operations with type, content, and line numbers
    """
    old_lines = old_content.splitlines(keepends=True)
    new_lines = new_content.splitlines(keepends=True)

    diff = list(difflib.unified_diff(old_lines, new_lines, lineterm="", n=0))

    operations = []
    i = 0
    while i < len(diff):
        line = diff[i]
        if line.startswith("@@"):
            # Parse line numbers from @@ -old_start,old_count +new_start,new_count @@
            import re

            match = re.match(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            if match:
                old_start = match.group(1)
                old_count = match.group(2) or "1"
                new_start = match.group(3)
                new_count = match.group(4) or "1"
                # Skip the @@ line and process the changes
                i += 1
                old_idx = int(old_start) - 1 if old_start else 0
                new_idx = int(new_start) - 1 if new_start else 0

                # Process deletions and additions
                j = i
                deletions = []
                additions = []

                while j < len(diff) and not diff[j].startswith("@@"):
                    if diff[j].startswith("-") and not diff[j].startswith("---"):
                        deletions.append((old_idx, diff[j][1:]))
                        old_idx += 1
                    elif diff[j].startswith("+") and not diff[j].startswith("+++"):
                        additions.append((new_idx, diff[j][1:]))
                        new_idx += 1
                    elif diff[j].startswith(" "):
                        old_idx += 1
                        new_idx += 1
                    j += 1

                # Classify as addition, deletion, or modification
                if deletions and additions:
                    # Modification: both deletions and additions
                    for del_line, add_line in zip(deletions, additions):
                        operations.append(
                            {
                                "type": "modification",
                                "old_line": del_line[0],
                                "new_line": add_line[0],
                                "old_content": del_line[1].rstrip("\n"),
                                "new_content": add_line[1].rstrip("\n"),
                            }
                        )
                    # Handle extra deletions or additions
                    if len(deletions) > len(additions):
                        for del_line in deletions[len(additions) :]:
                            operations.append(
                                {
                                    "type": "deletion",
                                    "old_line": del_line[0],
                                    "old_content": del_line[1].rstrip("\n"),
                                }
                            )
                    elif len(additions) > len(deletions):
                        for add_line in additions[len(deletions) :]:
                            operations.append(
                                {
                                    "type": "addition",
                                    "new_line": add_line[0],
                                    "new_content": add_line[1].rstrip("\n"),
                                }
                            )
                elif deletions:
                    # Pure deletion
                    for del_line in deletions:
                        operations.append(
                            {
                                "type": "deletion",
                                "old_line": del_line[0],
                                "old_content": del_line[1].rstrip("\n"),
                            }
                        )
                elif additions:
                    # Pure addition
                    for add_line in additions:
                        operations.append(
                            {
                                "type": "addition",
                                "new_line": add_line[0],
                                "new_content": add_line[1].rstrip("\n"),
                            }
                        )

                i = j
            else:
                i += 1
        else:
            i += 1

    return operations


def classify_edit_type(operations: list[dict]) -> EditType:
    """Classify overall edit type from diff operations."""
    has_additions = any(op.get("type") == "addition" for op in operations)
    has_deletions = any(op.get("type") == "deletion" for op in operations)
    has_modifications = any(op.get("type") == "modification" for op in operations)

    if has_modifications or (has_additions and has_deletions):
        return "modification"
    elif has_additions:
        return "addition"
    elif has_deletions:
        return "deletion"
    else:
        return "modification"  # Default

