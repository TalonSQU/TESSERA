# Проверка готовности процесса к автоматизации

[English](PROCESS_AUTOMATION.en.md)

Определи цель, владельца процесса, разрешённый триггер и независимый перечень обязательных шагов. Для каждого шага задай владельца, ресурс, входы от предшествующих шагов, выход, действие и заявленную ссылку на разрешение. Зафиксируй ограничения и последствия отказа. Для сквозной приёмки используй FlowParity, для внешних интеграций — Integration Operations.

Передай JSON в stdin команды `python -B scripts/process_automation.py` из каталога навыка. Синтетический пример ниже описывает чтение и изменение заказа. `depends_on` задаёт предшествующие шаги, `input_from` указывает шаги, чьи выходы используются. Корневые шаги получают вход от триггера. `expected_steps` составь независимо от списка реализованных шагов.

Проверка обнаруживает пропуски, лишние шаги, циклы, неверные связи входов и несовпадение заявленного разрешения с шагом, ресурсом и действием. Для чтения допускается до трёх повторов при отказе. При записи автоматический повтор запрещён. Укажи отдельный ключ идемпотентности, остановку при отказе, сверку при неопределённом результате и процедуру чтения того же ресурса с отдельным заявленным разрешением. До повторной записи независимо сверь состояние и полномочия.

Каждая запись разрешения связывает `process`, `owner`, `step`, `resource` и `action`. Для чтения при сверке требуется тот же процесс и ответственный. Если для используемой области одновременно указаны `APPROVED` и `DENIED` или `UNKNOWN`, проверка блокируется независимо от порядка записей. Записи других областей не дают разрешения на этот шаг.

Код 0 означает `PLAN_REVIEWABLE`, код 1 — `BLOCKED`, код 2 — неверный вход. Лимит 64 KiB, 32 шага и 64 разрешения. Статус подтверждает согласованность записанного плана. Скрипт не проверяет фактические полномочия, идемпотентность, корректность процедуры чтения или выполнение. Он не запускает процессы и не разрешает запись. Проверь поведение и восстановление в разрешённой тестовой среде.

Самопроверка использует синтетический пример и отрицательные случаи в `tests/test_process_automation.py`. Реальное выполнение и клиентская активация требуют отдельных свидетельств.

```json
{
  "schema_version": 1,
  "process": "order-review",
  "trigger": "manual-request",
  "expected_steps": [
    "inspect",
    "update"
  ],
  "steps": [
    {
      "id": "inspect",
      "owner": "sales",
      "depends_on": [],
      "input_from": [],
      "output": "order-data",
      "action": "READ",
      "resource": "orders",
      "grant_ref": "read-orders",
      "retry_limit": 1,
      "on_failure": "RETRY",
      "on_uncertain": "STOP",
      "idempotency_key": null,
      "readback": null
    },
    {
      "id": "update",
      "owner": "sales",
      "depends_on": [
        "inspect"
      ],
      "input_from": [
        "inspect"
      ],
      "output": "updated-order",
      "action": "WRITE",
      "resource": "orders",
      "grant_ref": "write-orders",
      "retry_limit": 0,
      "on_failure": "STOP",
      "on_uncertain": "RECONCILE",
      "idempotency_key": "order-update",
      "readback": {
        "resource": "orders",
        "procedure": "read-order",
        "grant_ref": "readback-orders"
      }
    }
  ],
  "grants": [
    {
      "id": "read-orders",
      "process": "order-review",
      "owner": "sales",
      "step": "inspect",
      "resource": "orders",
      "action": "READ",
      "status": "APPROVED"
    },
    {
      "id": "write-orders",
      "process": "order-review",
      "owner": "sales",
      "step": "update",
      "resource": "orders",
      "action": "WRITE",
      "status": "APPROVED"
    },
    {
      "id": "readback-orders",
      "process": "order-review",
      "owner": "sales",
      "step": "update",
      "resource": "orders",
      "action": "READ",
      "status": "APPROVED"
    }
  ]
}
```
