from __future__ import annotations

import re
from pathlib import Path
from uuid import UUID

from loguru import logger

from acce_backend.db import models
from acce_backend.db.session import get_session
from acce_backend.utils.diff import classify_edit_type, compute_diff
from acce_backend.utils.markdown import SectionType, extract_phrases, parse_sections


def track_script_edit(project_id: UUID, artifacts_dir: Path, stage: str = "script_draft") -> None:
    """
    Track script edits by comparing file versions.

    Args:
        project_id: Project UUID
        artifacts_dir: Directory containing script files
        stage: Stage name ('script_draft' or 'script_final')
    """
    logger.info("Tracking edits for project {} stage {}", project_id, stage)

    # Find all versions of the script
    pattern = f"{stage}_v*.md"
    files_with_versions: list[tuple[int, Path]] = []
    for path in artifacts_dir.glob(pattern):
        version = _extract_version(path.name)
        if version is None:
            logger.warning("Skipping script file with unrecognized version format: {}", path.name)
            continue
        files_with_versions.append((version, path))

    script_files = [path for _, path in sorted(files_with_versions, key=lambda item: item[0])]

    if len(script_files) < 2:
        logger.info("Only {} version(s) found, no edits to track", len(script_files))
        return

    # Compare consecutive versions
    for i in range(1, len(script_files)):
        old_file = script_files[i - 1]
        new_file = script_files[i]

        # Extract version numbers (guaranteed by preprocessing, but double-check)
        old_version = _extract_version(old_file.name)
        new_version = _extract_version(new_file.name)

        if old_version is None or new_version is None:
            logger.warning("Could not extract version from file names: {} vs {}", old_file.name, new_file.name)
            continue

        logger.info("Comparing {} v{} -> v{}", stage, old_version, new_version)

        # Read file contents
        try:
            old_content = old_file.read_text()
            new_content = new_file.read_text()
        except Exception as e:
            logger.error("Failed to read script files: {}", e)
            continue

        # Compute diff
        diff_operations = compute_diff(old_content, new_content)

        if not diff_operations:
            logger.info("No differences found between versions")
            continue

        # Parse sections and identify which sections were edited
        old_sections = parse_sections(old_content)
        new_sections = parse_sections(new_content)

        # Track edits per section
        for section_name, old_section_content in old_sections.items():
            new_section_content = new_sections.get(section_name, "")

            if old_section_content != new_section_content:
                # Compute section-specific diff
                section_diff = compute_diff(old_section_content, new_section_content)
                edit_type = classify_edit_type(section_diff)

                # Extract phrases from diff
                added_phrases = []
                removed_phrases = []

                for op in section_diff:
                    if op.get("type") == "addition":
                        content = op.get("new_content", "")
                        phrases = extract_phrases(content)
                        added_phrases.extend(phrases)
                    elif op.get("type") == "deletion":
                        content = op.get("old_content", "")
                        phrases = extract_phrases(content)
                        removed_phrases.extend(phrases)
                    elif op.get("type") == "modification":
                        old_phrases = extract_phrases(op.get("old_content", ""))
                        new_phrases = extract_phrases(op.get("new_content", ""))
                        removed_phrases.extend(old_phrases)
                        added_phrases.extend(new_phrases)

                # Store edit
                diff_json = {
                    "operations": section_diff,
                    "added_phrases": added_phrases[:10],  # Limit to avoid huge JSON
                    "removed_phrases": removed_phrases[:10],
                    "section_content_old": old_section_content[:500],  # Store snippet
                    "section_content_new": new_section_content[:500],
                }

                _store_edit(
                    project_id=project_id,
                    stage=stage,
                    version_number=new_version,
                    file_path=new_file,
                    edit_type=edit_type,
                    section=section_name,
                    diff_json=diff_json,
                )

        # Also track overall edit (for sections not parsed)
        overall_edit_type = classify_edit_type(diff_operations)
        if overall_edit_type != "modification":  # Only track if it's a pure addition/deletion
            _store_edit(
                project_id=project_id,
                stage=stage,
                version_number=new_version,
                file_path=new_file,
                edit_type=overall_edit_type,
                section=None,
                diff_json={"operations": diff_operations[:20]},  # Limit operations
            )


def _extract_version(filename: str) -> int | None:
    """Extract version number from filename like 'script_draft_v2.md'."""
    match = re.search(r"_v(\d+)\.md$", filename)
    if match:
        return int(match.group(1))
    return None


def _store_edit(
    project_id: UUID,
    stage: str,
    version_number: int,
    file_path: Path,
    edit_type: str,
    section: SectionType | None,
    diff_json: dict,
) -> None:
    """Store edit record in database."""
    with get_session() as session:
        edit = models.ScriptEdit(
            project_id=project_id,
            stage=stage,
            version_number=version_number,
            file_path=str(file_path),
            edit_type=edit_type,
            section=section,
            diff_json=diff_json,
        )
        session.add(edit)
        session.commit()
        logger.debug(
            "Stored edit: project={} stage={} version={} type={} section={}",
            project_id,
            stage,
            version_number,
            edit_type,
            section,
        )


def track_edit(
    project_id: UUID,
    *,
    stage: str,
    version_number: int,
    file_path: Path,
    edit_type: str,
    section: str | None = None,
    diff_json: dict | None = None,
) -> None:
    """
    Low-level function to track a single edit.

    This is kept for backward compatibility and direct edit tracking.
    """
    logger.debug(
        "Tracking edit project={} stage={} version={} type={}",
        project_id,
        stage,
        version_number,
        edit_type,
    )
    with get_session() as session:
        edit = models.ScriptEdit(
            project_id=project_id,
            stage=stage,
            version_number=version_number,
            file_path=str(file_path),
            edit_type=edit_type,
            section=section,
            diff_json=diff_json,
        )
        session.add(edit)
        session.commit()
