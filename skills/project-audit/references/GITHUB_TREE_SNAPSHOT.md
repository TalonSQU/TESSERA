# Метаданные GitHub commit/tree

[**Русский — оригинал**](GITHUB_TREE_SNAPSHOT.md) | [English — перевод](GITHUB_TREE_SNAPSHOT.en.md)

`python scripts/github_tree_snapshot.py` принимает из stdin JSON до 16 MiB и 50 000 записей дерева. Поля верхнего уровня — `schema_version: 1`, `commit_sha`, `commit` и `tree`. Передай ответ GitHub Git commits API для точного commit и ответ Git trees API с `recursive=1` для `commit.tree.sha`. Используй разрешённый репозиторий и отдельно проверь его идентичность. Примеры GET через gh

```text
gh api repos/OWNER/REPO/git/commits/COMMIT
gh api "repos/OWNER/REPO/git/trees/TREE?recursive=1"
```

Скрипт не обращается к сети. Он пересобирает Git tree objects и сверяет их SHA с заявленными значениями. Он проверяет связь SHA, `truncated=false`, пути, родительские деревья, режимы, типы и размеры blob. При неполном или конфликтном ответе проверка блокируется. Для больших деревьев используй разрешённый обход отдельных деревьев и отдельную проверку полноты. Скрипт такой обход не выполняет.

По умолчанию результат содержит агрегированные числа и SHA-256 нормализованных метаданных. `--include-paths` добавляет пути и требует учитывать конфиденциальность вывода. Символические ссылки и gitlinks считаются отдельно, переход по ним не выполняется. Проверка не удостоверяет источник JSON, содержимое файлов, выполнение аудита или актуальность ветки. При проверке ветки отдельно сверь её SHA до и после сбора.

Документация API — [Git commits](https://docs.github.com/en/rest/git/commits), [Git trees](https://docs.github.com/en/rest/git/trees).

Хеши деревьев связывают имена, режимы и ID объектов с переданным корневым tree ID. Размеры blob и сам объект commit независимо не проверяются. SHA-1 используется для совместимости с Git.
