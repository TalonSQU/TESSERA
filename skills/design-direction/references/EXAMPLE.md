# Пример контракта

[English](EXAMPLE.en.md)

Исторический тестовый пример, не утверждённый дизайн. Сохраните два блока JSON как `contract.json` и `expect.json` в отдельном доверенном рабочем каталоге. Укажите пути к ним при запуске скрипта. В реальном проекте ожидаемый scope определяется независимо, а не копируется из контракта.

## `contract.json`

~~~json
{
  "schema_version": 1,
  "project": {
    "id": "tessera-catalog",
    "snapshot": "61c2da516e46e7491891212e6026e6bbc093d892",
    "mode": "GITHUB",
    "surface": "WEB",
    "purpose": "Help engineers identify a portable skill and its exact version; an isolated catalog preview, not production.",
    "audience": "Engineers comparing skill responsibilities and accepted pins.",
    "stack": "Standalone HTML, CSS, JS; no runtime dependency or change to TESSERA's Python stack."
  },
  "directions": [
    {"id":"register", "composition":"A horizontal index of five individually labelled modular tiles connected to a detail rail; turn into a single column on mobile.", "typography":"High-legibility system sans with a compact monospaced version field.", "color":"Warm graphite, porcelain and copper-blue accents as semantic roles.", "form":"Inset seam and squared joints evoke fitted tesserae; maintain a familiar search and button.", "motion":"No ornamental motion; details respond to a selection.", "rationale":"The modular catalog should communicate independent skills and precise pins rather than a marketing hero.", "tradeoff":"The register emphasizes clarity over expressive artwork; only selected item shows its details."},
    {"id":"folio", "composition":"Editorial booklet with a continuous list and large illustrated section covers.", "typography":"Serif display with sans body, book-like rhythm.", "color":"Ink and parchment with one accent.", "form":"Continuous pages with soft chapter breaks.", "motion":"Optional page transition, omitted under reduced motion.", "rationale":"Makes a long narrative of the library appealing to newcomers.", "tradeoff":"Slower direct lookup of exact versions and greater asset burden."}
  ],
  "selected":"register",
  "decision":"Prefer rapid exact skill lookup and transparent modularity over an editorial narrative. Keep layout and search familiar; the seam/rail conveys the library's composition.",
  "color_applicability":"APPLICABLE",
  "color_reason":"The offline catalog has interactive and readable visual surfaces; dark and light are both required for this pilot.",
  "required_themes":["dark","light"],
  "themes":{
    "dark":{"background":"#191D22","text":"#F4F1EB","muted":"#B7BEC5","accent":"#C4DDEC","on-accent":"#15232E","focus":"#E6B677"},
    "light":{"background":"#F4F1EB","text":"#202833","muted":"#505D67","accent":"#254B61","on-accent":"#FFFFFF","focus":"#875318"}
  }
}
~~~

## `expect.json`

~~~json
{
  "schema_version": 1,
  "project_id": "tessera-catalog",
  "snapshot": "61c2da516e46e7491891212e6026e6bbc093d892",
  "mode": "GITHUB",
  "surface": "WEB",
  "color_applicability": "APPLICABLE",
  "required_themes": ["dark", "light"]
}
~~~
