# -*- coding: utf-8 -*-
"""Клиент DeepSeek API: извлечение параметров сборки и пояснение невыполненных пожеланий."""
import json
import os

import requests

DEEPSEEK_URL = "https://api.deepseek.com/chat/completions"
DEFAULT_MODEL = "deepseek-chat"

# ---------------------------------------------------------------------------
# Схема параметров build_pc(), которую нейросеть должна заполнить.
# ---------------------------------------------------------------------------
PARAM_DOC = """
Строго верни JSON-объект следующего вида (без markdown-разметки, только JSON):
{
  "summary": "короткое описание того, как ты понял(а) запрос, на русском, 1-2 предложения",
  "params": {
    "budget": <целое число, рубли, > 0>,
    "need_gpu": <true/false>,
    "cpu_brand": <"AMD" или "INTEL" или null>,
    "desired_cpu_cores": <целое число ядер или null>,
    "needed_cpu_cores": <целое число или null>,
    "desired_vram_capacity": <ГБ видеопамяти: 4,6,8,12,16 или null>,
    "desired_ram_capacity": <общий объём RAM в ГБ: 8,16,32,64,128 или null>,
    "desired_ram_module_count": <1,2,4 или null>,
    "desired_ram_tipe": <4 если DDR4, 5 если DDR5, иначе null>,
    "sata_count": <целое число SATA SSD, обычно 0>,
    "nvme_count": <целое число NVMe SSD>,
    "hdd_count": <целое число HDD>,
    "sata_sizes": <список объёмов в ГБ, длина = sata_count>,
    "nvme_sizes": <список объёмов в ГБ, длина = nvme_count>,
    "hdd_sizes": <список объёмов в ГБ, длина = hdd_count>,
    "desired_case_color": <"черный" или "белый" или null>,
    "max_case_dimensions": null
  }
}

Правила заполнения:
0. СЦЕНАРИЙ ИСПОЛЬЗОВАНИЯ (главное). Пользователь может просто назвать, ДЛЯ ЧЕГО
   нужен компьютер, без конкретных параметров. Тогда ты сам(а) определяешь
   подходящие параметры под бюджет по сценарию:
   - «офис / учёба / браузер» → need_gpu=false, бюджет ~40000–60000, RAM 8–16 ГБ,
     NVMe 512–1024 ГБ.
   - «игры» → need_gpu=true, бюджет ~80000–150000, RAM 16–32 ГБ, VRAM 8–12 ГБ.
   - «ИИ / нейросети / машинное обучение» → need_gpu=true, VRAM 12–16 ГБ,
     RAM 32–64 ГБ.
   - «монтаж / 3D / моделирование» → need_gpu=true, ядер CPU 8–16, RAM 32–64 ГБ.
   - «вычислительные / серверные задачи» → больше ядер CPU и много RAM.
   Если названы и сценарий, и конкретные параметры — конкретные параметры в приоритете.
1. budget — если сумма не названа, возьми реалистичную сумму под сценарий (п.0).
2. need_gpu: true — если нужна дискретная видеокарта (игры, ИИ, монтаж, 3D, рендер);
   false — если хватит встроенной графики (офис, браузер, учёба).
3. desired_vram_capacity задавай только если явно назван объём видеопамяти.
4. Хранилище: если пользователь не сказал ничего про диски — ставь 1 NVMe SSD
   1024 ГБ (nvme_count=1, nvme_sizes=[1024]), sata_count=0, hdd_count=0.
   Если сказал "SSD 512 + HDD 2 ТБ" — nvme_count=1, nvme_sizes=[512],
   hdd_count=1, hdd_sizes=[2048]. 1 ТБ = 1024 ГБ, 2 ТБ = 2048 ГБ.
5. RAM: "16 ГБ" -> desired_ram_capacity=16; "двумя плашками по 8" ->
   desired_ram_capacity=16, desired_ram_module_count=2; "DDR5" -> desired_ram_tipe=5.
6. Ядра: "8 ядер" -> desired_cpu_cores=8. Если "обязательно/минимум 8 ядер" ->
   needed_cpu_cores=8. Бренд: "на амд" -> cpu_brand="AMD", "на интеле" -> "INTEL".
7. Цвет корпуса: "белый" -> desired_case_color="белый", "чёрный/черный" -> "черный".
8. Невысказанные параметры оставляй null; лишних полей не добавляй.
"""

SYSTEM_PROMPT = (
    "Ты — помощник по подбору комплектующих ПК. Пользователь описывает, ДЛЯ ЧЕГО "
    "ему нужен компьютер (офис, игры, ИИ, монтаж и т.д.) и бюджет. Определи "
    "подходящие параметры сборки под бюджет и верни их в JSON. "
    + PARAM_DOC
)


def load_env(path):
    """Читает простой .env файл (KEY=VALUE) в os.environ, не перезаписывая существующие."""
    if not path or not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip())


def _chat(messages, *, api_key, model, json_mode=False, timeout=60):
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": 1200,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    resp = requests.post(
        DEEPSEEK_URL,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _require_key(api_key):
    key = api_key or os.environ.get("DEEPSEEK_API_KEY")
    if not key:
        raise RuntimeError(
            "Не задан DEEPSEEK_API_KEY: укажите его в web/.env или передайте в запросе."
        )
    return key


def extract_params(description, *, api_key=None, model=None):
    """Описание пользователя -> {summary, params}."""
    key = _require_key(api_key)
    model = model or os.environ.get("DEEPSEEK_MODEL") or DEFAULT_MODEL
    content = _chat(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": str(description).strip()},
        ],
        api_key=key,
        model=model,
        json_mode=True,
    )
    data = json.loads(content)
    # Приводим к каноническому виду: summary + params
    if "params" not in data:
        # нейросеть могла вернуть сразу плоский словарь параметров
        params = {k: v for k, v in data.items() if k != "summary"}
        data = {"summary": data.get("summary", ""), "params": params}
    return data


def explain_unsatisfied(description, unsatisfied, build_summary, *, api_key=None, model=None):
    """Поясняет на русском, какие пожелания не удалось выполнить и почему."""
    key = _require_key(api_key)
    model = model or os.environ.get("DEEPSEEK_MODEL") or DEFAULT_MODEL
    prompt = (
        "Пользователь просил собрать ПК. Вот его описание:\n"
        f"{description}\n\n"
        "Сборка подобрана, но не все пожелания удалось выполнить:\n"
        + "\n".join(f"- {u}" for u in unsatisfied)
        + "\n\n"
        "Что в итоге подобрано:\n"
        f"{build_summary}\n\n"
        "Коротко (2-4 предложения, по-русски, без воды) объясни пользователю, "
        "какие пожелания не удалось соблюсти и почему (обычно из-за бюджета). "
        "Будь конкретным: называй цифры. Не выдумывай факты, которых нет в данных."
    )
    return _chat(
        [
            {"role": "system", "content": "Ты — консультант по сборке ПК. Отвечаешь кратко и по делу."},
            {"role": "user", "content": prompt},
        ],
        api_key=key,
        model=model,
        json_mode=False,
    )
