# Hand-count table

`compare.py` checks the tool's results against a count made by a person watching the same minute.
The person writes what they saw in a small table, saved as `results/hand_count.csv`.

[hand_count.csv](hand_count.csv) shows the format. **Every event in it is made up.**

## Filling it in

Copy the headings into a new file in a spreadsheet or text editor, add one row per event, and save it
as CSV. Rows can be in any order.

| Column | What to write |
|---|---|
| `event` | `entry`, `exit` or `visit` (a counter visit) |
| `door` | `1`, `2` or `3`. Leave empty for a visit |
| `start_in_clip` | When the person crossed the door line, or when the visit began |
| `end_in_clip` | When the visit ended. Leave empty if you do not know, and for entries and exits |
| `note` | Anything worth knowing about this event, or empty. Put quotes round text with a comma |

**Say where your times count from by choosing the headings:**

- `start_in_clip` and `end_in_clip`: from the start of the whole five-minute clip. The chosen
  minute runs from 1:00 to 2:00.
- `start_in_minute` and `end_in_minute`: from the start of the chosen minute, so 0:00 to 1:00.

Use one pair or the other, never both. Write times as seconds (`65.5`) or as minutes and seconds
(`1:05.5`).

For a note about the whole count, add a row with `note` as the event and the text in the `note` column.
Rows starting with `#` are ignored.

If a row is unclear, the script stops and names the row and what is wrong.

## How events are compared

- An entry or exit matches at the same door, in the same direction and within 2 seconds.
- Counter visits match when their times overlap. A visit with no end time is taken to last 3 seconds,
  the shortest stay that counts as a visit.
- Each event matches once, and the closest pairs match first.
- Events outside the chosen minute are left out. A visit already under way when the minute starts, or still
  under way when it ends, counts, but its length is not compared.

The result is saved as `comparison.json` beside the report, so in `results/` for the published one.
Its shape is described in [footfall/compare.py](../footfall/compare.py).
