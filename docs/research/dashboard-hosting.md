# Dashboard hosting

Research for [Pick dashboard hosting](https://github.com/Om-Kulkarni/retail-footfall-analytics/issues/9). Sources checked 2026-12-23.

## Recommendation

**Build a static page and host it on GitHub Pages.** It is free for a public repo, runs no app process that could sleep, and needs no second account. The dashboard only shows saved results, so a running Python server adds nothing a visitor would see.

**Fallback: a Hugging Face Static Space.** It is also free and serves the same files, so switching means copying a folder and adding a short README header.

The Streamlit prototype can stay in the repo as a local tool. Rebuilding its view as a static page is the main cost of this choice.

## Comparison

| | GitHub Pages | HF Static Space | Streamlit Community Cloud | HF Docker Space (Streamlit) | Cloudflare Pages |
|---|---|---|---|---|---|
| Cost | Free for public repos [1] | Free [5] | Free [9] | Needs a paid plan to create [5]; PRO is $9/month [6] | Free plan; static requests are not charged [16] |
| Sleep | No app process to sleep (inference) | No compute behind it [7] | After 12 hours without traffic [10] | After 48 hours without use [8] | No app process to sleep (inference) |
| Waking | Not needed | Not needed | Visitor must click a button [10] | Restarts on the next visit [8] | Not needed |
| Largest file | 100 MiB in Git [2] | Far above our needs; use Xet above 10 MB [11] | No per-file limit found; the Git limit applies to files kept in the repo | As for the static Space | **25 MiB** [15] |
| Storage | 1 GB per site [1] | Best effort for public repos; no fixed figure on a free account [12] | Up to about 50 GB; limits can change without notice [10] | 50 GB disk, not persistent [5] | 20,000 files [15] |
| Bandwidth | 100 GB/month, soft limit [1] | No figure found for static Spaces | No figure found | No figure found | Static requests are unlimited [16] |
| Video seeking (range requests) | Works in a live test; not documented | Works in a live test; not documented | Supported in current Streamlit source [13]; not tested when hosted | Same Streamlit code; not tested | **Documented as returning a full 200 response** [17] |
| Link | `<owner>.github.io/<repo>/` [3] | `<owner>-<space>.static.hf.space` (observed), or the Hub page | `<chosen-name>.streamlit.app` [14] | `<owner>-<space>.hf.space` [18] | `<project>.pages.dev` |
| Upkeep | Very low | Low; a second repo to keep in step | Medium; Python and package versions age | Medium; Dockerfile and packages | Low; another account |

## Why the others lose

**Streamlit Community Cloud**

- The 12-hour sleep is the main problem. A visitor to a quiet demo is likely to land on a sleeping page and have to click to start it [10]. The docs give no wake time.
- The terms limit apps that process personal information to personal, non-commercial use, and bar biometric and other sensitive data [19]. Whether footage of identifiable shoppers counts is a legal question this note does not settle, but a static host avoids that particular clause.

**Hugging Face Docker Space**

- Streamlit is deprecated as a built-in Spaces SDK; the replacement is Docker [20]. Creating a Docker Space now requires a paid plan [5], and the basic hardware still sleeps after 48 hours [8].

**Cloudflare Pages**

- A 10-50 MB video may exceed the 25 MiB file limit. Cloudflare suggests its R2 storage for larger files [15], which adds a part to maintain.
- Its docs say range requests get a 200 response [17], while Apple says media servers for iOS must support byte ranges [21]. Playback on iPhones is therefore a risk.
- Cloudflare now points new static sites to Workers Static Assets [22]. That has the same 25 MiB limit [23]; its range behaviour was not confirmed.

## Limits that matter on GitHub Pages

- **File size:** Git warns above 50 MiB and blocks above 100 MiB. Browser upload stops at 25 MiB [2].
- **Git LFS does not work with Pages** [4]. Commit the video as a normal Git file, and check that no `.gitattributes` rule sends `*.mp4` to LFS.
- **Bandwidth:** 100 GB a month is about 5,000 full plays of a 20 MB video, or 2,000 of a 50 MB one (own arithmetic, ignoring other page files). The limit is soft: GitHub may email or stop serving the site if it is exceeded [1].
- **Permitted use:** the terms describe Pages as "primarily as a showcase for personal and organizational projects" [24]. They rule out running an online business, a shop or commercial SaaS on it. Account content must not be mainly advertising [25]. A project demo that also serves as a portfolio piece appears to fit (our reading, not a ruling); a sales page would not.

## Video

- OpenCV's `mp4v` output is MPEG-4 Part 2. MDN says major browsers do not support it in any meaningful way [26], and Streamlit's docs give the same warning and advise H.264 [27]. This applies on every host.
- Convert before publishing. `+faststart` moves the index to the front of the file so playback can begin sooner [28]:

  ```sh
  ffmpeg -i annotated.mp4 -c:v libx264 -pix_fmt yuv420p -crf 23 -movflags +faststart -an demo.mp4
  ```

  The CRF value is a starting point. The command was not run for this note.
- Aim for **under 25 MB**. That stays clear of Git's warning and keeps every host here open.
- Use `<video controls muted playsinline preload="metadata" poster="...">`, so the page shows a still before the video loads.

### Live range test

On 2026-12-23, `curl -r 0-99` was run once against one public MP4 on each host:

| Host | File | Result |
|---|---|---|
| GitHub Pages | `nerfies.github.io/static/videos/teaser.mp4` (9.7 MB) | `206`, `video/mp4`, 100 bytes |
| HF Static Space | `yuyaotechnology-matterseek.static.hf.space/assets/9fd371eeb75172cc.mp4` (22 MB) | Redirect to the CDN, then `206`, `video/mp4`, 100 bytes |

This shows current behaviour, not a promise by either host.

## Suggested setup

1. Put the page in its own folder, such as `site/`, using plain HTML, the saved JSON or CSV, images and one MP4. Use relative links, because the site sits under `/<repo>/`, and so that it also works on the fallback.
2. Publish that folder with a GitHub Actions workflow. Branch publishing only offers the repo root or `/docs` [29], and `/docs` would also publish these research notes.
3. After the first deployment, check the video on a desktop browser and an iPhone, including seeking.

Before committing any footage, check that its licence allows redistribution. A file in a public repo can be downloaded by anyone and stays in Git history. This applies to any public host.

## What would change this

| If | Then |
|---|---|
| The page needs Python on the server, such as uploads or live inference | Use an always-on paid host. Free Streamlit hosting fits only if sleeping is acceptable. |
| GitHub limits the site, or Pages will not play the video | Move to the HF Static Space |
| The video must exceed 100 MiB | Shorten it first; otherwise use the HF Static Space or a video host |
| The page becomes a sales or business site | Leave GitHub Pages; its terms do not allow that |
| Rebuilding the prototype as a static page costs too much time | Use Streamlit Community Cloud, accept the sleep, and check the personal-information clause |

## Not confirmed by an official source

- That GitHub Pages and HF Static Spaces support range requests. Each rests on one live test.
- An explicit "never sleeps" promise for GitHub Pages or Cloudflare Pages. This is inferred from static hosting.
- Wake times for Streamlit Community Cloud and HF Docker Spaces.
- Bandwidth limits for Streamlit Community Cloud and Hugging Face Spaces.
- An explicit Hugging Face rule on portfolio or commercial use. The terms and content policy were only keyword-searched; the policy does list advertising products or services as an example of spam [30].
- The `.static.hf.space` address form. It was observed, but the embed docs show `.hf.space` [18].
- Range support in Streamlit as deployed on Community Cloud. Only the source code was checked.

## Sources

1. [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
2. [About large files on GitHub](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
3. [What is GitHub Pages?](https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages)
4. [About Git Large File Storage](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage)
5. [HF Spaces overview](https://huggingface.co/docs/hub/main/en/spaces-overview)
6. [HF pricing](https://huggingface.co/pricing)
7. [HF Static HTML Spaces](https://huggingface.co/docs/hub/spaces-sdks-static)
8. [HF Spaces hardware and sleep time](https://huggingface.co/docs/hub/spaces-gpus)
9. [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud)
10. [Streamlit: manage your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app) (resource figures dated February 2024 by Streamlit)
11. [HF: getting started with repositories](https://huggingface.co/docs/hub/repositories-getting-started)
12. [HF storage limits](https://huggingface.co/docs/hub/storage-limits)
13. [Streamlit source: media route](https://github.com/streamlit/streamlit/blob/c85ea75eec59d2bc7561d3eee50ef67503742e9c/lib/streamlit/web/server/starlette/starlette_routes.py)
14. [Streamlit: deploy your app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
15. [Cloudflare Pages limits](https://developers.cloudflare.com/pages/platform/limits/)
16. [Cloudflare Pages Functions pricing](https://developers.cloudflare.com/pages/functions/pricing/)
17. [Cloudflare: serving Pages](https://developers.cloudflare.com/pages/configuration/serving-pages/)
18. [HF: embed your Space](https://huggingface.co/docs/hub/spaces-embed)
19. [Streamlit terms of use](https://streamlit.io/deployment-terms-of-use)
20. [HF Streamlit Spaces](https://huggingface.co/docs/hub/spaces-sdks-streamlit)
21. [Apple: creating video for Safari on iPhone](https://developer.apple.com/library/archive/documentation/AppleApplications/Reference/SafariWebContent/CreatingVideoforSafarioniPhone/CreatingVideoforSafarioniPhone.html) (archived document)
22. [Cloudflare Pages direct upload](https://developers.cloudflare.com/pages/get-started/direct-upload/)
23. [Cloudflare Workers limits](https://developers.cloudflare.com/workers/platform/limits/)
24. [GitHub terms for additional products: Pages](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features)
25. [GitHub acceptable use policies](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies)
26. [MDN: web video codec guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Video_codecs)
27. [Streamlit: st.video](https://docs.streamlit.io/develop/api-reference/media/st.video)
28. [FFmpeg formats documentation](https://ffmpeg.org/ffmpeg-formats.html)
29. [GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
30. [HF content policy](https://huggingface.co/content-policy)
