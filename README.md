# midi-scope

<p align="center"><img src="assets/banner.svg" alt="midi-scope animated banner" width="100%"></p>

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![Dependencies](https://img.shields.io/badge/dependencies-none-success)](#)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A small, offline inspector for Standard MIDI Files. It reads the file structure directly and gives you a useful overview before importing a session into a DAW or notation editor.

## What it reports
- MIDI format, declared track count and PPQ timing resolution
- Track names and event counts
- Note-on, note-off, program-change and controller activity
- Approximate duration using tempo events
- JSON output for scripts and batch workflows

## Run
Requires Python 3.9 or newer. No packages to install.

\`\`\`bash
python3 main.py song.mid
python3 main.py song.mid --json
python3 main.py --self-test
\`\`\`

The parser is read-only. It does not modify MIDI files or synthesize audio. SMPTE time division is reported as unsupported rather than guessed.

## Project layout
\`\`\`text
midi-scope/
├── main.py
├── assets/banner.svg
└── .github/workflows/test.yml
\`\`\`

## Contributing
Run \`python3 main.py --self-test\` before submitting a change. Keep parsing defensive: malformed chunks should produce a clear error, not a traceback.

More tools and notes: [error404dt.ir](https://error404dt.ir).
