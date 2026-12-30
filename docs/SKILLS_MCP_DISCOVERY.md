# Проверка заявленных возможностей Skills over MCP

[Русский — оригинал](SKILLS_MCP_DISCOVERY.md) | [English](SKILLS_MCP_DISCOVERY.en.md)

`python -B tools/skills_mcp_discovery.py` читает JSON из stdin. Передай
`protocol_version` (поддерживается только `2026-07-28`),
`client_capabilities` из метаданных запроса, `discover_result` из ответа
`server/discover` и `method` для планируемого обращения. Ответ должен быть complete и содержать выбранную версию в `supportedVersions`. Поддерживаются
`skills/list`, `skills/get`, `resources/read` и `resources/directory/read`.

Проверка требует заявленное расширение `io.modelcontextprotocol/skills` с обеих
сторон и `resources` у сервера. Для чтения каталога требуется явное
`directoryRead: true` у сервера. Код 0 означает совпадение заявлений, код 2
означает отсутствие подтверждения. Это проверка предоставленных данных без сети.
Она не подтверждает реальную поддержку клиентом или сервером, подлинность
соединения, права или активацию. Для проверки содержимого используй
[проверку манифеста](SKILLS_MCP_MANIFEST.md).

Основание — [спецификация расширения](https://skills.extensions.modelcontextprotocol.io/)
и [версионирование MCP](https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning).
Порядок обнаружения и разрешение действий обеспечивает хост.

## Границы совместимости

На 30.12.2026 документация [Python SDK](https://py.sdk.modelcontextprotocol.io/v2/advanced/skills/)
описывает чтение и сверку файлов, а [TypeScript SDK](https://ts.sdk.modelcontextprotocol.io/v2/api/%40modelcontextprotocol/client/ext/skills/skillsClient.html)
описывает клиентский API. Это сведения документации, совместный запуск не проверен.
[Документация OpenAI](https://developers.openai.com/plugins/concepts/skills?site_locale=en)
описывает сочетание навыков плагина с MCP-инструментами. Она не доказывает
поддержку удалённого расширения Skills конкретной версией Codex.
Нативная проверка клиента и сервера остаётся NOT_VERIFIED.
