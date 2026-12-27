# Setup

Needs Python 3.11. Run every command from the top of the repo.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux and macOS
```

## Install

**With an NVIDIA graphics card**, install the GPU build of PyTorch first:

```
pip install torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cu126
```

**Everyone:**

```
pip install -r requirements.txt
```

**With an NVIDIA graphics card**, then swap ONNX Runtime for its GPU build. The two cannot be
installed side by side:

```
pip uninstall -y onnxruntime
pip install onnxruntime-gpu==1.26.0
```

Version 1.26.0 is the last one for CUDA 12, which this PyTorch uses. Newer ones fall back to the CPU.

To run only the tests, you need no model, video or graphics card:

```
pip install -c requirements.txt pytest pyyaml
pytest
```

## Get the clip and the weights

- Clip: see [data/README.md](data/README.md).
- Weights: download [yolo26s.pt](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s.pt)
  from Ultralytics and save it as `weights/yolo26s.pt`.

Both stay out of git.

## Run

```
python report.py                # turn the published tracks into counts
python track.py                 # find and follow people yourself, save the tracks
python report.py --tracks outputs/tracks.csv   # turn your own tracks into counts
python compare.py               # compare the counts with a hand count, see examples/README.md
python compare.py --report outputs/report.json   # compare the counts from your own tracks
python blur.py                  # blur every face, needs the clip and ffmpeg
python annotate.py              # make the annotated video, needs the blurred minute and ffmpeg
python export.py                # save the model as ONNX, needed by the benchmark
python benchmark.py --trial     # check the benchmark works, using a few frames
python benchmark.py             # compare speeds; close other programs and plug in first
python room_picture.py          # make the grey room picture for the heatmap, needs blur.py's video
python demo.py                  # make the demo video and GIF, see below
streamlit run dashboard.py      # open the dashboard, on this computer only
streamlit run dashboard.py -- --tracks outputs/tracks.csv   # the dashboard for your own tracks
```

The scripts read `configs/meva-cafe.yaml`, which holds the door lines, counter zone, chosen minute,
model settings and limits. All take `--config` to use another file; the dashboard needs `-- --config`.

The published tracks and the room picture are in `results/`, so `report.py` and the dashboard need no clip, weights or
graphics card. `track.py` saves in `outputs/` and leaves the published tracks alone. Each report is
saved beside its tracks file. The benchmark saves `results/speed.json`.

`compare.py` saves the comparison beside the report it compares, so comparing your own tracks leaves the
published one alone. It reads the hand count from `results/hand_count.csv`, or from the file given with
`--hand-count`.

`blur.py` saves the blurred minute and a blurred picture of the room in `outputs/blurred/`. Anything
you publish must be made from those two files, never from the clip. `room_picture.py` uses the blurred
minute.

To save a picture of the dashboard, leave it running and run `python screenshot.py outputs/dashboard.png`
in another terminal. This needs Microsoft Edge or Chrome.

`annotate.py` reads the blurred minute, the published tracks and `results/report.json`, so run `blur.py`
and `report.py` first. It saves `outputs/annotated/minute.mp4`.

`demo.py` makes the captioned demo video and the GIF for the README, both silent, in `outputs/demo/`. It
uses the blurred minute, the report, `results/comparison.json` from `compare.py`, and a picture of the
dashboard showing that comparison. After `compare.py`, leave the dashboard running and take the picture in
another terminal. The narrow width keeps its text large enough to read in the video:

```
python screenshot.py outputs/demo/dashboard.png --width 1000 --scale 2
python demo.py
```

It stops if the comparison was made from a different report, or if the picture is older than the
comparison. To try it with made-up numbers, add `--draft`, which marks every frame.
