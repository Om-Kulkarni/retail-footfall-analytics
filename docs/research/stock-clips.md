# Candidate stock clips

Research for [issue 2](https://github.com/Om-Kulkarni/retail-footfall-analytics/issues/2). Checked 23 December 2026.

The demo needs (a) people crossing a clear entrance line and (b) people stopping at a counter or display. Ideal: fixed raised camera, feet visible, 5 to 30 people, 30 seconds or longer, 25 or 30 fps, real shop, and a licence that allows commercial use.

## Short answer

- **Best option: a five-minute MEVA café clip.** It has doors, a serving counter, a fixed raised camera, traffic both ways and a CC BY 4.0 licence. It might cover both needs alone. It is a staged café with consenting actors, not a shop.
- **Best real shop scene: Intel's store aisle clip.** It suits dwell time only and shows about three people.
- **Ordinary stock sites had nothing that meets the brief.** The clips found there were short, handheld, time-lapse, at eye level or restricted.
- **No clip was watched from start to finish.** Neither MEVA clip has been seen at all, only a still from the same camera. Watch them before choosing.

How each fact is known:

- **Saw**: seen in a preview, still or player
- **Read**: stated on the source's page or in its data files
- **Inferred**: worked out, not confirmed

## Shortlist

| # | Clip | Suits | Length | Size and fps | Main weakness |
|---|---|---|---|---|---|
| 1 | MEVA café, 15 March, 15:40 | Both | 5 min | 1920x1072, 30 | Clip not viewed; three doors |
| 2 | MEVA café, 13 March, 17:05 | Entrance | 5 min | 1920x1072, 30 | Clip not viewed; three doors |
| 3 | Intel store aisle | Dwell | 65 s | 720x404, 59.94 | About three people |
| 4 | CAVIAR shop front | Entrance | 64 s | 384x288, 25 | Very low resolution |
| 5 | Pyrkon event hall | Dwell, weak | 3 min 47 s | 3840x2160, fps unknown | Camera drifts; not a shop |
| 6 | Pexels book fair | Dwell, unverified | Unknown | Unknown | Only a thumbnail seen |

### 1. MEVA café, 2018-03-15, 15:40 to 15:45

- **Page:** [MEVA dataset](https://mevadata.org/) and its [download guide](https://mevadata.org/resources/README-meva-kf1-data.html). There is no page per clip.
- **File:** `drops-123-r13/2018-03-15/15/2018-03-15.15-40-00.15-45-00.school.G421.r13.avi` in the public bucket `mevadata-public-01`, about 151 MB. Only the file's web headers were checked.
- **Creator:** Kitware and IARPA.
- **Length:** five minutes (read, from the file name).
- **Resolution:** 1920x1072 (read, from the camera table in the [metadata package](https://data.kitware.com/#item/5ce40a518d777f072bc1e920)).
- **Frame rate:** 30 fps (inferred: annotations run to frame 9000 over five minutes).
- **Angle:** raised indoor corner view (saw, in the site map's still for camera G421). The view has glass doors along the far wall, open floor, tables, and a snack counter at lower left.
- **Static:** the site map does not list G421 as a moving camera (read). No movement was checked in the clip itself.
- **People:** the annotations show a median of 9 and a maximum of 16 at once (inferred from [annotation files](https://gitlab.kitware.com/meva/meva-data-repo/-/tree/master/annotation/DIVA-phase-2/MEVA/kitware-meva-training/2018-03-15/15)). They cover people doing listed activities, so the true number may be higher.
- **Feet:** visible across the open floor and by the doors (inferred from the still). They are probably cut off at the counter, where annotated boxes reach the bottom of the frame.
- **Activity:** at least ten annotated entries, at least ten exits and several purchases (read).
- **Weaknesses:**
  - Entries and exits are spread over three doorways, so one short line will not do. It needs a long line in front of all three, or one line per door.
  - The doors are far from the camera, so people there are small: roughly 170 to 330 pixels tall.
  - People may also leave the view without using these doors.
  - It is a school foyer turned into a working café, using actors.

### 2. MEVA café, 2018-03-13, 17:05 to 17:10

- **Page, creator, camera, size and fps:** as for clip 1.
- **File:** `drops-123-r13/2018-03-13/17/2018-03-13.17-05-00.17-10-00.school.G421.r13.avi`, about 165 MB.
- **People:** median 4 and maximum 17 at once in the [annotations](https://gitlab.kitware.com/meva/meva-data-repo/-/tree/master/annotation/DIVA-phase-2/MEVA/kitware-meva-training/2018-03-13/17) (inferred).
- **Activity:** at least ten entries and at least ten exits, with no annotated purchases (read).
- **Why keep it:** it is a quieter alternative if clip 1 is too busy to count by hand.
- **Weaknesses:** the same doors and setting as clip 1. Groups pass through close together, which may cause tracking errors.

### 3. Intel store aisle

- **Page:** [store-aisle-detection.mp4](https://github.com/intel-iot-devkit/sample-videos/blob/master/store-aisle-detection.mp4), in Intel's [sample-videos](https://github.com/intel-iot-devkit/sample-videos) repository, archived in 2024.
- **Creator:** Intel's IoT developer kit team. No individual is named.
- **Length, size and fps:** 65 seconds, 720x404, 59.94 fps (read from the file's header, without saving the video). It can be processed at half rate.
- **Angle:** raised, looking down a crockery aisle (saw, in the preview GIF).
- **Static:** yes in the 4.5-second preview (saw). The other 60 seconds are inferred.
- **People:** three in the preview (saw).
- **Feet:** partly visible (saw). Shoppers near the camera are cut off at the bottom, and the display table hides others.
- **Suits:** dwell time. Shoppers stop at shelves and a display table (saw).
- **Weaknesses:** below the ideal number of people, low resolution, heavy overlap, and no entrance.

### 4. CAVIAR shop front, "TwoEnterShop2front"

- **Page:** [CAVIAR test clips](https://homepages.inf.ed.ac.uk/rbf/CAVIARDATA1/), University of Edinburgh. Look for "TwoEnterShop2".
- **Creator:** the EC-funded CAVIAR project; page by Robert Fisher.
- **Length:** 64 seconds (inferred from 1,605 annotated frames at 25 fps).
- **Size and fps:** 384x288 at 25 fps (read).
- **Angle:** level or slightly raised, facing a clothes shop across a walkway (saw, in one still of the camera view). The clip itself was not viewed.
- **Static:** very likely (inferred: the page gives one set of floor calibration points per view).
- **People:** 13 tracked in total and at most 5 at once (read, from the annotations).
- **Feet:** visible through a railing that crosses the lower body (saw, in the still).
- **Suits:** entrance. A couple goes into the shop and later comes out (read).
- **Weaknesses:** tiny people, 2004 image quality, the railing, and few crossings. A large shop name is visible.
- **Alternative:** "ShopAssistant2front" lasts 148 seconds and shows browsing, with the same weaknesses.

### 5. Pyrkon event hall

- **Page:** [Pyrkon 2026 ambient indoors hall](https://commons.wikimedia.org/wiki/File:Pyrkon_2026_ambient_indoors_hall.webm), Wikimedia Commons.
- **Creator:** Rose Abrams.
- **Length and size:** 3 min 47 s, 3840x2160 (read). Frame rate not found.
- **Angle:** high view over a convention hall (saw, at nine points in the player).
- **Static:** no. The framing shifts noticeably between sampled points (saw), so fixed zones would slide unless the video is stabilised.
- **People:** well over 50 (saw).
- **Feet:** visible for most people in the middle of the floor (saw).
- **Suits:** dwell time at game booths, weakly. There is no entrance line.
- **Weaknesses:** too crowded, in costume, not a shop, and appears to include children. The page warns that identifiable people have not consented and that reuse may be restricted in some places.

### 6. Pexels book fair in a Kolkata mall (unverified)

- **Page:** [Pexels video 32534658](https://www.pexels.com/video/32534658/).
- **Seen:** only the search thumbnail. It shows a high view of people around book stalls in a mall.
- **Not known:** creator, length, size, fps, movement and whether feet stay visible. Pexels showed a bot check on the clip page, so it was not opened.
- **Suits:** possibly dwell time.

## Licence position

This is a plain reading of the terms, not legal advice.

| Source | Show altered frames and host an annotated version | Share the original file | Credit | People | AI limits |
|---|---|---|---|---|---|
| MEVA, CC BY 4.0 | Yes | Yes | Required | Signed consent, with this licence shown beforehand | None found in the licence |
| Intel, CC BY 4.0 | Yes | Yes | Required | No statement found | None found in the licence |
| CAVIAR, CC BY-SA | Yes, under the same licence | Yes | Required | No statement found | None found on the page |
| Pyrkon, CC BY 4.0 | Yes under copyright | Yes | Required | No consent; page warns of local limits | None found in the licence |
| Pexels | Probably, but terms not opened | Not as an unaltered standalone file | Not checked | Must not be shown badly or offensively | See below |

**Creative Commons.** The [CC BY 4.0 summary](https://creativecommons.org/licenses/by/4.0/) allows sharing and adapting "for any purpose, even commercially". Credit must name the creator, link the licence and say that changes were made. It must not suggest endorsement. The [full licence](https://creativecommons.org/licenses/by/4.0/legalcode.en) does not grant privacy or publicity rights, so permission from the people shown is a separate matter.

**MEVA.** The [licence file](https://mevadata.org/resources/MEVA-data-license.txt) names CC BY 4.0. The [dataset paper](https://openaccess.thecvf.com/content/WACV2021/html/Corona_MEVA_A_Large-Scale_Multiview_Multimodal_Video_Dataset_for_Activity_Detection_WACV_2021_paper.html) describes ethics board oversight and signed consent forms, and says a sample CC BY 4.0 licence was part of the briefing. This is the clearest consent position found.

**Intel.** The [licence](https://github.com/intel-iot-devkit/sample-videos/blob/master/LICENSE) covers the whole repository. Nothing was found about who is in the video or whether they signed releases.

**CAVIAR.** The [page](https://homepages.inf.ed.ac.uk/rbf/CAVIARDATA1/) states CC BY-SA but no version number. It also asks for the project to be acknowledged. An annotated video would need to carry the same licence. Some scenes were acted, but passers-by may not have been.

**Pexels.** Its own pages were read only as search excerpts, because the site showed a bot check. The excerpts say that [commercial use is allowed](https://help.pexels.com/hc/en-us/articles/360042295214-Can-I-use-the-photos-and-videos-for-a-commercial-project) and that [standalone redistribution is not](https://help.pexels.com/hc/en-us/articles/900005880463-What-are-the-Terms-and-Conditions). The second page also bars using the API to collect content at scale to build or evaluate AI models. Whether that affects running a detector on one clip is unclear. Read the [licence](https://www.pexels.com/license/) and [terms](https://www.pexels.com/terms-of-service/) before using a clip.

## Ruled out

| Source or clip | Reason |
|---|---|
| [Mixkit "Women entering the clothing store"](https://mixkit.co/free-stock-video/women-entering-the-clothing-store-in-the-mall-23845/) | The free version is for personal use only. It is also 12 seconds long. |
| [Pixabay mall and escalator](https://pixabay.com/videos/shopping-mall-person-crowd-shopper-10030/) | A good raised view of counters, but under 8 seconds, and the framing shifts. |
| Other [Pixabay](https://pixabay.com/service/terms/) results | Mostly under 20 seconds, at eye level or time-lapse. |
| [Vecteezy "CCTV camera" clip](https://www.vecteezy.com/video/59018639-view-through-wide-angle-lens-of-cctv-camera-in-busy-shopping-mall) | Under 11 seconds, and the garbled shop signs suggest it is AI-generated. The [licence](https://www.vecteezy.com/licensing-agreement) also bars free content from AI training and evaluation without a separate licence. |
| [Vecteezy Tokyo shop entrance](https://www.vecteezy.com/video/46759455) | A clear entrance, but 7 seconds long and for editorial use only. |
| [NVIDIA SmartSpaces](https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces) retail scenes | CC BY 4.0, 1080p and 30 fps, but computer-generated. No retail scene was viewed. Possible backup. |
| [Coverr shops](https://coverr.co/stock-video-footage/shops) | The listed titles were mainly streets and alleys. No clip was opened. |
| Internet Archive | Searches of openly licensed video found old films and talk shows. |
| Other Wikimedia Commons results | No fixed shop view found. Several searches failed because the service was busy. |

Videvo was not checked directly.

## Before choosing

1. Get the maintainer's approval to download clip 1, then watch all of it.
2. Check that the three doorways can be counted fairly, and that people at the counter are tracked well enough for dwell time.
3. If the counter view fails, use clip 3 for dwell time.
4. Do the hand count before opening the MEVA annotation files. They mark entries and exits and could influence it.
5. Pick a one to two minute section before running the tool, and publish which section was used.

Suggested credit for MEVA: "Multiview Extended Video with Activities (MEVA) dataset by Kitware Inc. and IARPA, CC BY 4.0. Changes: trimmed and annotated."
