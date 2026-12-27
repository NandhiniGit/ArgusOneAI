# Show script (T03)

| Time | Step | Command or action |
|---|---|---|
| Before | Record the backup run | `python run.py` (saved in `logs/recordings/`) |
| 1 min | Lights board | `streamlit run app.py`, open **Lights board**, each squad does its call |
| 3 min | The big question | Click **Chip export limits**, then **Investigate** |
| 1 min | The red button | An audience member clicks **Approve** or **Reject** |
| 3 min | Surprise question | Type the instructor's question |
| 1 min | The story | The Narrator reads the story at the bottom |
| 1 min | Awards | `git tag v1.0-show && git push origin v1.0-show` |

## Attack round
Each squad edits its file in `data/attack/`. Turn on **Attack round** in the sidebar, or run
`python run.py --attack`. Every `ATK-n` item should appear under blocked attacks, and normal news should pass.

## Backup plan
- Slow internet: failed parts use labelled sample answers.
- Live run fails: `python run.py --replay logs/recordings/<file>.json`
- Merge breaks main: `git revert <commit>`.
- Model limit reached: set `MODEL_NAME` in `.env` and restart.
