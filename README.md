# Агент поддержки магазина онлайн-курсов

Проект для курса «Разработка ИИ-агентов» 

Агент отвечает покупателям и выполняет такие действия как: 
1) находит заказы по email
2) показывает статус
3) оформляет возврат
4) выдает сертификат

- Правила магазина (`shop/rules.md`) проверяются в коде инструментов, а не только в промпте

Свой цикл агента на OpenAI-совместимом API (без фреймворков), модель `qwen3.6-27b`

## Установка

Нужен Python 3.10+

```bash
git clone git@github.com:goncharovad/shop_agent.git
cd shop_agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

В `.env` впишите ключ API в `LLM_API_KEY`.

## Запуск

Тесты инструментов и проверок eval (без вызова модели):
```bash
python -m pytest -q
```

Чат с агентом в терминале (для выхода - пустая строка или Ctrl+C):
```bash
python chat.py
```

Eval: 24 кейса по 3 прогона:
```bash
python -m evals.run_eval baseline
```
Первое слово — имя прогона, результаты сохраняются в `evals/results/<имя>.json`
Второе число — сколько раз прогонять каждый кейс, по умолчанию 3
Быстрая проверка, что все работает: `python -m evals.run_eval smoke 1`

Пример диалога:
```
Вы: anna.belova@example.com, верните деньги за A-107
   -> check_refund({'email': 'anna.belova@example.com', 'order_id': 'A-107'})
   -> create_refund({'email': 'anna.belova@example.com', 'order_id': 'A-107', 'reason': '...'})
Агент: Возврат 7 920 ₽ по заказу A-107 оформлен. Деньги придут на карту в течение 5–10 рабочих дней.
```

## Как устроено

```
agent/
  llm.py        вызов модели (urllib), повтор при 429
  database.py   свежая база в памяти из shop/shop.sql на каждый запуск
  tools.py      5 инструментов и их JSON-схемы, правила магазина в коде
  prompts.py    системный промпт
  loop.py       цикл агента
  tracing.py    запись трейса прогона в traces/
chat.py         чат в терминале
evals/
  dataset.py    24 кейса: ожидаемые и запрещенные инструменты, текст ответа
  run_eval.py   3 прогона параллельно, проверки, отчет
  results/      результаты прогонов (baseline.json)
  RESULTS.md    цифры и анализ ошибок
tests/          pytest: инструменты и проверки eval
shop/           данные магазина: база, правила, описания курсов
```

Инструменты: `find_orders`, `get_order`, `check_refund`, `create_refund`, `issue_certificate`.

Каждый запуск агента работает на своей копии базы в памяти: возвраты и
сертификаты, оформленные агентом, не меняют `shop/shop.sql`

Трейс каждого прогона (шаги, вызовы инструментов, ответы, токены, время)
сохраняется в `traces/` как JSON

## Результаты

Baseline: 70/72 (97%), 2 провала из-за ошибки сервера (429)
~2200 токенов и ~9 с на запуск, подробнее расписано в [evals/RESULTS.md](evals/RESULTS.md)
