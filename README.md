# baked-retarget

Skill (Claude Code / Codex): transfer animations onto **one specific character with no visible error** by baking
per-skeleton poses at 96 Hz offline, instead of runtime Humanoid retargeting. Method and code: [SKILL.md](SKILL.md).

## Preview: source rig vs. target character, same frame

Left column: source (red rig) next to the target samurai. Right column: both hands on the katana grip and scabbard.

| Motion | Source vs. target | Hands |
|---|---|---|
| **Bekleme / Idle** | ![](preview/gifs/m0_v0.gif) | ![](preview/gifs/m0_v2.gif) |
| **Kılıçlı bekleme / Idle (sword)** | ![](preview/gifs/m1_v0.gif) | ![](preview/gifs/m1_v2.gif) |
| **Zıplama / Jump** | ![](preview/gifs/m2_v0.gif) | ![](preview/gifs/m2_v2.gif) |
| **Kılıçlı zıplama / Jump (sword)** | ![](preview/gifs/m3_v0.gif) | ![](preview/gifs/m3_v2.gif) |
| **Koşu / Run** | ![](preview/gifs/m4_v0.gif) | ![](preview/gifs/m4_v2.gif) |
| **Kılıçlı koşu / Run (sword)** | ![](preview/gifs/m5_v0.gif) | ![](preview/gifs/m5_v2.gif) |
| **Yürüyüş / Walk** | ![](preview/gifs/m6_v0.gif) | ![](preview/gifs/m6_v2.gif) |
| **Kılıçlı yürüyüş / Walk (sword)** | ![](preview/gifs/m7_v0.gif) | ![](preview/gifs/m7_v2.gif) |
| **Kından çekme / Draw** | ![](preview/gifs/m8_v0.gif) | ![](preview/gifs/m8_v2.gif) |
| **Kına geri koyma / Sheathe** | ![](preview/gifs/m9_v0.gif) | ![](preview/gifs/m9_v2.gif) |

Full-quality videos are in [`preview/`](preview/) (`v<motion><view>.mp4`; view 0 back, 1 side, 2 hands).
The interactive comparison page is [`preview/index.html`](preview/index.html): download the repo and open it in a browser.

Animation source: Zluh, *Kettle Samurai*, CC BY 4.0. Credit it wherever the baked tracks ship.
