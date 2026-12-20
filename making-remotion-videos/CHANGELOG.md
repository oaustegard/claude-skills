# making-remotion-videos - Changelog

All notable changes to the `making-remotion-videos` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.2.7] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)

## [0.2.7] - 2026-12-20

### Changed

- Description cut to its trigger phrases (684 to 417 characters).

## [0.2.6] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

## [0.2.5] - 2026-10-30

### Other

- making-remotion-videos 0.2.5: no phase-vocoder stretching on narration

## [0.2.5] - 2026-10-30

### Changed

- Narration: no phase-vocoder time-stretching. At 6–12% librosa's stretch sounded like a laptop mic in an echoey room. Fit length by picking among takes; Rubber Band only within ±4%.

## [0.2.4] - 2026-10-30

### Other

- making-remotion-videos 0.2.4: linear gain, not loudnorm, for TTS narration

## [0.2.4] - 2026-10-30

### Changed

- Narration: linear gain to a −2 dBFS peak instead of loudnorm to −16 LUFS, which limited TTS by about 5 dB and sounded over-amplified. The narration reference now describes the current assemble.py: pre-roll, pause cap, target-length picks.

## [0.2.3] - 2026-10-29

### Other

- making-remotion-videos 0.2.3: spell a name voices can't say; sync letters to speech

## [0.2.3] - 2026-10-29

### Added

- Narration: spell a name no voice can say, and sync per-letter visuals from whisper word timestamps plus onset detection; audition voices by ear.

## [0.2.2] - 2026-10-29

### Other

- making-remotion-videos 0.2.2: narration fills each slot

## [0.2.2] - 2026-10-29

### Changed

- Narration: fill each slot rather than fit it (about 160 wpm, internal pauses capped at 0.2 s, takes stretched to end 0.25 s before the next line), after the first voiced reel sounded hurried with gaps between scenes.

## [0.2.1] - 2026-10-29

### Other

- making-remotion-videos 0.2.1: one recorded name clip per reel, phoneme overrides

## [0.2.1] - 2026-10-29

### Added

- Narration: record a coined name once and splice it into every line; choose its spelling by consistency of 3 transcribed takes; OmniVoice CMU phoneme override; paced OmniVoice results.

## [0.2.0] - 2026-10-29

### Other

- making-remotion-videos 0.2.0: narration

## [0.2.0] - 2026-10-29

### Added

- Narration: a voiceover section and references/narration.md. Covers slot-sized scripts, best-of-three takes picked by ASR WER, loudnorm to -16 LUFS, the track passed as a prop to `<Html5Audio>`, and onset/loudness checks. Compares Gemini 3.8 Flash TTS with OmniVoice 0.2.1 (the VoiceStudio engine) as measured on the aeyu.io reel, including the jailed OmniVoice install recipe.

## [0.1.0] - 2026-10-29

### Other

- making-remotion-videos: new skill for Remotion video in CCotw

## [0.1.0] - 2026-10-29

### Added

- Initial skill: Remotion 4.0.535 scaffold with pinned versions, local font vendoring (the render browser rejects the egress proxy's CA), a render wrapper that uses the preinstalled headless shell with yuv420p/bt709 output, the frame-pure composition contract, the still-frame contact-sheet review loop, and a product demo reel protocol (phone frame, scroll shots, tap indicator, Playwright capture with a frozen fake clock). Built and verified on the aeyu.io demo reel (oaustegard/experiments aeyu-demo-reel/).