# Separate sound inputs

Place approved mother/son recordings here, aligned to the full 24-second timeline,
then set `audio.mother` and `audio.son` in `config/episode.json`.
Current values are null: no voices are included or claimed.

The procedural effects track is generated at `build/audio/effects.wav` independently.
For a supplied replacement, set `audio.generate_effects=false` and `audio.effects`
to its relative filename. Do not commit raw voice recordings without a separate
rights/privacy review; WAV/MP3 are ignored.
