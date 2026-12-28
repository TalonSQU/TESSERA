# Проверка пути покупателя

[Русский — оригинал](JOURNEY.md) | [English](JOURNEY.en.md)

Для полного пути от выбора товара до подтверждения используй FlowParity и тесты приложения. До проверки независимо зафиксируй обязательные функции, сценарии и ожидаемый результат. Проверь изменение цены, неверный ввод, повторную отправку и потерю связи. Для онлайн-оплаты используй также CHECKOUT.md. Исполняй только разрешённые тесты на синтетических данных.

Ниже вымышленный пример для проверки структуры FlowParity. Записи passed и verified относятся к учебной фикстуре. Они не подтверждают работу магазина. Проверка не разрешает выпуск, а review намеренно не завершён.

```json
{
  "schema_version": 1,
  "project": "Synthetic shop journey",
  "reference": {
    "label": "Synthetic test brief",
    "basis": "owned",
    "notes": "Fictional example. No live store or payment."
  },
  "sources": [
    {
      "id": "SRC-001",
      "kind": "owned",
      "locator": "synthetic:shop-brief",
      "observed_on": "2026-12-28"
    }
  ],
  "features": [
    {
      "id": "FEAT-001",
      "title": "Select product",
      "priority": "must",
      "status": "verified",
      "source_ids": [
        "SRC-001"
      ],
      "evidence_ids": [
        "EV-001"
      ],
      "notes": "Synthetic fixture only."
    },
    {
      "id": "FEAT-002",
      "title": "Review price",
      "priority": "must",
      "status": "verified",
      "source_ids": [
        "SRC-001"
      ],
      "evidence_ids": [
        "EV-001"
      ],
      "notes": "Synthetic fixture only."
    },
    {
      "id": "FEAT-003",
      "title": "Submit order once",
      "priority": "must",
      "status": "verified",
      "source_ids": [
        "SRC-001"
      ],
      "evidence_ids": [
        "EV-001"
      ],
      "notes": "Synthetic fixture only."
    },
    {
      "id": "FEAT-004",
      "title": "Receive order confirmation",
      "priority": "must",
      "status": "verified",
      "source_ids": [
        "SRC-001"
      ],
      "evidence_ids": [
        "EV-001"
      ],
      "notes": "Synthetic fixture only."
    }
  ],
  "flows": [
    {
      "id": "FLOW-001",
      "title": "Synthetic purchase journey",
      "feature_ids": [
        "FEAT-001",
        "FEAT-002",
        "FEAT-003",
        "FEAT-004"
      ],
      "steps": [
        "Select a product",
        "Review the total",
        "Submit once",
        "Inspect confirmation"
      ],
      "expected": "One order with the reviewed total",
      "test_ids": [
        "TEST-001"
      ]
    }
  ],
  "tests": [
    {
      "id": "TEST-001",
      "flow_id": "FLOW-001",
      "status": "passed",
      "evidence_ids": [
        "EV-001"
      ]
    }
  ],
  "evidence": [
    {
      "id": "EV-001",
      "kind": "test",
      "locator": "synthetic:journey-test",
      "summary": "Fictional recorded test for teaching only"
    }
  ],
  "review": {
    "approved_for_release": false,
    "security_review": "not_run",
    "license_review": "not_run"
  }
}
```

Сохрани JSON в файл и выполни `python -B <flow-parity>/scripts/flow_parity.py gate <file.json> --json`. Ожидается заблокированный recorded gate из-за отсутствия review. Для реального проекта привяжи свидетельства к точной сборке, проверь их содержание и отдельно подтверди безопасность и права.
