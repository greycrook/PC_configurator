# PC Configurator

Сервис подбора совместимых комплектующих ПК по бюджету и пожеланиям пользователя.
Курсовая работа по предмету «Анализ данных».

## Состав
- pc_builder.py — алгоритм подбора: перебор CPU×GPU×плата×кулер×БП×корпус×RAM с проверкой совместимости и оценкой производительности. Возвращает (сборка, unsatisfied).
- db_func.py — работа с SQLite (создание таблиц, вставка).
- parsers/ — парсер каталога Citilink (Selenium + BeautifulSoup) и обогащение оценками с technical.city.
- pc_components.db — база комплектующих (~2500 товаров, 10 таблиц).
- web/ — веб-интерфейс: FastAPI + HTML/CSS/JS + интеграция DeepSeek API.
- presentation/ — презентация проекта (.pptx / .pdf).
- start.bat — запуск веб-сервиса в один клик (Windows).

## Запуск веб-сервиса

    pip install -r web/requirements.txt
    python -m uvicorn web.app:app --host 127.0.0.1 --port 8000

или двойной клик по start.bat.

Для подбора с помощью ИИ задайте ключ DeepSeek в файле web/.env:

    DEEPSEEK_API_KEY=sk-...

## API
- POST /api/build — подбор сборки по параметрам.
- POST /api/ai/extract — извлечение параметров из свободного описания.
- POST /api/ai/explain — пояснение невыполненных пожеланий.
- GET /api/options — доступные значения и статистика базы.
