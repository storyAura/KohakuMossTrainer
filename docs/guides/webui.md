# Web UI

A local browser front end over the same scripts and configs the command line uses: every
form becomes a kogine config file, every action a queued job running `kogine run ...`.

```bash
kohakumoss-webui                      # http://127.0.0.1:8787, opens the browser
kohakumoss-webui --port 9000 --no-browser
```

On Windows, `start.bat` -> menu item 8 does the same. The `webui` extra (FastAPI +
uvicorn) is part of the `cuda` / `xpu` install sets; elsewhere
`uv pip install -e ".[webui]"`.

## Pages

| page | does | command-line equivalent |
| --- | --- | --- |
| 训练 (train) | algo / data / VRAM / precision layers, knob overrides, datasets; data preparation; train | `kohakumoss-config new train`, `scripts/data/*.py`, `scripts/train/moss.py` |
| 出图 / 导出 (tools) | sampling with adapters; exporting a checkpoint; a merged model to ComfyUI int8 | `scripts/sample/sample.py`, `scripts/export/export.py`, `scripts/export/comfy_int8.py` |
| 队列 (queue) | every job, its progress, stop | - |
| 产物 (artifacts) | images, `export/` files and `checkpoints/` of a run directory | - |
| 模型 (models) | whether `models/MOSS-Image-Base` is there; download it | `hf download OpenMOSS-Team/MOSS-Image-Base` |
| 预设 (presets) | save / load the whole train form | - |
| 环境 (environment) | update to the latest version ([Updating](#updating)), GPUs, package versions, the doctor | `python -m kohakumoss.webui.update`, `kohakumoss-doctor` |

## How a form becomes a run

1. The train page picks one layer per group under `configs/moss/` (`algo`, `data`,
   `vram`, `precision`) on top of `configs/moss/_base/base_lora.py`, exactly as
   `kohakumoss-config new train` does. Changing a layer re-reads the composed knobs into
   the form; fields edited by hand keep their value.
2. On submit the server coerces every field to the type of the knob it replaces, keeps
   the ones that differ from the composed layers, and writes
   `configs/user/webui/<RUN_NAME>.py` (plus `<RUN_NAME>_data.py` for the data scripts
   and `<RUN_NAME>.json`, the form itself, for the presets page). "查看配置" shows that
   file before anything runs.
3. The composed knobs go through the train script's own checks
   (`kohakumoss.training.knobs.validate`, the same as `kohakumoss-config check`); any
   problem, a missing path included, rejects the submit with the message.
4. Jobs run one at a time in the order submitted. "训练前自动准备数据" queues
   `inspect_data` -> `cache_text` -> `cache_latents` -> train as one group; a step that
   fails cancels the rest of its group. The caches only encode missing entries, so
   repeating the preparation is cheap.

Number fields take scientific notation (`1e-4`, and `1e4` for whole-number knobs such
as `STEPS`; a fractional value there is rejected). `TARGET_AREA` also takes `W,H`
(`1536,1536`, or `1536x1536`), sent as the product W x H; a square area shows as `W,W`.

The 网络 card lists each `ALGO_KWARGS` key the chosen algorithm layer spells out (LoKr:
`factor`, `full_matrix`, `decompose_both`, ...) as its own field, right below `ALPHA`. The
"全部算法参数" editor under the advanced fields shows the same table and takes any other
LyCORIS argument. Changing the algorithm drops the edits to `ALGO_KWARGS`, since each
algorithm accepts different arguments.

"省内存模式" sets `BASE_PRECISION="int8"` and `SAMPLE_EVERY=0`, the start menu's low-RAM
option.

A saved form that still carries `EXPORT_FORMATS` (the older spelling) loads as the matching
`SAVE_FORMAT` / `SAVE_MERGED`.

## Progress and logs

The server reads the job's output: the `training from step S to N` line gives the
total, each console step line (`step N [loss=... lr=...]`, every `LOG_EVERY` steps) the
progress and the loss curve, a tqdm `n/total [` bar the progress of the cache passes.
The curve's smooth line is an EMA (0.9) of the logged losses. Sample images are read
from `<OUTPUT_DIR>/<RUN_NAME>/samples/` every 20 s while training runs.

A data-preparation + training submission is one group of jobs; the queue page and the
monitor show the group as one entry (status and progress of the step running now).

## Watching a run

The progress card also follows runs the web UI did not start (a command-line `kogine
run`, a run from before a server restart). `GET /api/v1/runs` lists the directories up to
three levels under `runs/` (and next to every run directory the server started) that
hold a `metrics.jsonl`, newest first; a run whose `metrics.jsonl` changed in the last
120 s is shown as running. `GET /api/v1/runs/metrics?run=<dir>&offset=<byte>` returns
the rows (`step`, `time`, `loss`, `lr`) of the complete lines past `offset` and the new
offset, so a poll reads only what was appended; a file shorter than `offset` (a fresh
run moved the old one aside) is read again from byte 0 with `reset`. The total is the
last `training from step S to N` line of `log.txt`, scanned incrementally. Rows come
every `METRICS_EVERY` steps, so the curve of a watched run is as dense as that knob.
With no web UI job running, the card follows the newest running run (else the newest
run); picking a run in its list pins it.

## Updating

The 版本更新 card on the 环境 page checks for updates when it opens
(`GET /api/v1/update`: `git fetch origin`, then the commits the clone lacks) and updates
with one click (`POST /api/v1/jobs/update`, a job running `python -m
kohakumoss.webui.update --live`). It needs a git clone. The source is the current
branch's upstream when that is on `origin`, else `origin`'s default branch, so a local
branch with its own commits follows the official repository.

1. `git merge` brings the new commits in; commits of the clone stay, and so do
   uncommitted edits in files the update does not touch. Files git ignores (`configs/user/`,
   `models/`, `runs/`) are never touched.
2. When `pyproject.toml` changed, the missing packages are installed from the index of the
   installed torch build. The command-line entry points themselves are not reinstalled; a
   new one needs the install helper.
3. When `webui/` changed, the pages are rebuilt with npm; without Node.js they keep their
   old version and the update goes on.
4. The server ends and starts itself again on the same address; the page reloads once the
   new process answers and gets its unsaved form back.

A step that fails, or a stop, puts the code back at the version before the update:

| exit code | why | what to do |
| --- | --- | --- |
| 3 | commits of the clone and the update change the same lines | merge by hand |
| 4 | uncommitted edits in a file the update changes, or an unfinished merge | commit or undo them |
| 5 | an installed package must be replaced; Windows cannot replace files the running server has loaded, and a half-done replacement breaks the environment | close the web UI and use `start.bat` -> menu item 10, the same update without a running server |

An update is refused while a job or a training run is active, and no job is accepted
between its start and the restart.

## Weights picker

`GET /api/v1/weights` lists the folders the WEIGHTS field offers: `models/` and
`models/*` in the repository, and `*/models` and `*/ComfyUI/models` in the folder that
holds the repository (a ComfyUI install next to the checkout). A folder counts when it
has `transformer/` (HF layout) or `diffusion_models/` (ComfyUI layout); ComfyUI folders
with a `moss_image*.safetensors` DiT (directly or one level down) and HF folders are
listed first, the repository's own before the ones beside it. Paths are not resolved, so a symlinked model store keeps its file names.
The field stays editable for any other path.

`GET /api/v1/weights/files?path=<folder>` lists the `.safetensors` names directly in a
ComfyUI folder's `diffusion_models/`, `text_encoders/` and `vae/` (names with `moss`
first), which the TRANSFORMER, TEXT_ENCODER and VAE fields offer for the chosen WEIGHTS;
empty for an HF folder, whose components are subfolders. Only names are returned.

## Limits

- The job list lives in the server process; restarting it forgets the jobs (the
  configs, checkpoints and exports stay on disk).
- One GPU: the form has no device / parallel choice; multi-GPU runs (Linux) use
  `kohakumoss-config new train --gpus N` and the command line.
- Stop on Windows ends the process tree (no graceful SIGTERM there); resume with
  `RESUME = latest`.
- The server listens on 127.0.0.1 and serves only image files under the repository or a
  run directory it started.
