# Tab instruction videos — how they are made

One video per tab of the shipped app (`http://127.0.0.1:8734`), recorded **live**: a real
browser, storage cleared to a fresh user, clicking the real navigation like a person, never a
deep link and never a re-drawn scene. Voice is the study's established r10-e3 narration
(nucbox-ops `sound say`), captions burned from the same cues, loudness −16 LUFS.

    scripts/tab_videos/tabs/*.json    per-tab script: every step is one action + one VO line
    scripts/tab_videos/make.sh tts    generate the VO wavs for every tab (idempotent)
    scripts/tab_videos/make.sh rec    record every tab video (Playwright, 1920x1080)
    scripts/tab_videos/make.sh cut    mix VO + captions + burn → final mp4s
    scripts/tab_videos/make.sh all    all three

Outputs land in `docs/ae_app_guide/tabs/NN-<tab>.mp4` with `-en.srt`/`-en.vtt` sidecars under `captions/` (never beside the mp4 — captions are burned in). Requirements:
`node` with Playwright + Chromium (`npm i playwright && npx playwright install chromium`,
set `NODE_PATH`), `ffmpeg`, ssh access to nucbox-ops for the voice. Run the AE app first
(`systemctl --user start om-ae-app.service`).
