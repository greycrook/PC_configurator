# -*- coding: utf-8 -*-
"""Веб-интерфейс конфигуратора ПК (FastAPI)."""
import json
import os
import sqlite3
import sys
import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

# Корень репозитория — родитель папки web/.
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, REPO_ROOT)
sys.path.insert(0, WEB_DIR)

from pc_builder import build_pc  # noqa: E402
from neural import extract_params, explain_unsatisfied, load_env  # noqa: E402

load_env(os.path.join(WEB_DIR, ".env"))

DB_PATH = os.path.join(REPO_ROOT, "pc_components.db")

app = FastAPI(title="PC Configurator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Модели запросов
# ---------------------------------------------------------------------------
class BuildRequest(BaseModel):
    budget: int = Field(..., gt=0, description="Бюджет в рублях")
    candidate_limit: int = Field(5, ge=1, le=15)
    need_gpu: bool = True
    max_case_dimensions: Optional[Dict[str, int]] = None
    desired_case_color: Optional[str] = None
    cpu_brand: Optional[str] = None
    sata_count: int = Field(0, ge=0)
    nvme_count: int = Field(0, ge=0)
    hdd_count: int = Field(0, ge=0)
    sata_sizes: Optional[List[int]] = None
    nvme_sizes: Optional[List[int]] = None
    hdd_sizes: Optional[List[int]] = None
    desired_ram_capacity: Optional[int] = None
    desired_ram_module_count: Optional[int] = None
    desired_ram_tipe: Optional[int] = None
    desired_cpu_cores: Optional[int] = None
    needed_cpu_cores: Optional[int] = None
    desired_vram_capacity: Optional[int] = None
    start_psu_prise: int = Field(0, ge=0)


class AIExtractRequest(BaseModel):
    description: str = Field(..., min_length=3)


class AIExplainRequest(BaseModel):
    description: str = ""
    unsatisfied: List[str] = []
    build_summary: str = ""


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------
def _clean(value: Any) -> Any:
    """Приводит значение к JSON-сериализуемому виду."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return [_clean(x) for x in value]
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    return str(value)


def _serialize_result(result: Optional[Dict], unsatisfied: List[str], timing_ms: int) -> Dict:
    if result is None:
        return {"result": None, "unsatisfied": unsatisfied, "timing_ms": timing_ms}
    return {
        "result": _clean(result),
        "unsatisfied": unsatisfied,
        "timing_ms": timing_ms,
    }


def _build_summary(result: Dict) -> str:
    """Краткая текстовая сводка сборки для нейросети-комментатора."""
    lines = []
    c = result.get("components", {})
    for key, label in (
        ("cpu", "Процессор"),
        ("gpu", "Видеокарта"),
        ("motherboard", "Материнская плата"),
        ("ram", "Оперативная память"),
        ("cooler", "Кулер"),
        ("power_supply", "Блок питания"),
        ("case", "Корпус"),
    ):
        comp = c.get(key)
        if comp:
            lines.append(f"{label}: {comp.get('name')} — {comp.get('price')} руб.")
    for key, label in (
        ("sata_ssd", "SATA SSD"),
        ("nvme_ssd", "NVMe SSD"),
        ("hdd", "HDD"),
    ):
        for item in c.get(key, []):
            lines.append(f"{label}: {item.get('name')} — {item.get('price')} руб.")
    lines.append(f"Итого: {result.get('total_price')} руб. (бюджет {result.get('remaining_budget', 0) + result.get('total_price', 0)})")
    return "\n".join(lines)


def _build(kwargs: Dict) -> Dict:
    """Открывает свежее соединение и вызывает build_pc()."""
    if not os.path.exists(DB_PATH):
        raise HTTPException(500, f"База данных не найдена: {DB_PATH}")
    # Проверка согласованности sizes/count
    for label, cnt_key, sizes_key in (
        ("SATA SSD", "sata_count", "sata_sizes"),
        ("NVMe SSD", "nvme_count", "nvme_sizes"),
        ("HDD", "hdd_count", "hdd_sizes"),
    ):
        sizes = kwargs.get(sizes_key)
        if sizes is not None and len(sizes) != kwargs.get(cnt_key, 0):
            raise HTTPException(400, f"Для {label} длина списка объёмов должна совпадать с количеством накопителей")

    conn = sqlite3.connect(DB_PATH)
    started = time.time()
    try:
        result, unsatisfied = build_pc(db_conn=conn, **kwargs)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, f"Ошибка подбора: {exc}")
    finally:
        try:
            conn.close()
        except Exception:  # noqa: BLE001
            pass
    timing_ms = int((time.time() - started) * 1000)
    return _serialize_result(result, unsatisfied, timing_ms)


# ---------------------------------------------------------------------------
# Статика
# ---------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def index():
    return FileResponse(os.path.join(WEB_DIR, "static", "index.html"))


@app.get("/{filename}", include_in_schema=False)
def static_file(filename: str):
    if filename not in ("style.css", "app.js", "favicon.svg"):
        raise HTTPException(404)
    return FileResponse(os.path.join(WEB_DIR, "static", filename))


@app.get("/icons/{name}", include_in_schema=False)
def icon_file(name: str):
    if not name.endswith(".png") or "/" in name or "\\" in name or ".." in name:
        raise HTTPException(404)
    path = os.path.join(WEB_DIR, "static", "icons", name)
    if not os.path.isfile(path):
        raise HTTPException(404)
    return FileResponse(path)


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------
@app.get("/api/options")
def options():
    """Доступные значения для формы (марки, цвета, объёмы, сокеты)."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    def distinct(table, col, where=None):
        q = f"SELECT DISTINCT {col} FROM {table}"
        if where:
            q += f" WHERE {where}"
        rows = [r[0] for r in cur.execute(q).fetchall()]
        return sorted([x for x in rows if x is not None and x != ""])

    def minmax(table, col):
        row = cur.execute(f"SELECT MIN({col}), MAX({col}) FROM {table}").fetchone()
        return [row[0], row[1]]

    data = {
        "cpu_brands": distinct("cpu", "brand"),
        "case_colors": distinct("cases", "color"),
        "ram_types": [3, 4, 5],
        "ram_module_counts": [1, 2, 4],
        "vram_capacities": sorted(
            {r[0] for r in cur.execute("SELECT DISTINCT video_mem_capacity FROM gpu").fetchall()
             if r[0] not in (None, 0)}
        ),
        "nvme_sizes": sorted(
            {r[0] for r in cur.execute("SELECT DISTINCT capacity FROM ssd_nvme").fetchall()
             if r[0] not in (None, 0)}
        ),
        "sata_sizes": sorted(
            {r[0] for r in cur.execute("SELECT DISTINCT capacity FROM ssd_sata").fetchall()
             if r[0] not in (None, 0)}
        ),
        "hdd_sizes": sorted(
            {r[0] for r in cur.execute("SELECT DISTINCT capacity FROM hdd").fetchall()
             if r[0] not in (None, 0)}
        ),
        "budget_range": minmax("cpu", "price"),
        "counts": {
            t: cur.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in (
                "cpu", "gpu", "ram", "mother_boards", "ssd_sata",
                "ssd_nvme", "hdd", "power_blocks", "cpu_coolers", "cases",
            )
        },
    }
    conn.close()
    return data


@app.post("/api/build")
def api_build(req: BuildRequest):
    kwargs = req.model_dump()
    return _build(kwargs)


@app.post("/api/ai/extract")
def api_ai_extract(req: AIExtractRequest):
    try:
        data = extract_params(req.description)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"Ошибка нейросети: {exc}")
    return data


@app.post("/api/ai/explain")
def api_ai_explain(req: AIExplainRequest):
    if not req.unsatisfied:
        return {"text": ""}
    try:
        text = explain_unsatisfied(
            req.description, req.unsatisfied, req.build_summary
        )
    except RuntimeError as exc:
        raise HTTPException(503, str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"Ошибка нейросети: {exc}")
    return {"text": text}


@app.get("/api/health")
def health():
    return {"status": "ok", "db": os.path.exists(DB_PATH)}
