# Веб-интерфейс PC Configurator

Веб-интерфейс поверх алгоритма подбора (`pc_builder.py`) и готовой базы
`pc_components.db`.

## Запуск

1. Установите зависимости:
   ```
   pip install -r web/requirements.txt
   ```

2. Задайте ключ DeepSeek API (для подбора с помощью ИИ). Скопируйте
   `web/.env.example` в `web/.env` и впишите ключ:
   ```
   DEEPSEEK_API_KEY=sk-...
   ```

3. Запустите сервер из корня репозитория:
   ```
   python -m uvicorn web.app:app --host 127.0.0.1 --port 8000
   ```

4. Откройте <http://127.0.0.1:8000>.

## API

- `GET  /api/options` — доступные значения и статистика базы.
- `POST /api/build` — подбор сборки по параметрам `build_pc()`.
- `POST /api/ai/extract` — извлечение параметров из свободного описания.
- `POST /api/ai/explain` — пояснение невыполненных пожеланий.
- `GET  /api/health` — проверка работоспособности.

Без ключа DeepSeek доступна ручная настройка параметров (кнопка «Собрать»).
