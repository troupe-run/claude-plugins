"""Tests that read the repository's CI workflow (design D10) and contributor docs (spec: contributing)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

REPOSITORY = Path(__file__).resolve().parent.parent.parent


class WorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.workflow = yaml.safe_load((REPOSITORY / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        # YAML 1.1 reads the key `on` as true.
        self.triggers = self.workflow.get("on", self.workflow.get(True))

    def test_it_runs_on_pull_requests_including_ready_for_review_and_merge_groups_only(self) -> None:
        self.assertEqual(set(self.triggers), {"pull_request", "merge_group"})
        self.assertEqual(
            self.triggers["pull_request"]["types"], ["opened", "synchronize", "reopened", "ready_for_review"]
        )

    def test_its_one_job_is_check_and_skips_only_a_draft_pull_request(self) -> None:
        self.assertEqual(list(self.workflow["jobs"]), ["check"])
        self.assertEqual(
            self.workflow["jobs"]["check"]["if"],
            "github.event_name == 'merge_group' || !github.event.pull_request.draft",
        )

    def test_its_one_run_step_is_the_check_with_a_base(self) -> None:
        steps = self.workflow["jobs"]["check"]["steps"]
        runs = [step["run"] for step in steps if "run" in step]
        self.assertEqual(len(runs), 1)
        commands = [line.strip() for line in runs[0].splitlines() if "uv run" in line]
        self.assertEqual(commands, ['uv run scripts/check.py --base "$BASE"'])
        check_step = next(step for step in steps if "run" in step)
        self.assertEqual(check_step["env"]["QUALITY_GATES_LEG"], "true")

    def test_a_pull_request_is_checked_against_main_and_a_merge_group_against_its_base(self) -> None:
        step = next(step for step in self.workflow["jobs"]["check"]["steps"] if "run" in step)
        self.assertIn("pull_request) BASE=$(git rev-parse HEAD^1) ;;", step["run"])
        self.assertIn('merge_group) BASE="$MERGE_GROUP_BASE" ;;', step["run"])
        self.assertEqual(step["env"]["MERGE_GROUP_BASE"], "${{ github.event.merge_group.base_sha }}")
        self.assertEqual(step["env"]["EVENT"], "${{ github.event_name }}")

    def test_it_reads_the_repository_and_nothing_else(self) -> None:
        self.assertEqual(self.workflow["permissions"], {"contents": "read"})
        self.assertNotIn("secrets.", (REPOSITORY / ".github/workflows/ci.yml").read_text(encoding="utf-8"))

    def test_third_party_actions_are_pinned_by_full_sha(self) -> None:
        for step in self.workflow["jobs"]["check"]["steps"]:
            uses = step.get("uses", "")
            if uses and not uses.startswith("actions/"):
                self.assertRegex(uses, r"@[0-9a-f]{40}$")


class ContributingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.readme = (REPOSITORY / "README.md").read_text(encoding="utf-8")
        self.claude = (REPOSITORY / "CLAUDE.md").read_text(encoding="utf-8")

    def test_the_readme_names_the_tools_to_install_and_the_check(self) -> None:
        for tool in ("uv", "git", "GitHub CLI", "Node", "OpenSpec"):
            with self.subTest(tool=tool):
                self.assertIn(tool, self.readme)
        self.assertIn("uv run scripts/check.py", self.readme)
        self.assertIn("same one CI runs", self.readme)

    def test_claude_md_lists_the_workflows_steps_in_order(self) -> None:
        steps = re.findall(r"^\d\. \*\*(.+?)\*\*", self.claude, flags=re.MULTILINE)
        self.assertEqual(
            steps,
            [
                "An issue",
                "An OpenSpec change",
                "`/openspec-apply-change`",
                "A draft pull request",
                "Claude's review is acted on",
                "`/openspec-archive-change`",
                "After the merge",
            ],
        )
        self.assertIn("**Follow its fix.** Don't look for another route", self.claude)

    def test_both_link_the_org_guide_and_the_workflow_guide(self) -> None:
        for text in (self.readme, self.claude):
            self.assertIn("https://github.com/troupe-run/.github/blob/main/CONTRIBUTING.md", text)
            self.assertIn("https://github.com/troupe-run/infrastructure/blob/main/docs/development-workflow.md", text)

    def test_both_say_commits_are_conventional_and_signed_off_with_git_commit_s(self) -> None:
        for text in (self.readme, self.claude):
            self.assertIn("Conventional Commits", text)
            self.assertIn("git commit -s", text)
            self.assertIn("git rebase --signoff main", text)
            self.assertRegex(text, r"[Nn]ever typ")

    def test_claude_md_says_nothing_personal_goes_in(self) -> None:
        self.assertIn("Nothing personal goes in it: no local paths, machine names, notification preferences", self.claude)
        self.assertIn("private plugin", self.claude)


if __name__ == "__main__":
    unittest.main()
