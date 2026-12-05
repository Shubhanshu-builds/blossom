# NOVA — Local Video Player

A lightweight, offline-first Windows desktop video player powered by **Python**, **PySide6**, **libmpv**, and **Qt OpenGL**, featuring a frameless video-first UI and scene-reactive ambient controls.

## Features

- **Frameless Minimal Overlay:** Auto-hiding top bar and bottom control bar with dark gradient vignette.
- **Scene-Reactive Ambient Color:** Samples the active video frame and smoothly eases the seeker bar, volume slider, and play button glow to match the scene while clamping lightness/saturation for readability.
- **Hover Thumbnail Preview:** Floating preview card with frame thumbnail and timestamp on timeline hover.
- **Single-File Focus + Ask-Every-Time Resume:** Saves playback positions in SQLite and asks whether to resume or start from the beginning whenever you reopen a file.
- **Subtitles & Audio from Stage 1:** Embedded track selection (by mpv track ID), external `.srt`/`.ass`/`.ssa`/`.sub`/`.vtt` and external audio loading, delay controls, size/color/position/encoding, audio device selector, and volume boost up to 150%.
- **Extra Playback Tools:** Speed (`0.25x`–`4x`), A-B repeat (`L`), frame-by-frame stepping (`.` / `,`), aspect ratio, crop, rotation, deinterlacing, hardware acceleration toggle, screenshots (`Shift+S`), media info (`I`), and always-on-top Picture-in-Picture (`Ctrl+P`).

## Build `NOVA.exe` on GitHub (No Local Libraries Needed)

You do **not** need to install PySide6, libmpv, or FFmpeg on your PC:

1. Create a new repository on GitHub and push this `NOVA` folder to `main`.
2. Open the **Actions** tab in your GitHub repository — the **Build NOVA Windows App** workflow will run automatically (or click **Run workflow**).
3. When it finishes, download the **`NOVA-Windows-x64`** artifact (unzip it — it contains **`NOVA.exe`** and **`Uninstall-NOVA.bat`**) and double-click **`NOVA.exe`** to run.
4. *(Optional)* To remove NOVA and all its settings, history, temp caches, and registry entries later, double-click **`Uninstall-NOVA.bat`** in the same folder.
5. *(Optional)* Push a version tag like `git tag v1.0.0 && git push origin v1.0.0` to automatically attach `NOVA-Windows-x64.zip` and `NOVA.exe` to a GitHub Release.
