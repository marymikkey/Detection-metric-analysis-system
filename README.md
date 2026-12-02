# Detection metric analysis system

Система для сравнения детекторов объектов на нескольких датасетах. Берёт модели и датасеты из конфигурации запуска в PostgreSQL, прогоняет модели, считает COCO-метрики, разбирает ошибки детекции и показывает всё в веб-интерфейсе.

## Что делает

- **EDA** — статистика по test-сплиту датасета в формате YOLO: число изображений и объектов, классы, размеры и положение боксов, разрешения, условия съёмки.
- **Валидация** — запуск каждой модели на каждом датасете и расчёт метрик:
  - mAP@0.5, mAP@0.5:0.95, AP для small / medium / large объектов — через `pycocotools`;
  - Precision, Recall, F1 — при IoU 0.5 и уверенности не ниже `pr_conf_threshold` (по умолчанию 0.25, задаётся в параметрах профиля оценки).

  Результаты пишутся в Markdown-отчёт и в базу.
- **Ошибки детекции** — разбор предсказаний по типам: false positive, false negative, низкий IoU, низкая уверенность, дубликат.
- **Веб-интерфейс** — пять шагов: конфигурация → EDA → валидация → результаты → ошибки детекции.

## Структура

```
backend/
  api.py                  команды для интерфейса: setup, eda, validation, results, detection-errors
  eval_all_coco.py        прогон моделей и расчёт метрик
  db_interface.py         PostgreSQL: конфигурации запусков, эксперименты, метрики
  eval_scripts/           обёртки моделей: YOLO и YOLO + SAHI
  find_errors.py          разбор ошибок детекции из файлов разметки и предсказаний
  prepare_errors_json.py  подготовка JSON с ошибками для интерфейса
frontend/                 веб-интерфейс на React + Vite
eda/                      отдельный скрипт EDA (описание в eda/README.md)
db/schema.sql             схема базы данных
examples/anti_uav/        пример прогона на Anti-UAV: отчёт и разметка в COCO
tests/                    модульные тесты
```

## Как запустить

### 1. База данных

```bash
createdb pr_bd
psql -d pr_bd -f db/schema.sql
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/pr_bd
```

Запуск описывается в таблицах `datasets`, `models`, `eval_profiles` и `run_configs`, связи — в `run_config_datasets` и `run_config_models`. Имя конфигурации берётся из `RUN_CONFIG`, по умолчанию `run_all_current`.

```bash
python backend/db_interface.py ping
python backend/db_interface.py show run_all_current
```

### 2. Валидация

```bash
pip install -r requirements.txt
python backend/eval_all_coco.py
```

Отчёт и кэш разметки сохраняются в `backend/`. Без базы можно передать конфиг в YAML: `python backend/eval_all_coco.py -c path/to/config.yaml`.

### 3. Веб-интерфейс

```bash
cd frontend
npm install
npm run dev
```

Интерфейс откроется на http://localhost:5173. Dev-сервер Vite вызывает `backend/api.py`, поэтому база и Python-зависимости должны быть доступны. Если Python запускается не командой `python`, задайте путь в переменной `PYTHON`.

## Как подключить свою модель

В таблице `models` указываются путь к весам и путь к скрипту. Скрипт должен содержать функцию

```python
def predict(weights: str, data_cfg: dict, params: dict, preds_outfile: str) -> str:
    ...
    return preds_outfile  # JSON с предсказаниями в формате COCO
```

`params` — параметры профиля оценки. Примеры — в `backend/eval_scripts/`.

## Пример

`examples/anti_uav/results.md` — прогон двух моделей YOLO на Anti-UAV (видимый диапазон, день). Колонки Precision, Recall и F1 в этом отчёте посчитаны до исправления расчёта и на самом деле содержат AR@1 и AR@10; mAP верны.

| Датасет | Модель | mAP@0.5 | mAP@0.5:0.95 |
|---|---|---|---|
| 1 последовательность | yolo12s_120326_base | 0.4183 | 0.0697 |
| 1 последовательность | best_base | 0.8733 | 0.3724 |
| 2 последовательности | yolo12s_120326_base | 0.6329 | 0.1763 |
| 2 последовательности | best_base | 0.8146 | 0.4016 |

## Тесты

```bash
pip install -r requirements.txt pytest
pytest -v
```

Тесты не требуют базы, весов и датасетов. Подробнее — в `tests/README.md`.
