# Проверка обогащения каталога

[Русский — оригинал](CATALOG.md) | [English](CATALOG.en.md)

Запусти `python scripts/catalog_enrichment.py --input <snapshot.json>` для предоставленного снимка. Составь перечень SKU и вариантов независимо от проверяемых атрибутов. Укажи дату среза и допустимый возраст источника в днях. Пример содержит синтетические данные.

```json
{"schema_version":1,"as_of":"2026-12-28","max_age_days":30,
 "expected":[{"sku":"A","variant":"red","attributes":["material"]}],
 "attributes":[{"sku":"A","variant":"red","attribute":"material","value":"cotton","unit":null,"source":"spec-1","observed_on":"2026-12-20","verification":"VERIFIED"}],
 "images":[{"sku":"A","variant":"red","asset_id":"img-1","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","rights":"VERIFIED","rights_source":"license-1"}]}
```

Для каждого варианта требуется одна запись изображения. Идентификаторы чувствительны к регистру. Значения и ссылки на источники передаются строками до 256 символов или null. Для атрибута допустимы VERIFIED, UNKNOWN, CONFLICT, для прав — VERIFIED, UNKNOWN, DENIED. Даты имеют формат YYYY-MM-DD. SHA-256 изображения указывается строчными шестнадцатеричными символами или null. Дубликаты записей и будущие наблюдения отклоняются.

Код выхода 0 означает COMPLETE_RECORDED, 1 — INCOMPLETE_RECORDED, 2 — неверный вход. Вход ограничен 64 KiB. Отчёт включает SHA-256 входа и охват заявленных атрибутов и изображений. Скрипт не проверяет байты изображения, подлинность источника или права публикации. Для фактического изображения используй проверку исходника Real Asset Composer, а права подтверди отдельно. Не публикуй неизвестные характеристики.

Подход к разделению полей товара и предложения согласуется с [документацией Merchant Listing](https://developers.google.com/search/docs/appearance/structured-data/merchant-listing). Проверка не гарантирует показ в поиске.
