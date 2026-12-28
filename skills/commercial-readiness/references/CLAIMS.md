# Коммерческие утверждения и локальный поиск

[English](CLAIMS.en.md)

Для сравнения конкурентов задай рынок, дату, одинаковые товары и условия. Записывай публичный источник каждого наблюдения, валюту, доставку и ограничения. Отделяй наблюдение от гипотезы о причинах успеха. Не копируй чужие тексты и изображения.

Для текста карточки выпиши проверяемые утверждения о цене, наличии, сроках и свойствах. Свяжи каждое с актуальным источником. Неподтверждённое убери или отправь на проверку. В локальном поиске сверяй фактические название, адрес и часы с владельцем. Разметка должна соответствовать видимому содержимому. Не обещай показ или позицию в поиске.

Используй карту ссылок Deep Research для происхождения и противоречий. Отдельно проверь полноту перечня утверждений и фактическую поддержку каждого источника. Пример полностью синтетический.

```json
{
  "schema_version": 1,
  "as_of": "2026-12-28",
  "sources": [
    {
      "id": "s-catalog",
      "origin": "store",
      "locator": "synthetic:catalog",
      "access": "FULL",
      "observed_on": "2026-12-28"
    },
    {
      "id": "s-location",
      "origin": "store",
      "locator": "synthetic:location",
      "access": "PARTIAL",
      "observed_on": "2026-12-28"
    }
  ],
  "claims": [
    {
      "id": "price",
      "support": [
        "s-catalog"
      ],
      "counter": []
    },
    {
      "id": "delivery",
      "support": [],
      "counter": []
    },
    {
      "id": "location",
      "support": [
        "s-location"
      ],
      "counter": []
    }
  ]
}
```

Сохрани карту и передай в `skills/deep-research/scripts/citation_map.py` из корня каталога. Параметр `--max-age-days` задаёт выбранный предел возраста. В примере только цена имеет полную заявленную опору. Доставка и адрес требуют проверки. Статус карты не подтверждает истинность.

Источники [Google LocalBusiness](https://developers.google.com/search/docs/appearance/structured-data/local-business), [правила разметки](https://developers.google.com/search/docs/appearance/structured-data/sd-policies), [полезный контент](https://developers.google.com/search/docs/fundamentals/creating-helpful-content).
