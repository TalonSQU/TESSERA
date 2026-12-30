#!/usr/bin/env python3
"""Проверяет защитные требования к workflow TESSERA без сетевых запросов."""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]


# Required status check retains its public name; every group must succeed.
PARALLEL_GATE = '  validate:\n    name: validate\n    needs: [catalog_checks, skillspector_checks, integrated_nvidia_checks, history_checks, source_secret_checks, windows_skill_checks]\n    if: ${{ always() }}\n    runs-on: ubuntu-latest\n    timeout-minutes: 2\n    steps:\n      - name: Подтвердить все обязательные группы\n        env:\n          CATALOG_RESULT: ${{ needs.catalog_checks.result }}\n          SCANNER_RESULT: ${{ needs.skillspector_checks.result }}\n          NVIDIA_RESULT: ${{ needs.integrated_nvidia_checks.result }}\n          HISTORY_RESULT: ${{ needs.history_checks.result }}\n          SOURCE_RESULT: ${{ needs.source_secret_checks.result }}\n          WINDOWS_RESULT: ${{ needs.windows_skill_checks.result }}\n        shell: bash\n        run: |\n          set -euo pipefail\n          test "$CATALOG_RESULT" = success\n          test "$SCANNER_RESULT" = success\n          test "$NVIDIA_RESULT" = success\n          test "$HISTORY_RESULT" = success\n          test "$SOURCE_RESULT" = success\n          test "$WINDOWS_RESULT" = success'

WINDOWS_GROUP = "  windows_skill_checks:\n    runs-on: windows-latest\n    timeout-minutes: 15\n    env:\n      PYTHONDONTWRITEBYTECODE: '1'\n    steps:\n      - name: Получить исходники для Windows\n        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1 (node24)\n        with:\n          fetch-depth: 0\n          persist-credentials: false\n      - name: Настроить Python 3.14\n        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0 (node24)\n        with:\n          python-version: '3.14'\n      - name: Проверить точный SHA и среду Windows\n        shell: pwsh\n        env:\n          CHECKED_SHA: ${{ github.sha }}\n        run: |\n          $actual = git rev-parse HEAD\n          if ($LASTEXITCODE -ne 0 -or $actual -ne $env:CHECKED_SHA) { throw 'SHA mismatch' }\n          python -B -c \"import sys; assert sys.platform == 'win32' and sys.version_info[:2] == (3,14); print(sys.version)\"\n          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }\n      - name: Запустить тесты всех навыков на Windows\n        run: python -B tools/run_skill_tests.py\n      - name: Запустить полный unit suite каталога на Windows\n        run: python -B -m unittest discover -s tests -v\n      - name: Проверить реальные pins и lockfile на Windows\n        shell: pwsh\n        env:\n          GH_TOKEN: ${{ github.token }}\n        run: |\n          $ErrorActionPreference = 'Stop'\n          $stage = Join-Path $env:RUNNER_TEMP 'tessera-gh-windows-2.106.1'\n          if (Test-Path -LiteralPath $stage) { throw 'Fixture directory already exists' }\n          New-Item -ItemType Directory -Path $stage | Out-Null\n          try {\n            $archive = Join-Path $stage 'gh.zip'\n            curl.exe --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 120 --proto '=https' --proto-redir '=https' --output $archive https://github.com/cli/cli/releases/download/v2.106.1/gh_2.106.1_windows_amd64.zip\n            if ($LASTEXITCODE -ne 0) { throw 'gh download failed' }\n            if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne '13a7ffb0aee8d0a172a6749916dd6d7b6b5013d4c3b08ef0533c6be769f61425') { throw 'gh archive hash mismatch' }\n            $expanded = Join-Path $stage 'expanded'\n            Expand-Archive -LiteralPath $archive -DestinationPath $expanded\n            $executables = @(Get-ChildItem -LiteralPath $expanded -Filter gh.exe -Recurse -File)\n            if ($executables.Count -ne 1) { throw 'Unexpected gh archive layout' }\n            python -B tools/check_official_catalog_pins.py --repo . --cli $executables[0].FullName --windows-ci\n            if ($LASTEXITCODE -ne 0) { throw 'Windows pin acceptance failed' }\n          } finally {\n            Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction Stop\n          }\n"
CHECKED_SHA_STEP = "      - name: Проверить точный SHA кандидата\n        env:\n          CHECKED_SHA: ${{ github.sha }}\n        run: test \"$(git rev-parse HEAD)\" = \"$CHECKED_SHA\"\n"
DOCKER_STEP = "      - name: Проверить живой Linux Docker preflight\n        run: python tools/check_docker_preflight.py\n"
GITLEAKS_DOWNLOAD = "      - name: Скачать и проверить официальный Gitleaks 8.30.1\n        shell: bash\n        run: |\n          set -euo pipefail\n          umask 077\n          archive=\"$RUNNER_TEMP/gitleaks_8.30.1_linux_x64.tar.gz\"\n          curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 120 \\\n            --proto '=https' --tlsv1.2 --output \"$archive\" \\\n            https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz\n          echo \"551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  $archive\" | sha256sum --check --\n          tar --extract --gzip --to-stdout --file \"$archive\" gitleaks > \"$RUNNER_TEMP/gitleaks-8.30.1\"\n          chmod 700 \"$RUNNER_TEMP/gitleaks-8.30.1\"\n"
# Mandatory exact pilot-derived job bodies.
HISTORY_SNAPSHOT_GROUP = r"""
  history_ref_snapshot:
    runs-on: ubuntu-latest
    timeout-minutes: 5
    env:
      PYTHONDONTWRITEBYTECODE: '1'
    outputs:
      snapshot: ${{ steps.freeze.outputs.snapshot }}
    steps:
      - name: Получить исходники и историю Git
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1 (node24)
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Настроить Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0 (node24)
        with:
          python-version: '3.13'
      - name: Зафиксировать все наблюдаемые корни истории
        id: freeze
        shell: bash
        env:
          CHECKED_SHA: ${{ github.sha }}
        run: |
          set -euo pipefail
          umask 077
          python -B tools/history_ref_witness.py --repo . --expected-head "$CHECKED_SHA" > "$RUNNER_TEMP/ref-snapshot.json"
          echo "snapshot=$(cat "$RUNNER_TEMP/ref-snapshot.json")" >> "$GITHUB_OUTPUT"
""".strip("\n")
HISTORY_SHARD_TEMPLATE = r"""
  history_shard_@INDEX@:
    needs: [history_ref_snapshot]
    runs-on: ubuntu-latest
    timeout-minutes: 28
    env:
      PYTHONDONTWRITEBYTECODE: '1'
    outputs:
      receipt: ${{ steps.report.outputs.receipt }}
    steps:
      - name: Получить исходники и историю Git
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1 (node24)
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Настроить Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0 (node24)
        with:
          python-version: '3.13'
      - name: Проверить точный SHA кандидата
        env:
          CHECKED_SHA: ${{ github.sha }}
        run: test "$(git rev-parse HEAD)" = "$CHECKED_SHA"
      - name: Проверить живой Linux Docker preflight
        run: python tools/check_docker_preflight.py

      - name: Скачать и проверить официальный Gitleaks 8.30.1
        shell: bash
        run: |
          set -euo pipefail
          umask 077
          archive="$RUNNER_TEMP/gitleaks_8.30.1_linux_x64.tar.gz"
          curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 120 \
            --proto '=https' --tlsv1.2 --output "$archive" \
            https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
          echo "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  $archive" | sha256sum --check --
          tar --extract --gzip --to-stdout --file "$archive" gitleaks > "$RUNNER_TEMP/gitleaks-8.30.1"
          chmod 700 "$RUNNER_TEMP/gitleaks-8.30.1"
      - name: Проверить offline регрессии истории
        run: python -B -m unittest discover -s tests -p 'test_gitleaks_history*.py' -v
      - name: Проверить часть @INDEX@ на host и Docker
        shell: bash
        env:
          REF_SNAPSHOT: ${{ needs.history_ref_snapshot.outputs.snapshot }}
        run: |
          set -euo pipefail
          umask 077
          printf '%s' "$REF_SNAPSHOT" > "$RUNNER_TEMP/ref-snapshot.json"
          python -B tools/check_gitleaks_history.py --repo . --ref-snapshot "$RUNNER_TEMP/ref-snapshot.json" --cli "$RUNNER_TEMP/gitleaks-8.30.1" --shard-count 4 --shard-index @INDEX@ > "$RUNNER_TEMP/shard-host.jsonl"
          python -B tools/check_gitleaks_history_container.py --repo . --ref-snapshot "$RUNNER_TEMP/ref-snapshot.json" --cli "$RUNNER_TEMP/gitleaks-8.30.1" --host-report "$RUNNER_TEMP/shard-host.jsonl" --shard-count 4 --shard-index @INDEX@ > "$RUNNER_TEMP/shard-container.jsonl"
      - name: Передать ограниченный отчёт внутри текущего run
        id: report
        shell: bash
        run: |
          set -euo pipefail
          python -B - <<'PY'
          import json, os, pathlib, sys
          sys.path.insert(0, "tools")
          import check_gitleaks_history_shards as shards
          report = shards.read_report(pathlib.Path(os.environ["RUNNER_TEMP"]) / "shard-container.jsonl")
          assert report["shard"]["index"] == @INDEX@
          assert report["shard"]["head"] == os.environ["GITHUB_SHA"]
          payload = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)
          assert len(payload.encode("ascii")) <= 32768 and "\n" not in payload and "\r" not in payload
          with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
              stream.write("receipt=" + payload + "\n")
          PY
""".strip("\n")
HISTORY_AGGREGATE_GROUP = r"""
  history_checks:
    needs: [history_ref_snapshot, history_shard_0, history_shard_1, history_shard_2, history_shard_3]
    runs-on: ubuntu-latest
    timeout-minutes: 5
    env:
      PYTHONDONTWRITEBYTECODE: '1'
    steps:
      - name: Получить исходники и историю Git
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1 (node24)
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Настроить Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0 (node24)
        with:
          python-version: '3.13'
      - name: Проверить точный SHA кандидата
        env:
          CHECKED_SHA: ${{ github.sha }}
        run: test "$(git rev-parse HEAD)" = "$CHECKED_SHA"
      - name: Независимо сверить четыре части с полным снимком
        shell: bash
        env:
          REF_SNAPSHOT: ${{ needs.history_ref_snapshot.outputs.snapshot }}
          SHARD_0: ${{ needs.history_shard_0.outputs.receipt }}
          SHARD_1: ${{ needs.history_shard_1.outputs.receipt }}
          SHARD_2: ${{ needs.history_shard_2.outputs.receipt }}
          SHARD_3: ${{ needs.history_shard_3.outputs.receipt }}
          CHECKED_SHA: ${{ github.sha }}
        run: |
          set -euo pipefail
          umask 077
          printf '%s' "$REF_SNAPSHOT" > "$RUNNER_TEMP/ref-snapshot.json"
          python -B - <<'PY'
          import os, pathlib
          for index in range(4):
              data = os.environ["SHARD_" + str(index)].encode("ascii")
              assert 0 < len(data) <= 32768 and b"\n" not in data and b"\r" not in data
              path = pathlib.Path(os.environ["RUNNER_TEMP"]) / ("receipt-" + str(index) + ".jsonl")
              with path.open("xb") as stream:
                  stream.write(b"GITLEAKS_HISTORY_SHARD_CONTAINER_PASS: " + data + b"\n")
          PY
          python -B tools/check_gitleaks_history_shards.py --shard-count 4 --repo . --ref-snapshot "$RUNNER_TEMP/ref-snapshot.json" --expected-head "$CHECKED_SHA" \
            --report "$RUNNER_TEMP/receipt-0.jsonl" --report "$RUNNER_TEMP/receipt-1.jsonl" --report "$RUNNER_TEMP/receipt-2.jsonl" --report "$RUNNER_TEMP/receipt-3.jsonl"
""".strip("\n")


def history_group(index):
    return HISTORY_SHARD_TEMPLATE.replace("@INDEX@", str(index))

SOURCE_STEPS = "      - name: Проверить отслеживаемые текстовые файлы Gitleaks\n        shell: bash\n        run: |\n          set -euo pipefail\n          umask 077\n          python tools/check_gitleaks_review.py --repo . --cli \"$RUNNER_TEMP/gitleaks-8.30.1\" > \"$RUNNER_TEMP/gitleaks-host-report.jsonl\"\n      - name: Сопоставить изолированный Gitleaks с проверкой хоста\n        run: python tools/check_gitleaks_container.py --repo . --cli \"$RUNNER_TEMP/gitleaks-8.30.1\" --host-report \"$RUNNER_TEMP/gitleaks-host-report.jsonl\"\n\n      - name: Проверить пять правил Gitleaks, зависящих от имени файла\n        shell: bash\n        run: |\n          set -euo pipefail\n          umask 077\n          python tools/check_gitleaks_paths.py --repo . --cli \"$RUNNER_TEMP/gitleaks-8.30.1\" > \"$RUNNER_TEMP/gitleaks-path-host.jsonl\"\n      - name: Сопоставить изолированную проверку правил Gitleaks по пути\n        run: python tools/check_gitleaks_paths_container.py --repo . --cli \"$RUNNER_TEMP/gitleaks-8.30.1\" --host-report \"$RUNNER_TEMP/gitleaks-path-host.jsonl\"\n"


# Exact standalone scanner setup and host/container parity contract.
SCANNER_GROUP = r"""
  skillspector_checks:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      PYTHONDONTWRITEBYTECODE: '1'
    steps:
      - name: Получить исходники и историю Git
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1 (node24)
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Настроить Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0 (node24)
        with:
          python-version: '3.13'
      - name: Проверить точный SHA кандидата
        env:
          CHECKED_SHA: ${{ github.sha }}
        run: test "$(git rev-parse HEAD)" = "$CHECKED_SHA"
      - name: Проверить живой Linux Docker preflight
        run: python tools/check_docker_preflight.py

      - name: Установить закреплённый NVIDIA SkillEvaluator Tier 1 в отдельное окружение
        shell: bash
        run: |
          set -euo pipefail
          python -m venv "$RUNNER_TEMP/nvidia-tier1"
          "$RUNNER_TEMP/nvidia-tier1/bin/python" -m pip --isolated install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes -r tools/nvidia-tier1-requirements.txt
          "$RUNNER_TEMP/nvidia-tier1/bin/python" -m pip check
      - name: Получить закреплённый источник SkillSpector 2.13.7
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1 (node24)
        with:
          repository: NVIDIA/SkillSpector
          ref: c323ad4c43e3c8f2de051572cc25b2711d11e648
          path: .external/skillspector
          fetch-depth: 1
          persist-credentials: false
      - name: Скачать официальный SkillSpector wheel без установки
        shell: bash
        run: |
          set -euo pipefail
          umask 077
          curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 120 \
            --proto '=https' --proto-redir '=https' --output "$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl" \
            https://github.com/NVIDIA/SkillSpector/releases/download/v2.13.7/skillspector-2.13.7-py3-none-any.whl
      - name: Сверить SkillSpector wheel с исходниками до установки
        run: python -B tools/check_skillspector_wheel.py --wheel "$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl" --source .external/skillspector
      - name: Установить SkillSpector из закреплённых wheel в отдельное окружение
        shell: bash
        run: |
          set -euo pipefail
          test "$(git -C .external/skillspector rev-parse HEAD)" = "c323ad4c43e3c8f2de051572cc25b2711d11e648"
          "$RUNNER_TEMP/nvidia-tier1/bin/uv" export --project .external/skillspector --frozen --offline --no-default-groups --no-emit-project --format requirements-txt --output-file "$RUNNER_TEMP/skillspector-requirements.txt"
          printf '\n%s\n' "skillspector @ file://$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl --hash=sha256:e2356aa11f0d484f789543f25da6208fe2408641c8b16e7b59bc6600c5c39ffb" >> "$RUNNER_TEMP/skillspector-requirements.txt"
          python -m venv "$RUNNER_TEMP/skillspector"
          "$RUNNER_TEMP/skillspector/bin/python" -m pip --isolated install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes -r "$RUNNER_TEMP/skillspector-requirements.txt"
          "$RUNNER_TEMP/skillspector/bin/python" -m pip check
      - name: Проверить навыки через SkillSpector без LLM
        shell: bash
        run: |
          set -euo pipefail
          umask 077
          python tools/check_skillspector_review.py --repo . --cli "$RUNNER_TEMP/skillspector/bin/skillspector" > "$RUNNER_TEMP/skillspector-host.jsonl"
      - name: Сопоставить изолированный SkillSpector с проверкой хоста
        run: python tools/check_skillspector_container.py --repo . --packages "$RUNNER_TEMP/skillspector/lib/python3.13/site-packages" --host-report "$RUNNER_TEMP/skillspector-host.jsonl"

"""


INTEGRATED_GROUP = r"""
  integrated_nvidia_checks:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    env:
      PYTHONDONTWRITEBYTECODE: '1'
    steps:
      - name: Получить исходники и историю Git
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1 (node24)
        with:
          fetch-depth: 0
          persist-credentials: false
      - name: Настроить Python
        uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0 (node24)
        with:
          python-version: '3.13'
      - name: Проверить точный SHA кандидата
        env:
          CHECKED_SHA: ${{ github.sha }}
        run: test "$(git rev-parse HEAD)" = "$CHECKED_SHA"
      - name: Проверить живой Linux Docker preflight
        run: python tools/check_docker_preflight.py

      - name: Установить закреплённый NVIDIA SkillEvaluator Tier 1 в отдельное окружение
        shell: bash
        run: |
          set -euo pipefail
          python -m venv "$RUNNER_TEMP/nvidia-tier1"
          "$RUNNER_TEMP/nvidia-tier1/bin/python" -m pip --isolated install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes -r tools/nvidia-tier1-requirements.txt
          "$RUNNER_TEMP/nvidia-tier1/bin/python" -m pip check
      - name: Получить закреплённый источник SkillSpector 2.13.7
        uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1 (node24)
        with:
          repository: NVIDIA/SkillSpector
          ref: c323ad4c43e3c8f2de051572cc25b2711d11e648
          path: .external/skillspector
          fetch-depth: 1
          persist-credentials: false
      - name: Скачать официальный SkillSpector wheel без установки
        shell: bash
        run: |
          set -euo pipefail
          umask 077
          curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 120 \
            --proto '=https' --proto-redir '=https' --output "$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl" \
            https://github.com/NVIDIA/SkillSpector/releases/download/v2.13.7/skillspector-2.13.7-py3-none-any.whl
      - name: Сверить SkillSpector wheel с исходниками до установки
        run: python -B tools/check_skillspector_wheel.py --wheel "$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl" --source .external/skillspector
      - name: Установить SkillSpector из закреплённых wheel в отдельное окружение
        shell: bash
        run: |
          set -euo pipefail
          test "$(git -C .external/skillspector rev-parse HEAD)" = "c323ad4c43e3c8f2de051572cc25b2711d11e648"
          "$RUNNER_TEMP/nvidia-tier1/bin/uv" export --project .external/skillspector --frozen --offline --no-default-groups --no-emit-project --format requirements-txt --output-file "$RUNNER_TEMP/skillspector-requirements.txt"
          printf '\n%s\n' "skillspector @ file://$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl --hash=sha256:e2356aa11f0d484f789543f25da6208fe2408641c8b16e7b59bc6600c5c39ffb" >> "$RUNNER_TEMP/skillspector-requirements.txt"
          python -m venv "$RUNNER_TEMP/skillspector"
          "$RUNNER_TEMP/skillspector/bin/python" -m pip --isolated install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes -r "$RUNNER_TEMP/skillspector-requirements.txt"
          "$RUNNER_TEMP/skillspector/bin/python" -m pip check
      - name: Установить минимальное закреплённое окружение Bandit
        shell: bash
        run: |
          set -euo pipefail
          python -m pip --isolated install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes --no-compile --target "$RUNNER_TEMP/bandit-isolated" -r tools/bandit-requirements.txt

      - name: Скачать и проверить официальный Gitleaks 8.30.1
        shell: bash
        run: |
          set -euo pipefail
          umask 077
          archive="$RUNNER_TEMP/gitleaks_8.30.1_linux_x64.tar.gz"
          curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 120 \
            --proto '=https' --tlsv1.2 --output "$archive" \
            https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
          echo "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  $archive" | sha256sum --check --
          tar --extract --gzip --to-stdout --file "$archive" gitleaks > "$RUNNER_TEMP/gitleaks-8.30.1"
          chmod 700 "$RUNNER_TEMP/gitleaks-8.30.1"

      - name: Установить закреплённый Semgrep в отдельное окружение
        shell: bash
        run: |
          set -euo pipefail
          curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --retry 3 --retry-max-time 90 --connect-timeout 10 --max-time 60 --output "$RUNNER_TEMP/semgrep-requirements.txt" "https://raw.githubusercontent.com/NVIDIA/SkillEvaluator/5625c2534bf266f810aea489ffbe69da0bb2645e/ci/requirements/semgrep.txt"
          test "$(git hash-object "$RUNNER_TEMP/semgrep-requirements.txt")" = "11859086088d6720e5f4f303de0740a4830b065b"
          python -m venv "$RUNNER_TEMP/semgrep"
          "$RUNNER_TEMP/semgrep/bin/python" -m pip --isolated install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes -r "$RUNNER_TEMP/semgrep-requirements.txt"
          "$RUNNER_TEMP/semgrep/bin/python" -m pip check

      - name: Проверить CVE и лицензии зависимостей Semgrep
        run: '"$RUNNER_TEMP/semgrep/bin/python" tools/check_dependency_review.py --root semgrep==1.182.0'

      - name: Выполнить интегрированный статический NVIDIA Tier 1 без LLM
        run: python tools/check_nvidia_full_tier1.py --repo . --cli "$RUNNER_TEMP/nvidia-tier1/bin/skillevaluator" --skillspector "$RUNNER_TEMP/skillspector/bin/skillspector" --bandit "$RUNNER_TEMP/nvidia-tier1/bin/bandit" --gitleaks "$RUNNER_TEMP/gitleaks-8.30.1" --semgrep "$RUNNER_TEMP/semgrep/bin/semgrep" --semgrep-rules "$RUNNER_TEMP/nvidia-tier1/lib/python3.13/site-packages/skillevaluator/config/semgrep_rules.yaml" --bandit-packages "$RUNNER_TEMP/bandit-isolated" --sp-packages "$RUNNER_TEMP/skillspector/lib/python3.13/site-packages"

      - name: Проверить CVE и лицензии зависимостей NVIDIA Tier 1
        run: '"$RUNNER_TEMP/nvidia-tier1/bin/python" tools/check_dependency_review.py --root skillevaluator==1.2.0 --source-commit 5625c2534bf266f810aea489ffbe69da0bb2645e'

      - name: Проверить CVE и лицензии зависимостей SkillSpector
        run: '"$RUNNER_TEMP/skillspector/bin/python" tools/check_dependency_review.py --root skillspector==2.13.7 --source-commit c323ad4c43e3c8f2de051572cc25b2711d11e648'
"""

# Require complete executable step blocks in the catalog job. Comments cannot substitute for commands.
CATALOG_SECURITY_STEPS = (
    "      - name: Проверить визуальный захват в установленном Chrome\n        shell: bash\n        run: |\n          set -euo pipefail\n          python -m venv \"$RUNNER_TEMP/visual-browser\"\n          py=\"$RUNNER_TEMP/visual-browser/bin/python\"\n          \"$py\" -m pip --isolated install --disable-pip-version-check --no-cache-dir --only-binary=:all: --require-hashes --index-url https://pypi.org/simple -r tools/visual-browser-requirements.txt\n          \"$py\" -m pip check\n          browser=\"$(readlink -f \"$(command -v google-chrome)\")\"\n          test -f \"$browser\" && test -x \"$browser\"\n          TESSERA_UI_BROWSER=\"$browser\" \"$py\" -B -m unittest discover -s skills/design-direction/tests -p test_visual_browser.py -v\n\n",
    (
        '      - name: Проверить отсутствие локальных путей\n'
        '        run: python tools/check_public_paths.py\n'
    ),
    (
        '      - name: Проверить наличие переводов\n'
        '        run: python tools/check_translations.py\n'
    ),
    (
        '      - name: Проверить микроверсию TESSERA\n'
        '        run: python tools/check_repository_version.py\n'
    ),
    (
        '      - name: Проверить каждый файл точного Git-снимка\n'
        '        run: python tools/check_release_inventory.py --repo .\n'
    ),
    (
        '      - name: Проверить план предварительных релизных проверок (без выполнения команд)\n'
        '        run: python core/release_preflight.py --repo . --version "$(cat VERSION)" --plan\n'
    ),
    (
        '      - name: Проверить безопасность конфигурации CI\n'
        '        run: python tools/check_workflow_security.py\n'
    ),
    (
        '      - name: Проверить ограничения сборки и подписывающего workflow\n'
        '        run: python tools/check_build_workflow_security.py\n'
    ),
    (
        '      - name: Проверить фиксированные Node.js 24 Actions в обоих workflows\n'
        '        run: python tools/check_actions_runtime.py\n'
    ),
    (
        '      - name: Проверить живой Linux Docker preflight\n'
        '        run: python tools/check_docker_preflight.py\n'
        '\n'
        '      # Demonstration-only upstream reference: checkout by immutable SHA.\n'
        '      # Keep this after the packaging checks: the nested checkout is untracked.\n'
    ),
    (
        '      - name: Проверить все навыки через официальный skills-ref\n'
        '        run: python tools/check_reference_skills.py --repo . --reference-src .external/agentskills/skills-ref/src\n'
        '\n'
        '      # Official gh 2.106.1 asset from cli/cli release; never execute without SHA-256.\n'
    ),
    (
        '      - name: Проверить локальную установку gh skill в изолированном каталоге\n'
        '        shell: bash\n'
        '        run: |\n'
        '          set -euo pipefail\n'
        '          python tools/check_official_local_install.py --repo . --cli "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh"\n'
    ),
    (
        '      - name: Проверить удалённую установку навыка по полному тегу и SHA\n'
        '        # Only the short-lived read-only validation-job token is used.\n'
        '        env:\n'
        '          GH_TOKEN: ${{ github.token }}\n'
        '        run: python tools/check_official_remote_install.py --repo . --cli "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh"\n'
    ),
    (
        '      - name: Проверить реальное обновление и безопасный staged re-pin\n'
        '        env:\n'
        '          GH_TOKEN: ${{ github.token }}\n'
        '        run: python tools/check_official_skill_update.py --repo . --cli "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh"\n'
    ),
    (
        '      - name: Проверить несколько навыков, отдельные Git-теги и коллизии\n'
        '        run: python tools/check_official_multi_skill.py --repo . --cli "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh"\n'
    ),
    (
        '      - name: Проверить базовые schema и quality NVIDIA Tier 1 без LLM\n'
        '        run: python tools/check_nvidia_tier1.py --repo . --cli "$RUNNER_TEMP/nvidia-tier1/bin/skillevaluator"\n'
    ),
    (
        '      - name: Проверить статические профили и русскоязычную оценку NVIDIA Tier 1\n'
        '        run: python tools/check_nvidia_static_review.py --repo . --cli "$RUNNER_TEMP/nvidia-tier1/bin/skillevaluator"\n'
    ),
    (
        '      - name: Проверить безопасность Python прямым запуском Bandit\n'
        '        shell: bash\n'
        '        run: |\n'
        '          set -euo pipefail\n'
        '          umask 077\n'
        '          python tools/check_bandit_review.py --repo . --cli "$RUNNER_TEMP/nvidia-tier1/bin/bandit" > "$RUNNER_TEMP/bandit-host.jsonl"\n'
    ),
    (
        '      - name: Сопоставить изолированный Bandit с проверкой хоста\n'
        '        run: python tools/check_bandit_container.py --repo . --packages "$RUNNER_TEMP/bandit-isolated" --host-report "$RUNNER_TEMP/bandit-host.jsonl"\n'
    ),
    (
        '      - name: Проверить Go-бинарники Govulncheck без их исполнения\n'
        '        run: python tools/check_go_binary_review.py --cli "$RUNNER_TEMP/govulncheck" --gh "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh" --gitleaks "$RUNNER_TEMP/gitleaks-8.30.1" --gh-archive "$RUNNER_TEMP/gh_2.106.1_linux_amd64.tar.gz" --gitleaks-archive "$RUNNER_TEMP/gitleaks_8.30.1_linux_x64.tar.gz" --fixture-root .external/govulncheck/cmd/govulncheck/testdata/main\n'
    ),
    (
        '      - name: Проверить CVE и лицензии зависимостей skills-ref\n'
        '        run: python tools/check_dependency_review.py --locked tools/skills-ref-requirements.txt --source-commit 83021e2be457a9b6679148719c1f6074f0ad975e\n'
    ),
    (
        '      - name: Проверить Go build metadata, CVE и лицензии gh и Gitleaks\n'
        '        run: python tools/check_go_dependency_review.py --gh "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh" --gitleaks "$RUNNER_TEMP/gitleaks-8.30.1" --gh-archive "$RUNNER_TEMP/gh_2.106.1_linux_amd64.tar.gz" --gitleaks-archive "$RUNNER_TEMP/gitleaks_8.30.1_linux_x64.tar.gz"\n'
    ),
)


# Split the original trusted Windows contract without weakening either job.
def windows_contracts():
    unit = re.search(r"(?m)^      - name:[^\n]*\n        run: python -B -m unittest discover -s tests -v\n", WINDOWS_GROUP)
    skill = re.search(r"(?m)^      - name:[^\n]*\n        run: python -B tools/run_skill_tests.py\n", WINDOWS_GROUP)
    if unit is None or skill is None:
        raise RuntimeError("WINDOWS_CONTRACT_INVALID")
    return (WINDOWS_GROUP[:unit.start()] + WINDOWS_GROUP[unit.end():],
            WINDOWS_GROUP[:skill.start()].replace("  windows_skill_checks:", "  windows_unit_checks:", 1)
            + unit.group())


WINDOWS_SKILL_GROUP, WINDOWS_UNIT_GROUP = windows_contracts()
PARALLEL_GATE = PARALLEL_GATE.replace(
    "source_secret_checks, windows_skill_checks]", "source_secret_checks, windows_skill_checks, windows_unit_checks]"
).replace(
    "          WINDOWS_RESULT: ${{ needs.windows_skill_checks.result }}\n",
    "          WINDOWS_RESULT: ${{ needs.windows_skill_checks.result }}\n"
    "          WINDOWS_UNIT_RESULT: ${{ needs.windows_unit_checks.result }}\n"
) + '\n          test "$WINDOWS_UNIT_RESULT" = success'



# Derive two exact contracts from the pinned original scanner setup.
def nvidia_shard_group(index):
    group = INTEGRATED_GROUP.replace("  integrated_nvidia_checks:",
                                     f"  integrated_nvidia_shard_{index}:", 1)
    return re.sub(r"(?m)^(        run: python tools/check_nvidia_full_tier1.py[^\n]+)$",
                  rf"\1 --shard-index {index}", group)


NVIDIA_SHARDED_GATE = PARALLEL_GATE.replace(
    "integrated_nvidia_checks, history_checks",
    "integrated_nvidia_shard_0, integrated_nvidia_shard_1, history_checks"
).replace(
    "          NVIDIA_RESULT: ${{ needs.integrated_nvidia_checks.result }}\n",
    "          NVIDIA_0_RESULT: ${{ needs.integrated_nvidia_shard_0.result }}\n"
    "          NVIDIA_1_RESULT: ${{ needs.integrated_nvidia_shard_1.result }}\n"
).replace('          test "$NVIDIA_RESULT" = success',
          '          test "$NVIDIA_0_RESULT" = success\n          test "$NVIDIA_1_RESULT" = success')


def parallel_gate_errors(section: str) -> list[str]:
    errors: list[str] = []
    jobs = section.split("\njobs:\n", 1)
    if len(jobs) != 2:
        return ["PARALLEL_JOB_LAYOUT_INVALID"]
    parts = re.split(r"(?m)^  ([a-z][a-z0-9_]*):\n", jobs[1])
    expected = ["catalog_checks", "skillspector_checks", "integrated_nvidia_shard_0", "integrated_nvidia_shard_1", "history_ref_snapshot", "history_shard_0", "history_shard_1", "history_shard_2", "history_shard_3",
                "history_checks", "source_secret_checks", "windows_skill_checks", "windows_unit_checks", "validate"]
    if parts[0].strip() or parts[1::2] != expected:
        return ["PARALLEL_JOB_LAYOUT_INVALID"]
    groups = dict(zip(parts[1::2], parts[2::2], strict=True))
    catalog, source = groups["catalog_checks"], groups["source_secret_checks"]
    if ("  skillspector_checks:\n" + groups["skillspector_checks"]).strip() != SCANNER_GROUP.strip():
        errors.append("PARALLEL_SCANNER_SCOPE_INVALID")
    if any(("  integrated_nvidia_shard_" + str(i) + ":\n" + groups["integrated_nvidia_shard_" + str(i)]).strip()
           != nvidia_shard_group(i).strip() for i in range(2)):
        errors.append("PARALLEL_NVIDIA_SCOPE_INVALID")
    if any("\n" + step not in "\n" + catalog for step in CATALOG_SECURITY_STEPS):
        errors.append("PARALLEL_CATALOG_COMMAND_INVALID")
    if re.findall(r"(?m)^    timeout-minutes: (.*)$", catalog) != ["30"]:
        errors.append("PARALLEL_CATALOG_TIMEOUT_INVALID")
    shards = [groups["history_shard_" + str(index)] for index in range(4)]
    history = groups["history_checks"]
    if ("  windows_skill_checks:\n" + groups["windows_skill_checks"]).strip() != WINDOWS_SKILL_GROUP.strip():
        errors.append("PARALLEL_WINDOWS_SCOPE_INVALID")
    if ("  windows_unit_checks:\n" + groups["windows_unit_checks"]).strip() != WINDOWS_UNIT_GROUP.strip():
        errors.append("PARALLEL_WINDOWS_SCOPE_INVALID")
    if ("  validate:\n" + groups["validate"]).strip() != NVIDIA_SHARDED_GATE.strip():
        errors.append("PARALLEL_REQUIRED_GATE_INVALID")
    for group in (catalog, *shards, source):
        if (CHECKED_SHA_STEP not in group or DOCKER_STEP not in group
                or GITLEAKS_DOWNLOAD not in group or "fetch-depth: 0" not in group
                or "persist-credentials: false" not in group
                or "PYTHONDONTWRITEBYTECODE: '1'" not in group
                or re.search(r"(?m)^ +(?:if|continue-on-error|permissions|concurrency):", group)
                or "persist-credentials: true" in group):
            errors.append("PARALLEL_CHECK_GROUP_UNSAFE")
    if (CHECKED_SHA_STEP not in history or "fetch-depth: 0" not in history
            or "persist-credentials: false" not in history
            or "PYTHONDONTWRITEBYTECODE: '1'" not in history
            or re.search(r"(?m)^ +(?:if|continue-on-error|permissions|concurrency):", history)
            or "persist-credentials: true" in history):
        errors.append("PARALLEL_CHECK_GROUP_UNSAFE")
    if (re.search(r"(?m)^ +(?:if|continue-on-error|permissions|needs|concurrency):",
                  groups["history_ref_snapshot"])
            or any(re.search(r"(?m)^ +needs:", group) for group in (catalog, source))):
        errors.append("PARALLEL_CHECK_GROUP_UNSAFE")
    if ("  history_ref_snapshot:\n" + groups["history_ref_snapshot"]).strip() != HISTORY_SNAPSHOT_GROUP.strip():
        errors.append("PARALLEL_HISTORY_SCOPE_INVALID")
    if (any(("  history_shard_" + str(index) + ":\n" + group).strip()
            != history_group(index).strip() for index, group in enumerate(shards))
            or ("  history_checks:\n" + history).strip() != HISTORY_AGGREGATE_GROUP.strip()
            or any(name in catalog or name in source for name in
                   ("tools/check_gitleaks_history.py", "tools/check_gitleaks_history_container.py",
                    "tools/check_gitleaks_history_shards.py"))):
        errors.append("PARALLEL_HISTORY_SCOPE_INVALID")
    source_scripts = ("tools/check_gitleaks_review.py", "tools/check_gitleaks_container.py",
                      "tools/check_gitleaks_paths.py", "tools/check_gitleaks_paths_container.py")
    if SOURCE_STEPS not in source or any(
            name in group for name in source_scripts for group in (catalog, history, *shards)):
        errors.append("PARALLEL_SOURCE_SCOPE_INVALID")
    if any(name in catalog for name in ("tools/check_skillspector_review.py", "tools/check_skillspector_container.py")):
        errors.append("PARALLEL_SCANNER_SCOPE_INVALID")
    if ("tools/run_skill_tests.py" not in catalog or any("tools/check_nvidia_full_tier1.py" not in groups["integrated_nvidia_shard_" + str(i)] for i in range(2))
            or "run: python tools/check_release_inventory.py --repo ." not in catalog):
        errors.append("PARALLEL_CATALOG_SCOPE_INVALID")
    return errors


def validate_workflow(workflow: str) -> list[str]:
    errors: list[str] = []
    triggers = "on:\n  push:\n    branches: [main]\n  pull_request:\n  workflow_dispatch:\n\n"
    if workflow.count("\non:") != 1 or "\n" + triggers not in "\n" + workflow:
        errors.append("CI_TRIGGERS_INVALID")
    shell_keys = re.findall(r"(?m)^[ \t]*(['\"]?)(defaults|shell)\1[ \t]*:[ \t]*(.*)$", workflow)
    if any(quote or key == "defaults" or value.strip() not in {"bash", "pwsh"}
           for quote, key, value in shell_keys):
        errors.append("CI_SHELL_INVALID")
    concurrency = (
        "concurrency:\n"
        "  group: validate-${{ github.event_name }}-${{ github.event.pull_request.number || github.run_id }}\n"
        "  cancel-in-progress: ${{ github.event_name == 'pull_request' }}\n\n"
    )
    header = workflow.split("\njobs:", 1)[0]
    if header.count("\nconcurrency:") != 1 or "\n" + concurrency not in "\n" + header + "\n":
        errors.append("CI_CONCURRENCY_INVALID")
    for action in ("actions/checkout", "actions/setup-python"):
        versions = re.findall(r"(?m)^\s*uses:\s*" + re.escape(action) + r"@([^\s#]+)", workflow)
        if not versions:
            errors.append(f"Не найдено действие {action}")
        for version in versions:
            if not re.fullmatch(r"[0-9a-f]{40}", version):
                errors.append(f"{action} не привязан к 40-символьному SHA")
    for bad in ("pull_request_target:", "workflow_run:", "git push --force", "git tag -f"):
        if bad in workflow:
            errors.append(f"Запрещённый элемент workflow: {bad}")
    if "permissions:\n  contents: read" not in workflow:
        errors.append("Не задано общее право contents: read")
    if "\n  tag_microversion:" not in workflow:
        errors.append("Отсутствует отдельная задача публикации тега")
        return errors
    validate, tagging = workflow.split("\n  tag_microversion:", 1)
    permission_keys = re.findall(r"(?m)^[ \t]*(['\"]?)permissions\1[ \t]*:", workflow)
    if (permission_keys != ["", ""] or
            "\npermissions:\n  contents: read\n\n" not in "\n" + validate or
            "\n    permissions:\n      contents: write\n      actions: read\n    steps:" not in "\n" + tagging):
        errors.append("CI_PERMISSIONS_INVALID")
    errors.extend(parallel_gate_errors(validate))
    if '      - name: Проверить живой Linux Docker preflight\n        run: python tools/check_docker_preflight.py\n' not in validate:
        errors.append("Нет обязательного Linux Docker preflight")
    if "persist-credentials: false" not in validate:
        errors.append("Проверка не отключает сохранение Git credentials")
    if "    env:\n      PYTHONDONTWRITEBYTECODE: '1'\n" not in validate:
        errors.append("Python bytecode caches не отключены в CI")
    try:
        tests = validate.index("run: python tools/run_skill_tests.py")
        post_test_build = validate.index(
            "run: python tools/build_catalog_package.py --repo . --output-dir dist/post-tests --check-reproducible"
        )
        if post_test_build <= tests:
            errors.append("Post-test ZIP smoke должен выполняться после тестов навыка")
    except ValueError:
        errors.append("Нет обязательной проверки ZIP после тестов")
    remote_step = (
        "        env:\n"
        "          GH_TOKEN: ${{ github.token }}\n"
        '        run: python tools/check_official_remote_install.py --repo . --cli "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh"'
    )
    if remote_step not in validate:
        errors.append("Нет обязательной удалённой проверки с ограниченным read-only токеном CI")
    update_step = (
        "        env:\n"
        "          GH_TOKEN: ${{ github.token }}\n"
        '        run: python tools/check_official_skill_update.py --repo . --cli "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh"'
    )
    if update_step not in validate:
        errors.append("Нет обязательной проверки обновления с read-only токеном CI")
    multi_step = (
        '        run: python tools/check_official_multi_skill.py --repo . --cli "$RUNNER_TEMP/gh_2.106.1_linux_amd64/bin/gh"'
    )
    if multi_step not in validate:
        errors.append("Нет обязательной проверки нескольких навыков")
    if '--require-hashes -r tools/nvidia-tier1-requirements.txt' not in validate or 'run: python tools/check_nvidia_tier1.py --repo . --cli "$RUNNER_TEMP/nvidia-tier1/bin/skillevaluator"' not in validate:
        errors.append("Нет обязательной ограниченной проверки NVIDIA Tier 1")
    if 'run: python tools/check_nvidia_full_tier1.py --repo . --cli "$RUNNER_TEMP/nvidia-tier1/bin/skillevaluator" --skillspector "$RUNNER_TEMP/skillspector/bin/skillspector" --bandit "$RUNNER_TEMP/nvidia-tier1/bin/bandit" --gitleaks "$RUNNER_TEMP/gitleaks-8.30.1" --semgrep "$RUNNER_TEMP/semgrep/bin/semgrep" --semgrep-rules "$RUNNER_TEMP/nvidia-tier1/lib/python3.13/site-packages/skillevaluator/config/semgrep_rules.yaml" --bandit-packages "$RUNNER_TEMP/bandit-isolated" --sp-packages "$RUNNER_TEMP/skillspector/lib/python3.13/site-packages"' not in validate:
        errors.append("Нет обязательной интегрированной проверки NVIDIA Tier 1")
    if ('11859086088d6720e5f4f303de0740a4830b065b' not in validate
            or '--require-hashes -r "$RUNNER_TEMP/semgrep-requirements.txt"' not in validate
            or 'tools/check_dependency_review.py --root semgrep==1.182.0' not in validate):
        errors.append("Нет обязательной закреплённой проверки Semgrep")
    if 'run: python tools/check_nvidia_static_review.py --repo . --cli "$RUNNER_TEMP/nvidia-tier1/bin/skillevaluator"' not in validate:
        errors.append("Нет обязательного статического обзора NVIDIA Tier 1")
    if 'python tools/check_bandit_review.py --repo . --cli "$RUNNER_TEMP/nvidia-tier1/bin/bandit" > "$RUNNER_TEMP/bandit-host.jsonl"' not in validate:
        errors.append("Нет обязательной проверки Bandit")
    if 'run: python tools/check_bandit_container.py --repo . --packages "$RUNNER_TEMP/bandit-isolated" --host-report "$RUNNER_TEMP/bandit-host.jsonl"' not in validate:
        errors.append("Нет обязательной контейнерной проверки Bandit")
    if '551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb' not in validate or 'python tools/check_gitleaks_review.py --repo . --cli "$RUNNER_TEMP/gitleaks-8.30.1" > "$RUNNER_TEMP/gitleaks-host-report.jsonl"' not in validate:
        errors.append("Нет обязательной закреплённой проверки Gitleaks")
    if 'run: python tools/check_gitleaks_container.py --repo . --cli "$RUNNER_TEMP/gitleaks-8.30.1" --host-report "$RUNNER_TEMP/gitleaks-host-report.jsonl"' not in validate:
        errors.append("Нет обязательной контейнерной проверки Gitleaks")
    for index in range(4):
        if (f'python -B tools/check_gitleaks_history.py --repo . --ref-snapshot "$RUNNER_TEMP/ref-snapshot.json" --cli "$RUNNER_TEMP/gitleaks-8.30.1" --shard-count 4 --shard-index {index} > "$RUNNER_TEMP/shard-host.jsonl"' not in validate):
            errors.append("Нет обязательной проверки истории Gitleaks")
        if (f'python -B tools/check_gitleaks_history_container.py --repo . --ref-snapshot "$RUNNER_TEMP/ref-snapshot.json" --cli "$RUNNER_TEMP/gitleaks-8.30.1" --host-report "$RUNNER_TEMP/shard-host.jsonl" --shard-count 4 --shard-index {index} > "$RUNNER_TEMP/shard-container.jsonl"' not in validate):
            errors.append("Нет обязательной контейнерной проверки истории Gitleaks")
    if 'python tools/check_gitleaks_paths.py --repo . --cli "$RUNNER_TEMP/gitleaks-8.30.1" > "$RUNNER_TEMP/gitleaks-path-host.jsonl"' not in validate:
        errors.append("Нет обязательной проверки правил Gitleaks по пути")
    if 'run: python tools/check_gitleaks_paths_container.py --repo . --cli "$RUNNER_TEMP/gitleaks-8.30.1" --host-report "$RUNNER_TEMP/gitleaks-path-host.jsonl"' not in validate:
        errors.append("Нет обязательной контейнерной проверки правил Gitleaks по пути")
    if 'c323ad4c43e3c8f2de051572cc25b2711d11e648' not in validate or 'e2356aa11f0d484f789543f25da6208fe2408641c8b16e7b59bc6600c5c39ffb' not in validate or 'python tools/check_skillspector_review.py --repo . --cli "$RUNNER_TEMP/skillspector/bin/skillspector" > "$RUNNER_TEMP/skillspector-host.jsonl"' not in validate:
        errors.append("Нет обязательной закреплённой проверки SkillSpector")
    wheel_url = 'https://github.com/NVIDIA/SkillSpector/releases/download/v2.13.7/skillspector-2.13.7-py3-none-any.whl'
    wheel_path = '$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl'
    wheel_download = (
        'curl --fail --location --silent --show-error --retry 2 --connect-timeout 10 --max-time 120 \\\n'
        '            --proto \'=https\' --proto-redir \'=https\' --output "$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl" \\\n'
        '            ' + wheel_url
    )
    wheel_preflight = f'python -B tools/check_skillspector_wheel.py --wheel "$RUNNER_TEMP/skillspector-2.13.7-py3-none-any.whl" --source .external/skillspector'
    wheel_requirement = f'skillspector @ file://{wheel_path} --hash=sha256:e2356aa11f0d484f789543f25da6208fe2408641c8b16e7b59bc6600c5c39ffb'
    wheel_steps = (validate.find(wheel_download), validate.find(wheel_preflight), validate.find(wheel_requirement))
    if (any(position < 0 for position in wheel_steps)
            or tuple(sorted(wheel_steps)) != wheel_steps
            or 'skillspector @ https://' in validate):
        errors.append("SkillSpector wheel должен пройти preflight до установки, затем устанавливаться из того же локального файла")
    if 'run: python tools/check_skillspector_container.py --repo . --packages "$RUNNER_TEMP/skillspector/lib/python3.13/site-packages" --host-report "$RUNNER_TEMP/skillspector-host.jsonl"' not in validate:
        errors.append("Нет обязательной контейнерной проверки SkillSpector")
    if ('tools/check_dependency_review.py --locked tools/skills-ref-requirements.txt' not in validate
            or 'tools/check_dependency_review.py --root skillevaluator==1.2.0' not in validate
            or 'tools/check_dependency_review.py --root skillspector==2.13.7' not in validate
            or 'run: python tools/check_go_dependency_review.py' not in validate):
        errors.append("Нет обязательного аудита CVE и лицензий")
    if "contents: write" in validate:
        errors.append("Право записи обнаружено в проверяющей задаче")
    if ("ef4cb2f7cae47fe3e21fc596455f694951867b29" not in validate
            or "go build -mod=readonly -buildvcs=true" not in validate
            or "tools/check_go_binary_review.py" not in validate):
        errors.append("Нет закреплённой проверки Go-бинарников Govulncheck")
    if "needs: validate" not in tagging:
        errors.append("Публикация тега не зависит от успешного validate")
    if "permissions:\n      contents: write" not in tagging:
        errors.append("Отсутствует ограниченное право записи для тегирования")
    if "github.event_name == 'push' && github.ref == 'refs/heads/main'" not in tagging:
        errors.append("Не ограничен запуск публикации push в main")
    if 'remote_head="$(git ls-remote --heads origin refs/heads/main' not in tagging:
        errors.append("Нет проверки актуального удалённого main")
    if 'existing="$(git ls-remote --tags --refs origin ' not in tagging:
        errors.append("Нет безопасной проверки существования удалённого тега")
    if 'git push origin "refs/tags/' not in tagging:
        errors.append("Нет публикации строго одного нового тега")
    skill_publish = "      - name: Опубликовать и проверить независимые аннотированные теги навыков\n        env:\n          CHECKED_SHA: ${{ github.sha }}\n        run: python -B tools/publish_skill_tags.py --repo . --expected-commit \"$CHECKED_SHA\" --publish --strategy sequential\n"
    if (skill_publish not in tagging or "tools/publish_skill_tags.py --repo . --expected-commit" in validate
            or not tagging.strip().endswith(skill_publish.strip())
            or "github.repository == 'TalonSQU/TESSERA'" not in tagging):
        errors.append("SKILL_TAG_PUBLICATION_GATE_INVALID")
    if "git ls-remote --exit-code --tags" in tagging:
        errors.append("Сетевая ошибка не должна интерпретироваться как отсутствие тега")
    return errors


def main() -> int:
    workflow = (ROOT / ".github" / "workflows" / "validate.yml").read_text(encoding="utf-8")
    errors = validate_workflow(workflow)
    if errors:
        for error in errors:
            print(f"ОШИБКА: {error}", file=sys.stderr)
        return 1
    print("Проверка безопасности CI: PASS (только статический анализ файла)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
