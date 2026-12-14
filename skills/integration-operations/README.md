# Integration Operations

[**Русский — оригинал**](README.md) | [English — перевод](README.en.md)

Навык 0.0.3, кандидат. [Инструкция](SKILL.md) · [Контракт](references/READBACK.md) · [История](CHANGELOG.md) · [Лицензия MIT](LICENSE.txt).

Разрешённая read-only сверка интеграций после неоднозначного ответа. Offline Telegram/Cloudflare и опциональное ограниченное чтение Telegram getMe/getWebhookInfo и Cloudflare deployments list/detail/list только с явным --live. Не меняет облачные ресурсы, не отправляет сообщения, не повторяет мутацию и не разрешает релиз. 145/145 адресных Linux-тестов на синтетических данных. [Mutation Recovery](references/MUTATION_RECOVERY.md): позднее наблюдение с сохранением исходной квитанции и запретом повтора. Нет новых обязательных зависимостей. Windows/CI/tag, live API, native discovery и production NOT_VERIFIED. Используй действующий стек и утверждённый процесс работы с секретами. #209 #183.
