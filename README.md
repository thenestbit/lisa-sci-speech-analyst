# AI-эксперт докладов КМУ LISA

Веб-приложение для анализа научных докладов, тезисов, текстов презентаций и отчетов.  
Пользователь загружает файл, а система формирует экспертную оценку: общий балл, оценку по критериям, сильные/слабые стороны и конкретные задачи на доработку.

## Стек

- Backend: FastAPI (Python)
- Frontend: React + Vite + CSS
- LLM API: GigaChat API (Sber)
- База данных: не используется

## Как получить GigaChat Authorization Key

1. Перейдите в [Sber Developer](https://developers.sber.ru/).
2. Авторизуйтесь и создайте приложение для GigaChat API.
3. В настройках приложения получите `Authorization Key`.
4. Скопируйте ключ в `backend/.env` как `GIGACHAT_CREDENTIALS`.

## Настройка `.env`

1. Перейдите в папку `backend`.
2. Скопируйте пример:

```bash
cp .env.example .env
```

3. Заполните `.env`:

```env
GIGACHAT_CREDENTIALS=<Authorization Key из кабинета Sber Developer>
GIGACHAT_SCOPE=GIGACHAT_API_PERS
GIGACHAT_MODEL=GigaChat-2
GIGACHAT_VERIFY_SSL=false
```

Если ключ не задан, backend запустится в `mock`-режиме с демонстрационным анализом.

## Запуск backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Проверка:
- `GET http://localhost:8000/api/health`

## Запуск frontend

```bash
cd frontend
npm install
npm run dev
```

Открыть: `http://localhost:5173`

## Что делать, если нет API-ключа

- Оставьте `GIGACHAT_CREDENTIALS` пустым.
- Backend автоматически перейдет в mock-режим.
- Можно тестировать весь UI/UX и структуру ответа без внешнего API.

## Пример использования

1. Запустить backend и frontend.
2. На странице выбрать файл (`.txt`, `.md`, `.pdf`, `.docx`, `.pptx`).
3. Указать имя докладчика, тему и контекст (опционально).
4. Выбрать строгость (`мягко`, `нормально`, `строго`).
5. Нажать «Проанализировать доклад».
6. Получить:
   - общий балл и уровень;
   - таблицу критериев;
   - сильные/слабые стороны;
   - задачи докладчику и вопросы для подготовки;
   - markdown-отчет с экспортом.
