"""Web UI form coercion, config composition and job log parsing (model-free)."""

import re

import pytest

from kohakumoss.cli.config.validate import TRAIN, compose, load_knobs, repo_root
from kohakumoss.webui import forms
from kohakumoss.webui.jobs import line_kind, parse_progress
from tests._util.negative import must_fail

LAYERS = {"algo": "lora", "data": "kohya", "vram": "24g", "precision": "bf16"}


@pytest.mark.parametrize(
    "value, old, want",
    [
        ("2e-4", 1e-4, 2e-4),
        ("50", 100, 50),
        ("1e4", 1000, 10000),
        ("2.5e3", 1000, 2500),
        ("1e-4", 0.01, 1e-4),
        ("true", False, True),
        (False, True, False),
        ("768, 1024", (1024, 1024), (768, 1024)),
        (["a, b", "c"], [], ["a, b", "c"]),
        ([["512", "640"]], [(1024, 1024)], [(512, 640)]),
        ('{"factor": 8}', {}, {"factor": 8}),
        ('{"factor": "1e1", "x": "a"}', {"factor": 8}, {"factor": 10, "x": "a"}),
        ("", None, None),
        ("int8", None, "int8"),
    ],
)
def test_coerce(value, old, want):
    assert forms.coerce(value, old) == want


def test_own_knobs_keeps_only_changes():
    base = {"LR": 1e-4, "SCHEDULE": {"mode": "cosine", "warmup": 100}, "DIM": 32}
    own = forms.own_knobs(base, {"LR": "1e-4", "SCHEDULE.warmup": "50", "DIM": "16"})
    assert own == {"SCHEDULE": {"mode": "cosine", "warmup": 50}, "DIM": 16}
    assert base["SCHEDULE"]["warmup"] == 100
    nl = {"CAPTION": {"template": "nl"}}
    assert (
        forms.own_knobs(nl, {"CAPTION.shuffle": False, "CAPTION.tag_dropout": ""}) == {}
    )
    assert "shuffle" in forms.own_knobs(nl, {"CAPTION.shuffle": True})["CAPTION"]
    must_fail(lambda: _assert_no_error(base, {"NOPE": "1"}), "unknown knob")
    must_fail(lambda: _assert_no_error(base, {"LR": "abc"}), "bad float")


def test_encoder_source_prefers_the_chosen_file(tmp_path):
    te = tmp_path / "qwen3.5_9b_bf16.safetensors"
    te.write_bytes(b"")
    knobs = {"WEIGHTS": str(tmp_path), "TEXT_ENCODER": str(te), "VAE": ""}
    assert forms.encoder_source(knobs, "text_encoder", "TEXT_ENCODER") == str(te)
    assert forms.encoder_source(knobs, "vae", "VAE") == str(tmp_path)


def _assert_no_error(base: dict, values: dict) -> None:
    with pytest.raises(forms.FormError):
        forms.own_knobs(base, values)
    raise AssertionError("FormError raised")


@pytest.mark.parametrize("value", ["2.5", "1e-1", "abc", "inf"])
def test_coerce_int_rejects_non_whole(value):
    with pytest.raises(ValueError):
        forms.coerce(value, 1000)


def test_safe_name():
    assert forms.safe_name("my-lora_v1.2") == "my-lora_v1.2"
    for bad in ("../x", "a/b", "", ".hidden", "x" * 65):
        with pytest.raises(forms.FormError):
            forms.safe_name(bad)


def test_train_starter_layers_and_datasets():
    root = repo_root()
    form = {
        "layers": LAYERS,
        "knobs": {"RUN_NAME": "t1", "LR": "2e-4"},
        "datasets": [{"path": "data/a", "weight": "2"}, {"path": " "}],
        "low_ram": True,
    }
    st, knobs = forms.train_starter(root, form)
    assert [p.stem for p in st.layers[1:]] == [f"{g}_{LAYERS[g]}" for g in LAYERS]
    assert knobs["LR"] == 2e-4 and knobs["BASE_PRECISION"] == "int8"
    assert len(knobs["DATASETS"]) == 1 and knobs["DATASETS"][0]["weight"] == 2.0
    assert knobs["DATASETS"][0]["source"] == "kohya"
    assert knobs == compose(root, TRAIN, st.layers, st.own)
    with pytest.raises(forms.FormError):
        forms.train_starter(root, {**form, "layers": {**LAYERS, "algo": "nope"}})


def test_form_fields_are_current_knobs():
    root = repo_root()
    text = (root / "webui/src/fields.js").read_text(encoding="utf-8")
    tops = {key.partition(".")[0] for key in re.findall(r"key: '([A-Z][\w.]*)'", text)}
    knobs = compose(root, TRAIN, [], {})
    assert len(tops) > 60 and tops <= set(knobs)
    assert "EXPORT_FORMATS" not in tops


def test_algo_kwargs_have_labels_and_reach_the_config():
    root = repo_root()
    text = (root / "webui/src/fields.js").read_text(encoding="utf-8")
    info = text.partition("KWARG_INFO = {")[2].partition("\n}")[0]
    labelled = set(re.findall(r"^  (\w+): \{ label:", info, re.M))
    for path in (root / "configs/moss/algo").glob("algo_*.py"):
        assert set(load_knobs(path).get("ALGO_KWARGS", {})) <= labelled, path.stem
    form = {
        "layers": {**LAYERS, "algo": "lokr"},
        "knobs": {"ALGO_KWARGS": '{"factor": "16", "full_matrix": true}'},
    }
    _, knobs = forms.train_starter(root, form)
    assert knobs["ALGO_KWARGS"] == {"factor": 16, "full_matrix": True}
    form["knobs"]["ALGO_KWARGS"] = '{"factor": "abc"}'
    with pytest.raises(forms.FormError):
        forms.train_starter(root, form)


def test_new_knobs_reach_the_config():
    values = {
        "RUN_NAME": "t2",
        "SAVE_FORMAT": "hf",
        "INT8_COMPUTE": "true",
        "INT8_DGRAD": "",
        "STREAM_LOSS": '{"peak": {"weight": 0.02}}',
        "OUTLIER_DECAY": "",
    }
    _, knobs = forms.train_starter(repo_root(), {"layers": LAYERS, "knobs": values})
    assert knobs["SAVE_FORMAT"] == "hf" and knobs["INT8_COMPUTE"] is True
    assert knobs["INT8_DGRAD"] is None and knobs["OUTLIER_DECAY"] == {}
    assert knobs["STREAM_LOSS"] == {"peak": {"weight": 0.02}}


def test_int8_starter():
    form = {"knobs": {"WEIGHTS": "m.safetensors", "OUT": "o.safetensors"}}
    st, knobs = forms.export_starter(repo_root(), form, forms.COMFY_INT8)
    assert st.script == forms.COMFY_INT8 and st.own == form["knobs"]
    assert knobs["SAVE_DTYPE"] == "bf16"


def test_parse_progress():
    p = {"step": 0, "total": 0, "loss": None, "lr": None}
    assert parse_progress(p, "[12:00:00] [entry] [INFO] training from step 1 to 4000")
    assert p["total"] == 4000
    assert parse_progress(p, "[INFO] step 120 [loss=0.0912 grad_norm=0.3 lr=9.5e-05]")
    assert (p["step"], p["loss"], p["lr"]) == (120, 0.0912, 9.5e-05)
    assert parse_progress(p, " 37%|###   | 68/184 [00:12<00:20,  5.1latent/s]")
    assert (p["step"], p["total"]) == (68, 184)
    assert not parse_progress(p, "[INFO] loading weights")


def test_line_kind():
    assert line_kind("Traceback (most recent call last):") == "err"
    assert line_kind("[12:00:00] [x] [WARNING] slow disk") == "warn"
    assert line_kind("[12:00:00] [x] [INFO] step 1") == "ink"
