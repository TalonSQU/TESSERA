# Mutation Recovery — IO06a

[**Русский — оригинал**](MUTATION_RECOVERY.md) | [English — перевод](MUTATION_RECOVERY.en.md)

После неопределённой внешней записи сохраняй исходную квитанцию, отдельно закреплённый canonical JSON SHA-256 (readback.fingerprint), исходное expectation v2 и интервал записи. Это не raw file digest, подпись, доказательство происхождения или право на запись. Не вычисляй якобы независимый pin из вновь предъявленной непроверенной квитанции.

Из доверенной папки навыка:

```text
python -B scripts/mutation_recovery.py --expect expect.json --origin origin.json --observed later.json --window window.json --origin-sha256 <independently-retained-digest>
```

Первые три файла используют существующую [схему bound readback v2](READBACK.md). window содержит только valid_from и valid_until в UTC с точностью секунды. Не более 64 KiB на файл, обычные файлы, доверенные родители без конкурентных писателей. Исходная квитанция проверяется в исходном интервале. Позднее наблюдение — отдельный интервал до часа, начало строго позже origin.as_of; может быть после истечения первоначального разрешения. Исходные expectation, outcome и attempted_at неизменны, попытка в исходном интервале, прежние наблюдения не воспроизводятся как новые. Сохраняй исходный конфликт. Свежие заявленные времена не доказывают подлинность/актуальность. Отсутствующую квитанцию нельзя изобретать.

ambiguous/rejected после попытки: WRITE_MAY_HAVE_OCCURRED. acknowledged: ACKNOWLEDGED_RECORDED, не подтверждённый ACK. not-attempted: NO_DISPATCH_RECORDED, не доказательство отсутствия dispatch. Совпадение прежнего или целевого состояния не доказывает авторство или отсутствие записи (ABA/другой писатель). Любая корректная классификация, включая TARGET_STATE_RECORDED_REVIEW, даёт exit 3; отказ exit 2. Нет ticket, сетевых вызовов, записи, retry, rollback, авторизации, production approval. Не заменяет IO04 durable claim/witness и recovery quarantine. Исходное окно записи не расширяется. Подлинность, свежесть, полномочия, реальная доставка, подтверждение владельцем остаются отдельными проверками.

Повторно проверен архив 38861 bytes SHA-256 ce39ee545fcb5e76021aa1132327fc7ab304138e2fad70f0c9d4d1502e7be53b; 145/145 Linux Python 3.13.5, 1.856 s, 115 прежних + 30 новых. Оба provider-профиля, истекший исходный интервал, подмена pin, попытка вне интервала, конфликт, повтор, CLI и отрицательные контроли. Windows/native/live/durable acceptance пока NOT_VERIFIED. #209 #183. Источники: [RFC 9110 §9.2.2](https://datatracker.ietf.org/doc/html/rfc9110#section-9.2.2), [AWS retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).
