# Contract: the route note on the question page

The question page shows a "Route (Level 3)" box today, with the path, the reason and the steps used (`src/procrisk/static/ask.html`). M5 adds who chose the path.

## What the API returns

The `route` object in the `/ask` reply gains four fields. Existing fields stay.

| Field | Example | Note |
|---|---|---|
| `router` | `"ai"` | `"ai"` or `"keyword"` |
| `tickers` | `["BA"]` | as checked by code |
| `fiscal_years` | `[2024, 2025]` | as checked by code |
| `fallback` | `"reply was not valid"` | empty when the AI router's reply was used |

## What the page shows

- "Path chosen by: an AI model" or "Path chosen by: fixed rules".
- "Path:", "Companies:" and "Fiscal years:", in plain words.
- If `fallback` is set: "The AI model's choice was not used (reason), so the question took the Level 2 path."

All values are written as text, never as HTML (the page rules from M4 and security review 3).
