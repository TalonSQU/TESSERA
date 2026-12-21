# Интерактивные фигуры TESSERA

[English](README.en.md)

Экспериментальный модуль SVG для разработчиков интерфейсов. Три исходные фигуры
`terrain`, `stack`, `signal` реагируют на указатель и клавиши со стрелками.
Модуль поддерживает пользовательские сцены из прямоугольных объёмов.

## Просмотр

Из корня репозитория запустите сервер и откройте
`http://127.0.0.1:8765/demo.html`.

```powershell
python -m http.server 8765 --bind 127.0.0.1 --directory tools/interactive-figures
```

Выберите фигуру, настройте интенсивность, тему и воспроизведение. В разделе
Create or import a figure можно отредактировать JSON, импортировать простой SVG
и получить статический SVG или пример подключения. Файлы обрабатываются локально.

## Подключение

Импортируйте модуль из исходников или установите локальный каталог как зависимость
с именем `@tessera/interactive-figures`. Пакет экспериментальный, публикация в npm
не выполнена. Для React предусмотрен отдельный вход с необязательной зависимостью
от React 18+.

```js
import { mount, toSvg } from './index.mjs';
const figure = mount(document.querySelector('#figure'), {
  figure: 'terrain', intensity: 0.6, play: false, label: 'Рельеф'
});
figure.update({ figure: 'stack', intensity: 0.8 });
figure.destroy();
const staticSvg = toSvg({ figure: 'signal' });
```

```jsx
import { Figure } from '@tessera/interactive-figures/react';
<Figure figure="stack" intensity={0.6} label="Слои" />
```

Цвета задаются через `--tessera-figure-top`, `--tessera-figure-left`,
`--tessera-figure-right` и `--tessera-figure-stroke`. Цвет линий наследуется.
Системное предпочтение reduced motion отключает движение. Без IntersectionObserver остановка вне экрана недоступна, остановка скрытой вкладки сохраняется.

## Создание и импорт

`boxes` содержит от 1 до 256 объектов `{x,y,z,w,d,h}` с конечными координатами
в диапазоне ±20 и положительными размерами. Передача `boxes` заменяет готовую
фигуру. `adoptRectSvg` принимает SVG с `viewBox` и простыми самозакрывающимися
`rect` без трансформаций. Цвета исходника не переносятся. `fill="none"` отклоняется. Пути, текст, группы,
скругления и внешние ссылки отклоняются. Это ограниченный импорт прямоугольников,
для сложного рисунка нужна ручная реконструкция сцены.

```js
import { adoptRectSvg } from './adopt.mjs';
import { mount } from './index.mjs';
const boxes = adoptRectSvg(svgText);
const figure = mount(document.querySelector('#figure'), { boxes });
```

## Проверки и границы

`node --test tools/interactive-figures/test/*.test.mjs` запускает проверки
геометрии, импорта, жизненного цикла и reduced motion. Клиентский цикл React проверен в изолированном DOM. Проверки в приложении, со скринридером и на мобильных устройствах ожидаются.
Модуль поставляется в исходном репозитории и пока не входит в ZIP каталога навыков.
Сравнение качества и скорости на пользовательских задачах ожидается.
Решения и план сравнения приведены в [реестре исследований](../../docs/RESEARCH_REGISTER.md).

[Дорожная карта](../../docs/INTERACTIVE_FIGURES_ROADMAP.md) содержит порядок продолжения работы.

## Цветовая схема и описание

Параметр theme принимает auto, light или dark. Автоматический режим наследует
цветовую схему страницы. CSS-переменные цветов имеют приоритет. Обработчик
onRead получает текстовое описание при монтировании и изменении области
взаимодействия. Одинаковые описания повторно не отправляются. При play описание
может меняться автоматически. Для экранного диктора подключайте вывод к
подходящей области интерфейса с учётом частоты объявлений.

    mount(element, { theme: 'dark', onRead: text => { caption.textContent = text; } });

Текст формируется на английском. Локализация и проверка экранным диктором
остаются задачами дальнейшей разработки.

Для готовых фигур доступны функции terrain, stack и signal, а также компоненты
Terrain, Stack и Signal из React-входа. Общий Figure остаётся доступен.

    import { Terrain } from '@tessera/interactive-figures/react';
    <Terrain theme="auto" intensity={0.7} onRead={text => console.log(text)} />
