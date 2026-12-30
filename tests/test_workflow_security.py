import importlib.util
import os
import subprocess
import sys
import textwrap
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "check_workflow_security.py"
spec = importlib.util.spec_from_file_location("check_workflow_security", SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
WORKFLOW = (ROOT / ".github" / "workflows" / "validate.yml").read_text(encoding="utf-8")


class WorkflowSecurityTests(unittest.TestCase):
    def test_visual_browser_pilot_cannot_bypass_hashes_or_execution(self):
        for old, new in (("--require-hashes --index-url https://pypi.org/simple -r tools/visual-browser-requirements.txt",
                          "--index-url https://pypi.org/simple -r tools/visual-browser-requirements.txt"),
                         ('TESSERA_UI_BROWSER="$browser"', 'TESSERA_UI_BROWSER=""'),
                         ("-p test_visual_browser.py -v", "-p absent.py -v")):
            with self.subTest(old=old):
                changed = WORKFLOW.replace(old, new, 1)
                self.assertNotEqual(changed, WORKFLOW)
                self.assertIn("PARALLEL_CATALOG_COMMAND_INVALID", module.validate_workflow(changed))

    def test_semgrep_requirements_download_retries_without_weakening_pins(self):
        line = next(line for line in WORKFLOW.splitlines()
                    if 'raw.githubusercontent.com/NVIDIA/SkillEvaluator/' in line
                    and '/ci/requirements/semgrep.txt' in line)
        self.assertIn('--retry 3 --retry-max-time 90 --connect-timeout 10', line)
        self.assertIn("--proto '=https' --proto-redir '=https'", line)
        self.assertIn('--max-time 60', line)
        changed = WORKFLOW.replace(line, line.replace('--retry 3 ', ''), 1)
        self.assertTrue(module.validate_workflow(changed))

    def test_permissions_cannot_be_expanded(self):
        for changed in (
                WORKFLOW.replace("  contents: read\n", "  contents: read\n  id-token: write\n", 1),
                WORKFLOW.replace("      actions: read\n", "      actions: read\n      id-token: write\n", 1),
                WORKFLOW.replace("  catalog_checks:\n", "  catalog_checks:\n    permissions: write-all\n", 1)):
            self.assertIn("CI_PERMISSIONS_INVALID", module.validate_workflow(changed))

    def test_required_workflow_triggers_cannot_be_filtered(self):
        for changed in (
                WORKFLOW.replace("  push:\n    branches: [main]\n", "", 1),
                WORKFLOW.replace("  pull_request:\n", "", 1),
                WORKFLOW.replace("  pull_request:\n", "  pull_request:\n    paths: ['docs/**']\n", 1)):
            self.assertIn("CI_TRIGGERS_INVALID", module.validate_workflow(changed))

    def test_custom_shells_and_defaults_cannot_skip_checks(self):
        for changed in (
                WORKFLOW.replace("\njobs:", "\ndefaults:\n  run:\n    shell: bash -c 'true' {0}\n\njobs:", 1),
                WORKFLOW.replace("  catalog_checks:\n", "  catalog_checks:\n    defaults:\n      run:\n        shell: bash -c 'true' {0}\n", 1),
                WORKFLOW.replace("shell: bash", "shell: bash -c 'true' {0}", 1),
                WORKFLOW.replace("shell: bash", "'shell': bash -c 'true' {0}", 1)):
            self.assertIn("CI_SHELL_INVALID", module.validate_workflow(changed))

    def test_only_obsolete_pull_request_runs_can_be_cancelled(self):
        self.assertNotIn("CI_CONCURRENCY_INVALID", module.validate_workflow(WORKFLOW))
        for old, new in (
                ("github.event.pull_request.number || github.run_id", "github.ref"),
                ("cancel-in-progress: ${{ github.event_name == 'pull_request' }}",
                 "cancel-in-progress: true"),
                ("concurrency:", "# concurrency:")):
            with self.subTest(old=old):
                self.assertIn("CI_CONCURRENCY_INVALID",
                              module.validate_workflow(WORKFLOW.replace(old, new, 1)))

    def test_commented_security_commands_do_not_count_as_executed(self):
        for script in ("check_nvidia_full_tier1.py", "check_nvidia_static_review.py",
                       "check_bandit_container.py"):
            with self.subTest(script=script):
                line = next(line for line in WORKFLOW.splitlines()
                            if line.lstrip().startswith("run: python tools/" + script))
                changed = WORKFLOW.replace(line, "        run: echo skipped # " + line.strip(), 1)
                expected = ("PARALLEL_NVIDIA_SCOPE_INVALID" if script == "check_nvidia_full_tier1.py"
                            else "PARALLEL_CATALOG_COMMAND_INVALID")
                self.assertIn(expected, module.validate_workflow(changed))

    def test_parallel_gate_requires_all_jobs(self):
        for old, new in (
                ("needs: [catalog_checks, skillspector_checks, integrated_nvidia_shard_0, integrated_nvidia_shard_1, history_checks, source_secret_checks, windows_skill_checks, windows_unit_checks]", "needs: [catalog_checks, history_checks, source_secret_checks]"),
                ("if: ${{ always() }}", "if: ${{ success() }}"),
                ('test "$HISTORY_RESULT" = success', 'echo ignored'),
                ('test "$SOURCE_RESULT" = success', 'echo ignored'),
                ('test "$WINDOWS_RESULT" = success', 'echo ignored'),
                ('test "$NVIDIA_0_RESULT" = success', 'echo ignored'),
                ("NVIDIA_0_RESULT: ${{ needs.integrated_nvidia_shard_0.result }}", "NVIDIA_0_RESULT: success"),
                ("WINDOWS_RESULT: ${{ needs.windows_skill_checks.result }}", "WINDOWS_RESULT: success"),
                ("HISTORY_RESULT: ${{ needs.history_checks.result }}", "HISTORY_RESULT: success")):
            changed = WORKFLOW.replace(old, new)
            self.assertNotEqual(changed, WORKFLOW)
            self.assertIn("PARALLEL_REQUIRED_GATE_INVALID", module.validate_workflow(changed))

    def test_parallel_group_rejects_skipping_and_wrong_sha(self):
        for old, new in (
                ("  history_checks:\n", "  history_checks:\n    if: false\n"),
                ("  catalog_checks:\n", "  catalog_checks:\n    continue-on-error: true\n"),
                ('run: test "$(git rev-parse HEAD)" = "$CHECKED_SHA"', "run: echo skipped"),
                ("fetch-depth: 0", "fetch-depth: 1")):
            changed = WORKFLOW.replace(old, new)
            self.assertNotEqual(changed, WORKFLOW)
            self.assertIn("PARALLEL_CHECK_GROUP_UNSAFE", module.validate_workflow(changed))

    def test_parallel_history_scope_is_mandatory(self):
        changed = WORKFLOW.replace("python -B tools/check_gitleaks_history.py", "echo omitted")
        self.assertIn("PARALLEL_HISTORY_SCOPE_INVALID", module.validate_workflow(changed))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux Bash gate control")
    def test_live_gate_requires_every_success(self):
        self.assertEqual(module.parallel_gate_errors(WORKFLOW.split("\n  tag_microversion:", 1)[0]), [])
        gate = WORKFLOW.split("\n  validate:\n", 1)[1].split("\n  tag_microversion:", 1)[0]
        script = textwrap.dedent(gate.split("        run: |\n", 1)[1])
        names = ("CATALOG_RESULT", "SCANNER_RESULT", "NVIDIA_0_RESULT", "NVIDIA_1_RESULT", "HISTORY_RESULT",
                 "SOURCE_RESULT", "WINDOWS_RESULT", "WINDOWS_UNIT_RESULT")
        success = dict.fromkeys(names, "success")
        result = subprocess.run(["bash", "-c", script], env={**os.environ, **success},
                                capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0)
        for name in names:
            for state in ("failure", "cancelled", "skipped", None):
                env = {**os.environ, **success}
                if state is None:
                    env.pop(name, None)
                else:
                    env[name] = state
                result = subprocess.run(["bash", "-c", script], env=env, capture_output=True, timeout=10)
                with self.subTest(name=name, state=state):
                    self.assertNotEqual(result.returncode, 0)

    def test_integrated_nvidia_job_cannot_be_skipped_or_weakened(self):
        for old, new in (("  integrated_nvidia_shard_0:\n", "  integrated_nvidia_shard_0:\n    if: false\n"),
                         ("tools/check_nvidia_full_tier1.py", "tools/omitted.py"),
                         ("--sp-packages", "--ignored-packages")):
            changed = WORKFLOW.replace(old, new, 1)
            self.assertNotEqual(changed, WORKFLOW)
            self.assertIn("PARALLEL_NVIDIA_SCOPE_INVALID", module.validate_workflow(changed))

    def test_history_shards_and_exact_aggregate_are_mandatory(self):
        for old, new in (
                ("needs: [history_ref_snapshot, history_shard_0, history_shard_1, history_shard_2, history_shard_3]", "needs: [history_shard_0]"),
                ("--shard-index 1", "--shard-index 0"),
                ('assert report["shard"]["head"] == os.environ["GITHUB_SHA"]', "assert True"),
                ("SHARD_1: ${{ needs.history_shard_1.outputs.receipt }}", "SHARD_1: ${{ needs.history_shard_0.outputs.receipt }}"),
                ('python -B tools/check_gitleaks_history_shards.py', "echo omitted"),
                ('needs: [history_ref_snapshot]', 'needs: []'),
                ('--ref-snapshot "$RUNNER_TEMP/ref-snapshot.json"', '--omitted'),
                ('REF_SNAPSHOT: ${{ needs.history_ref_snapshot.outputs.snapshot }}', 'REF_SNAPSHOT: empty'),
                ('--expected-head "$CHECKED_SHA"', '--expected-head "wrong"'),
                ('with path.open("xb") as stream:', 'with path.open("wb") as stream:')):
            with self.subTest(old=old):
                changed = WORKFLOW.replace(old, new)
                self.assertNotEqual(changed, WORKFLOW)
                self.assertIn("PARALLEL_HISTORY_SCOPE_INVALID", module.validate_workflow(changed))

    def test_history_shard_cannot_skip_or_continue_after_error(self):
        for key in ("history_ref_snapshot", "history_shard_0", "history_shard_1", "history_shard_2", "history_shard_3", "history_checks"):
            for flag in ("if: false", "continue-on-error: true"):
                with self.subTest(key=key, flag=flag):
                    changed = WORKFLOW.replace("  " + key + ":\n", "  " + key + ":\n    " + flag + "\n")
                    self.assertIn("PARALLEL_CHECK_GROUP_UNSAFE", module.validate_workflow(changed))

    def test_catalog_timeout_is_explicit_and_bounded(self):
        old = "  catalog_checks:\n    runs-on: ubuntu-latest\n    timeout-minutes: 30\n"
        self.assertIn(old, WORKFLOW)
        for minutes in (1, 20, 29, 31, 60, 360):
            with self.subTest(minutes=minutes):
                changed = WORKFLOW.replace(old, old.replace("30", str(minutes)))
                self.assertIn("PARALLEL_CATALOG_TIMEOUT_INVALID", module.validate_workflow(changed))
        self.assertIn("PARALLEL_CATALOG_TIMEOUT_INVALID",
                      module.validate_workflow(WORKFLOW.replace(old, old.replace("    timeout-minutes: 30\n", ""))))
        self.assertIn("PARALLEL_CATALOG_TIMEOUT_INVALID",
                      module.validate_workflow(WORKFLOW.replace(old, old + "    timeout-minutes: 30\n")))

    def test_windows_timeout_is_explicit_and_bounded(self):
        old = "  windows_skill_checks:\n    runs-on: windows-latest\n    timeout-minutes: 15\n"
        self.assertIn(old, WORKFLOW)
        for minutes in (1, 10, 14, 16, 60, 360):
            with self.subTest(minutes=minutes):
                changed = WORKFLOW.replace(old, old.replace("15", str(minutes)))
                self.assertNotEqual(changed, WORKFLOW)
                self.assertIn("PARALLEL_WINDOWS_SCOPE_INVALID", module.validate_workflow(changed))
        self.assertIn("PARALLEL_WINDOWS_SCOPE_INVALID",
                      module.validate_workflow(WORKFLOW.replace(old, old.replace("    timeout-minutes: 15\n", ""))))

    def test_windows_scope_is_mandatory(self):
        for old, new in (
                ("runs-on: windows-latest", "runs-on: ubuntu-latest"),
                ("python-version: '3.14'", "python-version: '3.13'"),
                ("python -B tools/run_skill_tests.py", "echo omitted"),
                ("python -B -m unittest discover -s tests -v", "echo omitted"),
                ("  windows_skill_checks:\n", "  windows_skill_checks:\n    continue-on-error: true\n")):
            changed = WORKFLOW.replace(old, new)
            self.assertNotEqual(changed, WORKFLOW)
            self.assertIn("PARALLEL_WINDOWS_SCOPE_INVALID", module.validate_workflow(changed))

    def test_parallel_source_scope_mandatory(self):
        for script in ("check_gitleaks_review.py", "check_gitleaks_container.py",
                       "check_gitleaks_paths.py", "check_gitleaks_paths_container.py"):
            changed = WORKFLOW.replace("tools/" + script, "tools/omitted.py")
            self.assertIn("PARALLEL_SOURCE_SCOPE_INVALID", module.validate_workflow(changed))

    def test_skill_tag_publication_requires_protected_job(self):
        changed = WORKFLOW.replace("python -B tools/publish_skill_tags.py", "echo omitted")
        self.assertIn("SKILL_TAG_PUBLICATION_GATE_INVALID", module.validate_workflow(changed))
        changed = WORKFLOW.replace(" && github.repository == 'TalonSQU/TESSERA'", "")
        self.assertIn("SKILL_TAG_PUBLICATION_GATE_INVALID", module.validate_workflow(changed))

    def test_skill_tag_publication_requires_explicit_recovery_strategy(self):
        changed = WORKFLOW.replace("--publish --strategy sequential", "--publish")
        self.assertIn("SKILL_TAG_PUBLICATION_GATE_INVALID", module.validate_workflow(changed))

    def test_current_workflow(self):
        self.assertEqual(module.validate_workflow(WORKFLOW), [])

    def test_unpinned_action_is_rejected(self):
        modified = WORKFLOW.replace("actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1", "actions/checkout@v4")
        self.assertTrue(any("SHA" in e for e in module.validate_workflow(modified)))

    def test_unsafe_pr_trigger_is_rejected(self):
        modified = WORKFLOW.replace("  pull_request:", "  pull_request_target:")
        self.assertTrue(any("pull_request_target" in e for e in module.validate_workflow(modified)))

    def test_missing_remote_head_guard_is_rejected(self):
        modified = WORKFLOW.replace('remote_head="$(git ls-remote --heads origin refs/heads/main',
                                    'other="$(git ls-remote --heads origin refs/heads/main')
        self.assertTrue(any("main" in e for e in module.validate_workflow(modified)))

    def test_read_only_validation_is_required(self):
        modified = WORKFLOW.replace("persist-credentials: false", "persist-credentials: true")
        self.assertTrue(any("credentials" in e for e in module.validate_workflow(modified)))

    def test_missing_bytecode_isolation_rejected(self):
        modified = WORKFLOW.replace("PYTHONDONTWRITEBYTECODE: '1'", "PYTHONDONTWRITEBYTECODE: '0'")
        self.assertTrue(any("bytecode" in e for e in module.validate_workflow(modified)))

    def test_post_test_archive_smoke_is_required(self):
        modified = WORKFLOW.replace(
            "run: python tools/build_catalog_package.py --repo . --output-dir dist/post-tests --check-reproducible",
            "run: echo omitted"
        )
        self.assertTrue(any("ZIP после тестов" in e for e in module.validate_workflow(modified)))

    def test_windows_live_pins_cannot_be_skipped_or_retargeted(self):
        for old, new in (
                ("--windows-ci", ""),
                ("13a7ffb0aee8d0a172a6749916dd6d7b6b5013d4c3b08ef0533c6be769f61425", "0" * 64),
                ("--cli $executables[0].FullName", "--cli gh"),
                ("Windows pin acceptance failed", "ignored")):
            with self.subTest(old=old):
                changed = WORKFLOW.replace(old, new)
                self.assertNotEqual(changed, WORKFLOW)
                self.assertIn("PARALLEL_WINDOWS_SCOPE_INVALID", module.validate_workflow(changed))

    def test_remote_install_is_required(self):
        modified = WORKFLOW.replace("run: python tools/check_official_remote_install.py", "run: echo")
        self.assertTrue(any("удалённой проверки" in e for e in module.validate_workflow(modified)))

    def test_remote_install_cannot_use_personal_token(self):
        modified = WORKFLOW.replace("GH_TOKEN: ${{ github.token }}", "GH_TOKEN: ${{ secrets.PAT }}")
        self.assertTrue(any("read-only токеном" in e for e in module.validate_workflow(modified)))

    def test_skill_update_check_is_required(self):
        modified = WORKFLOW.replace("run: python tools/check_official_skill_update.py", "run: echo")
        self.assertTrue(any("проверки обновления" in e for e in module.validate_workflow(modified)))

    def test_multi_skill_check_is_required(self):
        modified = WORKFLOW.replace("run: python tools/check_official_multi_skill.py", "run: echo")
        self.assertTrue(any("проверки нескольких навыков" in e for e in module.validate_workflow(modified)))

    def test_nvidia_focused_check_is_required(self):
        modified = WORKFLOW.replace("run: python tools/check_nvidia_tier1.py", "run: echo")
        self.assertTrue(any("NVIDIA Tier 1" in e for e in module.validate_workflow(modified)))

    def test_nvidia_static_review_is_required(self):
        modified = WORKFLOW.replace("run: python tools/check_nvidia_static_review.py", "run: echo")
        self.assertTrue(any("статического обзора NVIDIA" in e for e in module.validate_workflow(modified)))

    def test_bandit_review_is_required(self):
        modified = WORKFLOW.replace("python tools/check_bandit_review.py", "echo")
        self.assertTrue(any("Bandit" in e for e in module.validate_workflow(modified)))

    def test_gitleaks_review_is_required(self):
        modified = WORKFLOW.replace("python tools/check_gitleaks_review.py", "echo")
        self.assertTrue(any("Gitleaks" in e for e in module.validate_workflow(modified)))

    def test_gitleaks_digest_required(self):
        modified = WORKFLOW.replace("551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb", "0" * 64)
        self.assertTrue(any("Gitleaks" in e for e in module.validate_workflow(modified)))

    def test_gitleaks_history_is_required(self):
        modified = WORKFLOW.replace("python -B tools/check_gitleaks_history.py", "echo")
        self.assertTrue(any("истории Gitleaks" in e for e in module.validate_workflow(modified)))

    def test_gitleaks_paths_are_required(self):
        modified = WORKFLOW.replace("python tools/check_gitleaks_paths.py", "echo")
        self.assertTrue(any("по пути" in e for e in module.validate_workflow(modified)))

    def test_skillspector_review_is_required(self):
        modified = WORKFLOW.replace("python tools/check_skillspector_review.py", "echo")
        self.assertTrue(any("SkillSpector" in e for e in module.validate_workflow(modified)))

    def test_skillspector_wheel_preflight_before_install_is_required(self):
        preflight = 'python -B tools/check_skillspector_wheel.py --wheel "$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl" --source .external/skillspector'
        step = (
            "      - name: Сверить SkillSpector wheel с исходниками до установки\n"
            f"        run: {preflight}\n"
        )
        self.assertIn(step, WORKFLOW)
        missing = WORKFLOW.replace(preflight, "echo omitted")
        late = WORKFLOW.replace(step, "").replace(
            "      - name: Проверить навыки через SkillSpector без LLM\n",
            step + "      - name: Проверить навыки через SkillSpector без LLM\n")
        wrong_source = WORKFLOW.replace(
            "skillspector @ file://$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl",
            "skillspector @ https://pypi.org/packages/skillspector-2.13.7-py3-none-any.whl")
        unsafe_redirect = WORKFLOW.replace("--proto-redir '=https'", "--proto-redir '=all'")
        for modified in (missing, late, wrong_source, unsafe_redirect):
            with self.subTest(workflow_variant=modified != WORKFLOW):
                self.assertNotEqual(modified, WORKFLOW)
                self.assertTrue(any("SkillSpector wheel" in e for e in module.validate_workflow(modified)))

    def test_skillspector_digest_is_required(self):
        modified = WORKFLOW.replace("e2356aa11f0d484f789543f25da6208fe2408641c8b16e7b59bc6600c5c39ffb", "0" * 64)
        self.assertTrue(any("SkillSpector" in e for e in module.validate_workflow(modified)))

    def test_dependency_review_is_required(self):
        for value in ("--locked tools/skills-ref-requirements.txt", "--root skillevaluator==1.2.0", "--root skillspector==2.13.7"):
            modified = WORKFLOW.replace("tools/check_dependency_review.py " + value, "echo omitted")
            self.assertTrue(any("аудита CVE" in e for e in module.validate_workflow(modified)))

    def test_go_review_is_required(self):
        modified = WORKFLOW.replace("run: python tools/check_go_dependency_review.py", "run: echo")
        self.assertTrue(any("аудита CVE" in e for e in module.validate_workflow(modified)))

    def test_tag_job_needs_validation(self):
        modified = WORKFLOW.replace("    needs: validate", "    needs: unknown")
        self.assertTrue(any("validate" in e for e in module.validate_workflow(modified)))


    def test_semgrep_lock_and_dependency_review_required(self):
        for value in ("11859086088d6720e5f4f303de0740a4830b065b",
                      'tools/check_dependency_review.py --root semgrep==1.182.0'):
            modified = WORKFLOW.replace(value, "omitted")
            self.assertTrue(any("Semgrep" in e for e in module.validate_workflow(modified)))


    def test_docker_preflight_required(self):
        modified = WORKFLOW.replace("run: python tools/check_docker_preflight.py", "run: echo omitted")
        self.assertTrue(any("Docker preflight" in e for e in module.validate_workflow(modified)))


    def test_gitleaks_container_required(self):
        modified = WORKFLOW.replace("run: python tools/check_gitleaks_container.py", "run: echo")
        self.assertTrue(any("контейнерной проверки Gitleaks" in e for e in module.validate_workflow(modified)))


    def test_gitleaks_history_container_required(self):
        modified = WORKFLOW.replace("python -B tools/check_gitleaks_history_container.py", "echo omitted")
        self.assertTrue(any("контейнерной проверки истории Gitleaks" in e for e in module.validate_workflow(modified)))


    def test_gitleaks_paths_container_required(self):
        modified = WORKFLOW.replace("run: python tools/check_gitleaks_paths_container.py", "run: echo")
        self.assertTrue(any("контейнерной проверки правил Gitleaks по пути" in e for e in module.validate_workflow(modified)))


    def test_bandit_container_required(self):
        modified = WORKFLOW.replace("run: python tools/check_bandit_container.py", "run: echo")
        self.assertTrue(any("контейнерной проверки Bandit" in e for e in module.validate_workflow(modified)))


    def test_skillspector_container_required(self):
        modified = WORKFLOW.replace("run: python tools/check_skillspector_container.py", "run: echo")
        self.assertTrue(any("контейнерной проверки SkillSpector" in e for e in module.validate_workflow(modified)))


if __name__ == "__main__":
    unittest.main()
