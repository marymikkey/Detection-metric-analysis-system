# Detection metric analysis system

Система для сравнения детекторов объектов на нескольких датасетах. Берёт модели и датасеты из конфигурации запуска, прогоняет модели, считает COCO-метрики, разбирает ошибки детекции и показывает всё в веб-интерфейсе.

## Что делает

- **EDA** — статистика по test-сплиту датасета в формате YOLO: число изображений и объектов, классы, размеры и положение боксов, проверка разметки, условия съёмки.
- **Валидация** — запуск каждой модели на каждом датасете, перевод разметки YOLO в COCO, расчёт метрик через `pycocotools`: mAP@0.5, mAP@0.5:0.95, AP по размерам объектов (small / medium / large), Precision, Recall, F1. Результаты пишутся в Markdown-отчёт и в PostgreSQL.
- **Ошибки детекции** — разбор предсказаний по типам: false positive, false negative, низкий IoU, низкая уверенность, дубликат. Пороги по умолчанию: уверенность 0.4, IoU 0.5.
- **Веб-интерфейс** — пять шагов: конфигурация → EDA → валидация → результаты → ошибки детекции.

## Структура

```
backend_api.py          команды для веб-интерфейса: setup, eda, validation, results, detection-errors
eval_all_coco.py        прогон моделей и расчёт COCO-метрик
db_interface.py         работа с PostgreSQL: конфигурации запусков, эксперименты, метрики
eval_scripts/           обёртки моделей: YOLO и YOLO + SAHI
find_errors_5types_new.py   разбор ошибок детекции по пяти типам
fedor_parse.py          подготовка JSON с ошибками для интерфейса
eda/                    EDA датасетов (описание в eda/README.md)
db/schema.sql           схема базы данных
site/detector-app/      веб-интерфейс на React + Vite
coco_test_metrics/      пример: разметка в COCO и статистика прогона
anti_uav_results.md     пример отчёта
tests/                  модульные тесты
```

## Как запустить

### 1. База данных

```bash
createdb pr_bd
psql -d pr_bd -f db/schema.sql
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/pr_bd
```

Запуск описывается в таблицах `datasets`, `models`, `eval_profiles` и `run_configs`, а связи между ними — в `run_config_datasets` и `run_config_models`. По умолчанию используется конфигурация `run_all_current`. Проверить её можно так:

```bash
python db_interface.py ping
python db_interface.py show run_all_current
```

### 2. Валидация

```bash
pip install -r requirements.txt
python eval_all_coco.py -r run_all_current
```

Без базы можно передать конфиг в YAML: `python eval_all_coco.py -c path/to/config.yaml`.

### 3. Веб-интерфейс

```bash
cd site/detector-app
npm install
npm run dev
```

Интерфейс откроется на http://localhost:5173. Dev-сервер Vite вызывает `backend_api.py` через Python, поэтому база и зависимости из шага 2 должны быть доступны.

## Как подключить свою модель

В базе у модели указываются путь к весам и путь к скрипту. Скрипт должен содержать функцию

```python
def predict(weights: str, data_cfg: dict, params: dict, preds_outfile: str) -> str:
    ...
    return preds_outfile  # JSON с предсказаниями в формате COCO
```

Примеры — в `eval_scripts/yolo_base.py` и `eval_scripts/yolo_with_sahi.py`.

## Пример результата

Anti-UAV, видимый диапазон, день, две последовательности (`anti_uav_results.md`):

| Модель | mAP@0.5 | mAP@0.5:0.95 | Precision | Recall | F1 |
|---|---|---|---|---|---|
| yolo12s_120326_base | 0.6329 | 0.1763 | 0.2320 | 0.3282 | 0.2719 |
| best_base | 0.8146 | 0.4016 | 0.4745 | 0.5094 | 0.4913 |

## Тесты

```bash
pip install -r requirements.txt pytest
pytest -v
```

Тесты не требуют базы, весов и датасетов: тяжёлые зависимости подменяются заглушками. Подробнее — в `tests/README.md`.
