# Retail footfall analytics

Turns one minute of ordinary café camera video into how many people came in and went out, how long customers
spent at the counter, and where people spent time.

<!-- TODO ticket-23: replace the next line with the GIF. Copy outputs/demo/demo.gif (made by demo.py) to results/demo.gif and link it as an image, with alt text saying what it shows. -->
*Moving picture: not added yet.*

<!-- TODO ticket-23: replace the next line with a link to the demo video, outputs/demo/demo.mp4, once it is attached to a GitHub release. -->
*Demo video of about a minute, with captions and no sound: not added yet.*

People are followed by position and movement only. There is no face recognition, and faces are blurred in
everything published here.

This is a demo on one short stock clip, not a finished product.

## The dashboard

![The dashboard: 2 came in, 4 went out, 3 counter visits, 29 seconds average time at the counter. Below are the visits along the minute, a floor heatmap, entries and exits by door, and the hand-count comparison](results/dashboard.png)

It shows, from top to bottom:

1. four main numbers: entries, exits, counter visits and average time at the counter
2. each counter visit along the minute
3. a heatmap of the open customer floor
4. entries and exits at each of the three doors
5. the comparison with a hand count

In this minute the tool counted **2 entries, 4 exits and 3 counter visits**. The nearest door (door 1) had 1 entry and
3 exits, the far door (door 3) had 1 of each, and the middle door had none. The average time at the counter, 29 seconds,
comes from one visit only. The other two were cut off by the start or end of the minute, so they lasted at least 5 and
at least 23 seconds.

## How it compares with a hand count

One person watched the same minute and counted by hand before seeing the tool's results. The comparison uses the
tool's first full run, whatever it shows.

| | Hand count | Tool | Matched | Missed | False |
|---|---|---|---|---|---|
| Entries | 2 | 2 | 1 | 1 | 1 |
| Exits | 4 | 4 | 4 | 0 | 0 |
| Counter visits | 4 | 3 | 3 | 1 | 0 |

- **Matched:** the hand count and the tool agree. An entry or exit must be at the same door, in the same direction and
  within 2 seconds. Counter visits must overlap in time.
- **Missed:** in the hand count only.
- **False:** in the tool's results only.

Only one matched visit was complete on both sides. The tool timed it 1.1 seconds longer than the hand count did.

There is no accuracy percentage, because one minute is too short for one to mean much.

### Every miss and false count, explained

Times are from the start of the full clip.

- **Entry at the far door, counted as one missed and one false.** The hand count has it at 1:49 and the tool at 1:51.4.
  The footage shows the same person. They come through the door at about 1:49, but the counting line is a few steps
  inside, and they reach it about 2 seconds later. The gap is 2.4 seconds, just over the 2-second limit. The limit was
  set before the comparison, so the result stays as it is.
- **Counter visit from 1:06 to 1:34, missed.** Two people stood side by side at the counter. The tool followed the second
  person there for about 2 seconds, less than the 3 seconds a visit needs. After that the first person hid most of them from
  the camera, all but part of their head, until they both left. So the tool counted one visit instead of two.

Neither comes from a mistake in the counting code. The results, lines and limits were not changed after the comparison.
A later review of the code corrected a rare case in how visits cut off by the start or end of the minute are marked. It
changes no published number.

### How the hand count was made

The person who counted added this note:

> Counter visits were revised once, after a rules check and before seeing any tool results. The revision added the person
> already there at 1:00 and listed the pair as two people.

They also noted an exit at the middle door at 2:01. It is after the minute ends, so it is not counted. The full hand count
is in [results/hand_count.csv](results/hand_count.csv), and every match is in
[results/comparison.json](results/comparison.json).

## Speed

**On this laptop it is fast enough for live video.** The full pipeline ran at 82.2 frames per second (FPS), and the
clip has 30. This was measured on a saved file, not on a live camera.

| Setup | Ran on | FPS | p50 ms | p95 ms |
|---|---|---|---|---|
| Detection, PyTorch on CPU | 13th Gen Intel(R) Core(TM) i7-13650HX | 18.2 | 54.8 | 60.9 |
| Detection, PyTorch on GPU | NVIDIA GeForce RTX 4060 Laptop GPU | 93.0 | 10.3 | 14.3 |
| Detection, ONNX on CPU | 13th Gen Intel(R) Core(TM) i7-13650HX | 30.8 | 32.7 | 36.0 |
| Detection, ONNX on GPU | NVIDIA GeForce RTX 4060 Laptop GPU | 126.6 | 7.2 | 11.2 |
| Full pipeline, ONNX on GPU | NVIDIA GeForce RTX 4060 Laptop GPU | 82.2 | 12.0 | 13.1 |

- **Detection** is finding the people in a frame. **Full pipeline** is reading the frame, finding people and following
  them. Counting and drawing the video are not included.
- **p50** and **p95** are the times within which half and 95% of frames were done.
- **What was timed:** the same 300 frames, three times for each setup, after 20 warm-up frames. The table shows the run
  with the middle FPS.
- **Settings:** float32 numbers and a 384x640 input picture in every row.
- **Computer:** a Windows 11 laptop with 24 GB of memory, plugged in, with the processor and graphics card named in the
  table.

Two things to know:

- The full-pipeline row finds people with ONNX on the graphics card, the fastest setup. `track.py`, which made the
  published tracks, uses PyTorch. So this is not the speed of the run behind the counts.
- The graphics card already showed 20% load just before the measurement started, so it was not fully idle. The
  graphics card rows may be affected.

Every run and all software versions are in [results/speed.json](results/speed.json).

## How it works

1. **Find and follow people.** A YOLO model (`yolo26s`) finds people in each frame, and ByteTrack links them over time.
   Each track has an ID. One person can end up with several, for example after being hidden for a while.
2. **Count entries and exits.** Each door has a line on the floor. A track counts once it is clearly past the line, so
   hovering in the doorway counts as nothing.
3. **Time counter visits.** A visit is a stay of at least 3 seconds in the area in front of the counter. A short
   absence of up to 2 seconds does not end it.
4. **Report.** One results file feeds the video, the dashboard and the comparison.

The lines, counter area and limits are in [configs/meva-cafe.yaml](configs/meva-cafe.yaml). The terms are explained in
[CONTEXT.md](CONTEXT.md).

## How to run it

### Get the published counts

This needs Python 3.11, but no video, model or graphics card. The tracks from the first full run are in this repo.

```
git clone https://github.com/Om-Kulkarni/retail-footfall-analytics.git
cd retail-footfall-analytics
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux and macOS
pip install -c requirements.txt pytest pyyaml
python report.py
```

Use only the `activate` line for your system. The counts are saved in `results/report.json`. Run `pytest` to check the
counting rules.

They should be the same as the published file, so `git diff` shows no change.

### Open the dashboard or run everything

Follow [SETUP.md](SETUP.md) for the full install, including graphics card steps. Then:

```
python report.py
streamlit run dashboard.py
```

The dashboard also works from the published tracks. To find and follow people yourself, get the clip
([data/README.md](data/README.md)) and the model weights, then use the commands in [SETUP.md](SETUP.md#run). To compare with
your own hand count, see [examples/README.md](examples/README.md).

## Limits

**How the test was set up**

- It is one minute of one clip from one camera. It does not show how well this would work in another place.
- This minute was chosen because it tracks well.
- The door lines, the counter area and the rule for hidden feet were set on this same clip. That rule skips a box less
  than 2.2 times as tall as it is wide. Expect worse results on new video without new settings.
- One person did the hand count, so it may contain mistakes too.

**What the numbers mean**

- Crossings are not unique people. Someone who leaves and comes back is counted again.
- One person can get several IDs. That can split one counter visit into two, or lose an entry or exit.
- A visit already under way when the minute starts, or still under way when it ends, is shown as "at least" and left out
  of the average.
- The tool cannot tell staff from customers. Staff are left out of counter visits only because the counter area covers
  the customer side.
- Time spent in the seats is not measured, and the heatmap leaves out the seats and the staff side.

**Where tracking goes wrong**

- People standing close together can hide each other, so one of them may not be counted. It happened once in this minute.
- An ID sometimes passes from one person to another.
- One person briefly has two IDs at once.
- At the middle door, a seated person hides the feet of people behind them. Someone using that door with their feet hidden
  could be missed.
- The feet of the customers closest to the camera are cut off by the bottom of the picture, so their position is less
  exact.
- Running the tracking on another computer may give slightly different tracks. The tracks file in this repo is the
  reference.

**What was changed in the footage**

- The published video and pictures are not the original footage. It was shortened to one minute, annotated with markers
  and counts, and blurred over faces and the seating.

## Licence and clip credit

**Code:** [AGPL-3.0](LICENSE). In short, if you share this code or a changed version, or let people use a changed version over
a network, you must offer them its source code under the same licence. The licence text is what counts.

**Ultralytics:** the YOLO model and tracking come from [Ultralytics](https://github.com/ultralytics/ultralytics), which is
also AGPL-3.0. Ultralytics sells an [Enterprise License](https://www.ultralytics.com/license) for use without the AGPL-3.0
terms. This repo does not give you one.

**Clip:** `2018-03-15.15-40-00.15-45-00.school.G421.r13` from the [MEVA dataset](https://mevadata.org), licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes made: shortened to 1:00 to 2:00, faces and seating
blurred, and markers, lines and counts added. The demo video and GIF also change its speed. The room picture combines
many frames into one grey picture. The clip itself is not in this repo; [data/README.md](data/README.md) says where to
get it.
