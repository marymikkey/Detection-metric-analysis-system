"""
Tests for eval_model_on_dataset_coco() -- the actual metric pipeline.

To keep tests deterministic and free of heavy dependencies (no real YOLO,
no real images, no real COCOeval evaluation loop) we mock:

* eval_all_coco.COCO         -- returns a stub with .dataset and .loadRes()
* eval_all_coco.COCOeval     -- returns a stub with controllable .stats
  (only AP values are taken from .stats; precision and recall are computed
  by precision_recall_at() from the predictions and the ground truth)
* importlib.util.spec_from_file_location / module_from_spec -- so the
  dynamically loaded "predict" script is replaced with a fake module.
"""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import eval_all_coco as eac


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _stub_coco(annotations, images=None):
    """Return an object that quacks like pycocotools.COCO for our usage."""
    if images is None:
        images = [{"id": 1, "file_name": "a.jpg", "width": 100, "height": 100}]
    coco = MagicMock()
    coco.dataset = {"images": images, "annotations": annotations}
    # loadRes is called inside the function but not used unless we go past
    # the "no preds" branch -- we override it on a per-test basis if needed.
    return coco


def _patch_predict_module(predict_fn):
    """Swap importlib so spec_from_file_location returns a fake predict module."""
    fake_module = SimpleNamespace(predict=predict_fn)
    fake_spec = MagicMock()
    fake_spec.loader.exec_module = lambda m: None

    return [
        patch.object(eac.importlib.util, "spec_from_file_location",
                     return_value=fake_spec),
        patch.object(eac.importlib.util, "module_from_spec",
                     return_value=fake_module),
    ]


GT_BOX = {"id": 1, "image_id": 1, "category_id": 0, "bbox": [0, 0, 10, 10],
          "area": 100, "iscrowd": 0}


def _data_cfg(images_dir, labels_dir, name="object"):
    return {
        "short":  "ds",
        "path":   "/dummy.yaml",
        "images": str(images_dir),
        "labels": str(labels_dir),
        "names":  [name],
        "desc":   "",
    }


# ---------------------------------------------------------------------------
# default_metrics branch: predict produced an empty preds file
# ---------------------------------------------------------------------------
def test_returns_default_metrics_when_preds_file_empty(tmp_path):
    coco_cache = tmp_path / "coco"; coco_cache.mkdir()
    pred_cache = tmp_path / "pred"; pred_cache.mkdir()

    # pre-existing coco.json so yolo_to_coco isn't called
    (coco_cache / "ds.json").write_text("{}")

    def fake_predict(weights, cfg, params, outfile):
        Path(outfile).write_text("")  # empty
        return outfile

    with patch.object(eac, "COCO", return_value=_stub_coco([{"area": 100}])), \
         patch.object(eac, "COCOeval") as mock_eval, \
         _patch_predict_module(fake_predict)[0], \
         _patch_predict_module(fake_predict)[1]:

        out = eac.eval_model_on_dataset_coco(
            weights="w.pt",
            data_cfg=_data_cfg(tmp_path / "imgs", tmp_path / "lbls"),
            params={},
            coco_cache=coco_cache,
            pred_cache=pred_cache,
            script_path="/fake.py",
            model_name="m",
        )

    # COCOeval must NOT have been used -- we returned defaults early
    mock_eval.assert_not_called()

    assert out["mAP@0.5"] == 0.0
    assert out["mAP@0.5:0.95"] == 0.0
    assert out["AP_small"] == -1
    assert out["Precision"] == 0.0
    assert out["Recall"] == 0.0
    assert out["F1"] == 0.0
    assert out["counts"]["small"] == 1
    assert out["counts"]["medium"] == 0


def test_returns_default_metrics_when_preds_file_has_empty_array(tmp_path):
    coco_cache = tmp_path / "coco"; coco_cache.mkdir()
    pred_cache = tmp_path / "pred"; pred_cache.mkdir()
    (coco_cache / "ds.json").write_text("{}")

    def fake_predict(weights, cfg, params, outfile):
        Path(outfile).write_text("[]")  # valid json, but empty
        return outfile

    with patch.object(eac, "COCO", return_value=_stub_coco([{"area": 100}])), \
         patch.object(eac, "COCOeval") as mock_eval, \
         _patch_predict_module(fake_predict)[0], \
         _patch_predict_module(fake_predict)[1]:

        out = eac.eval_model_on_dataset_coco(
            weights="w.pt",
            data_cfg=_data_cfg(tmp_path / "imgs", tmp_path / "lbls"),
            params={},
            coco_cache=coco_cache,
            pred_cache=pred_cache,
            script_path="/fake.py",
            model_name="m",
        )

    mock_eval.assert_not_called()
    assert out["F1"] == 0.0


# ---------------------------------------------------------------------------
# Successful path: COCOeval returns known stats -> we verify F1 derivation
# ---------------------------------------------------------------------------
def test_metrics_assembled_from_cocoeval_stats(tmp_path):
    """
    AP values come from pycocotools.COCOeval.summarize():
        mAP@0.5:0.95 = stats[0]
        mAP@0.5      = stats[1]
        AP_small     = stats[3]
        AP_medium    = stats[4]
        AP_large     = stats[5]
    Precision and Recall are computed at IoU 0.5 and score >= 0.25:
    one matched box + one false positive -> P = 0.5, R = 1.0.
    """
    coco_cache = tmp_path / "coco"; coco_cache.mkdir()
    pred_cache = tmp_path / "pred"; pred_cache.mkdir()
    (coco_cache / "ds.json").write_text("{}")

    def fake_predict(weights, cfg, params, outfile):
        # write something non-empty so we go past the early-return branch
        Path(outfile).write_text(json.dumps([
            {"image_id": 1, "category_id": 0,
             "bbox": [0, 0, 10, 10], "score": 0.9},
            {"image_id": 1, "category_id": 0,
             "bbox": [50, 50, 10, 10], "score": 0.8},
        ]))
        return outfile

    fake_coco = _stub_coco([GT_BOX])
    fake_coco.loadRes = MagicMock(return_value=MagicMock())

    fake_eval = MagicMock()
    # stats: [mAP, mAP@0.5, mAP@0.75, AP_s, AP_m, AP_l, P, R, ...]
    fake_eval.stats = [0.55, 0.80, 0.42, 0.10, 0.30, 0.70, 0.8, 0.6]

    with patch.object(eac, "COCO", return_value=fake_coco), \
         patch.object(eac, "COCOeval", return_value=fake_eval), \
         _patch_predict_module(fake_predict)[0], \
         _patch_predict_module(fake_predict)[1]:

        out = eac.eval_model_on_dataset_coco(
            weights="w.pt",
            data_cfg=_data_cfg(tmp_path / "imgs", tmp_path / "lbls"),
            params={},
            coco_cache=coco_cache,
            pred_cache=pred_cache,
            script_path="/fake.py",
            model_name="m",
        )

    assert out["mAP@0.5:0.95"] == pytest.approx(0.55)
    assert out["mAP@0.5"]      == pytest.approx(0.80)
    assert out["AP_small"]     == pytest.approx(0.10)
    assert out["AP_medium"]    == pytest.approx(0.30)
    assert out["AP_large"]     == pytest.approx(0.70)
    assert out["Precision"]    == pytest.approx(0.5)
    assert out["Recall"]       == pytest.approx(1.0)
    assert out["F1"] == pytest.approx(2 * 0.5 * 1.0 / (0.5 + 1.0), rel=1e-6)


def test_perfect_predictions_give_f1_one(tmp_path):
    """A single prediction that exactly matches the only GT box gives P = R = F1 = 1."""
    coco_cache = tmp_path / "coco"; coco_cache.mkdir()
    pred_cache = tmp_path / "pred"; pred_cache.mkdir()
    (coco_cache / "ds.json").write_text("{}")

    def fake_predict(weights, cfg, params, outfile):
        Path(outfile).write_text(json.dumps(
            [{"image_id": 1, "category_id": 0, "bbox": [0, 0, 10, 10], "score": 0.99}]
        ))
        return outfile

    fake_coco = _stub_coco([GT_BOX])
    fake_coco.loadRes = MagicMock(return_value=MagicMock())

    fake_eval = MagicMock()
    fake_eval.stats = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]

    with patch.object(eac, "COCO", return_value=fake_coco), \
         patch.object(eac, "COCOeval", return_value=fake_eval), \
         _patch_predict_module(fake_predict)[0], \
         _patch_predict_module(fake_predict)[1]:

        out = eac.eval_model_on_dataset_coco(
            weights="w.pt",
            data_cfg=_data_cfg(tmp_path / "imgs", tmp_path / "lbls"),
            params={},
            coco_cache=coco_cache,
            pred_cache=pred_cache,
            script_path="/fake.py",
            model_name="m",
        )

    assert out["F1"] == pytest.approx(1.0, rel=1e-9)
    assert out["Precision"] == 1.0
    assert out["Recall"] == 1.0


def test_zero_precision_and_recall_give_zero_f1_without_division_error(tmp_path):
    """A prediction below the score threshold is ignored: P = R = 0, F1 = 0 without errors."""
    coco_cache = tmp_path / "coco"; coco_cache.mkdir()
    pred_cache = tmp_path / "pred"; pred_cache.mkdir()
    (coco_cache / "ds.json").write_text("{}")

    def fake_predict(weights, cfg, params, outfile):
        Path(outfile).write_text(json.dumps(
            [{"image_id": 1, "category_id": 0, "bbox": [0, 0, 1, 1], "score": 0.1}]
        ))
        return outfile

    fake_coco = _stub_coco([GT_BOX])
    fake_coco.loadRes = MagicMock(return_value=MagicMock())

    fake_eval = MagicMock()
    fake_eval.stats = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]

    with patch.object(eac, "COCO", return_value=fake_coco), \
         patch.object(eac, "COCOeval", return_value=fake_eval), \
         _patch_predict_module(fake_predict)[0], \
         _patch_predict_module(fake_predict)[1]:

        out = eac.eval_model_on_dataset_coco(
            weights="w.pt",
            data_cfg=_data_cfg(tmp_path / "imgs", tmp_path / "lbls"),
            params={},
            coco_cache=coco_cache,
            pred_cache=pred_cache,
            script_path="/fake.py",
            model_name="m",
        )

    assert out["F1"] == pytest.approx(0.0, abs=1e-9)


# ---------------------------------------------------------------------------
# precision_recall_at: matching rules
# ---------------------------------------------------------------------------
def _gt(img, box, cat=0):
    return {"image_id": img, "category_id": cat, "bbox": box, "iscrowd": 0}


def _det(img, box, score, cat=0):
    return {"image_id": img, "category_id": cat, "bbox": box, "score": score}


def test_pr_duplicate_detection_counts_as_false_positive():
    gts = [_gt(1, [0, 0, 10, 10])]
    dets = [_det(1, [0, 0, 10, 10], 0.9), _det(1, [1, 0, 10, 10], 0.8)]
    p, r = eac.precision_recall_at(gts, dets)
    assert p == pytest.approx(0.5)
    assert r == pytest.approx(1.0)


def test_pr_low_iou_and_wrong_class_do_not_match():
    gts = [_gt(1, [0, 0, 10, 10])]
    dets = [_det(1, [8, 8, 10, 10], 0.9), _det(1, [0, 0, 10, 10], 0.9, cat=1)]
    p, r = eac.precision_recall_at(gts, dets)
    assert p == 0.0
    assert r == 0.0


def test_pr_confidence_threshold_filters_detections():
    gts = [_gt(1, [0, 0, 10, 10]), _gt(2, [0, 0, 10, 10])]
    dets = [_det(1, [0, 0, 10, 10], 0.9), _det(2, [0, 0, 10, 10], 0.1)]
    p, r = eac.precision_recall_at(gts, dets, conf_thr=0.25)
    assert p == pytest.approx(1.0)
    assert r == pytest.approx(0.5)


def test_pr_conf_threshold_is_taken_from_params_and_not_passed_to_model(tmp_path):
    coco_cache = tmp_path / "coco"; coco_cache.mkdir()
    pred_cache = tmp_path / "pred"; pred_cache.mkdir()
    (coco_cache / "ds.json").write_text("{}")
    seen = {}

    def fake_predict(weights, cfg, params, outfile):
        seen.update(params)
        Path(outfile).write_text(json.dumps([_det(1, [0, 0, 10, 10], 0.5)]))
        return outfile

    fake_coco = _stub_coco([GT_BOX])
    fake_coco.loadRes = MagicMock(return_value=MagicMock())
    fake_eval = MagicMock()
    fake_eval.stats = [0.0] * 12

    with patch.object(eac, "COCO", return_value=fake_coco), \
         patch.object(eac, "COCOeval", return_value=fake_eval), \
         _patch_predict_module(fake_predict)[0], \
         _patch_predict_module(fake_predict)[1]:
        out = eac.eval_model_on_dataset_coco(
            weights="w.pt",
            data_cfg=_data_cfg(tmp_path / "imgs", tmp_path / "lbls"),
            params={"pr_conf_threshold": 0.6, "imgsz": 640},
            coco_cache=coco_cache,
            pred_cache=pred_cache,
            script_path="/fake.py",
            model_name="m",
        )

    assert "pr_conf_threshold" not in seen
    assert seen["imgsz"] == 640
    assert out["Precision"] == 0.0
    assert out["Recall"] == 0.0
