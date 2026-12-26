#!/usr/bin/env python3
"""Validate FinAI's repository-local Agent Skills with Python's standard library."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS_DIR = ROOT / ".github" / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)


def fail(message: str) -> None:
    print(f"ERROR: {message}", file=sys.stderr)


def parse_scalar(frontmatter: str, key: str) -> str | None:
    match = re.search(rf"^{re.escape(key)}:\s*(.*?)\s*$", frontmatter, re.MULTILINE)
    if not match:
        return None
    value = match.group(1).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    return value


def main() -> int:
    if not SKILLS_DIR.is_dir():
        fail(f"skills directory does not exist: {SKILLS_DIR.relative_to(ROOT)}")
        return 1

    skill_files = sorted(SKILLS_DIR.glob("*/SKILL.md"))
    if not skill_files:
        fail("no */SKILL.md files found")
        return 1

    errors = 0
    seen_names: set[str] = set()

    for skill_file in skill_files:
        folder_name = skill_file.parent.name
        content = skill_file.read_text(encoding="utf-8")
        match = FRONTMATTER_RE.match(content)
        if not match:
            fail(f"{skill_file.relative_to(ROOT)}: missing valid YAML frontmatter block")
            errors += 1
            continue

        frontmatter, body = match.group(1), content[match.end():]
        name = parse_scalar(frontmatter, "name")
        description = parse_scalar(frontmatter, "description")

        if not name:
            fail(f"{skill_file.relative_to(ROOT)}: missing non-empty name")
            errors += 1
        elif not NAME_RE.fullmatch(name):
            fail(f"{skill_file.relative_to(ROOT)}: invalid skill name {name!r}")
            errors += 1
        elif name != folder_name:
            fail(
                f"{skill_file.relative_to(ROOT)}: frontmatter name {name!r} "
                f"does not match directory {folder_name!r}"
            )
            errors += 1
        elif name in seen_names:
            fail(f"{skill_file.relative_to(ROOT)}: duplicate skill name {name!r}")
            errors += 1
        else:
            seen_names.add(name)

        if not description:
            fail(f"{skill_file.relative_to(ROOT)}: missing non-empty description")
            errors += 1
        elif len(description) > 1024:
            fail(
                f"{skill_file.relative_to(ROOT)}: description exceeds 1024 characters "
                f"({len(description)})"
            )
            errors += 1

        if not body.strip():
            fail(f"{skill_file.relative_to(ROOT)}: skill body is empty")
            errors += 1

        line_count = len(content.splitlines())
        if line_count > 500:
            fail(
                f"{skill_file.relative_to(ROOT)}: {line_count} lines exceeds "
                "the 500-line project limit; move detail into references"
            )
            errors += 1

    if errors:
        print(f"Agent Skills validation failed: {errors} issue(s) across {len(skill_files)} skill(s).")
        return 1

    print(f"Agent Skills validation passed: {len(skill_files)} skill(s) checked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
