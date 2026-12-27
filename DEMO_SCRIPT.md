# Demo video script (target 2:40, hard limit 3:00)

Each scene lists what is on screen, then what you say. Read it at a normal pace;
the word counts are sized for about 150 words a minute. All numbers below come
from the real output of the tools on the GRID data (Cloud9, Operator).

Before recording:
- Start the dashboard: `streamlit run app.py` (opens at http://localhost:8501,
  or 8502 if that port is busy). Pick **Cloud9**, weapon **operator**, all events,
  side **Both**, and let it finish loading so nothing spins on camera.
- Generate the PDF once: `python report.py --team Cloud9 --weapon operator`,
  and open `output/reports/` in the file manager.
- Open the project in **PyCharm** (the rules require a JetBrains tool, so show it).
- Record at 1920x1080 with OBS (`sudo apt install obs-studio`), browser zoom 110-125%
  so the numbers are readable on a phone.

---

## 1. Hook (0:00 - 0:15)

**Screen:** The Pearl heatmap from the dashboard, full screen: gold stars and kill lines.

**Say:**
> "Cloud9 played 19 series in this dataset. Their Operator got 55 kills, and 49 of
> them came from one player, OXY. Every single one was on defense. This is
> valorant-scout: it turns raw GRID match feeds into a scouting report you can
> hand to a coach."

## 2. The problem (0:15 - 0:30)

**Screen:** A terminal showing a few lines of a decompressed `.jsonl.zst` event file
(raw JSON scrolling past).

**Say:**
> "The raw data is about four thousand JSON events per series, over 850 series:
> millions of lines saying who killed whom, with what, where, in centimetres. Nobody scouts an opponent from this. The question a coach
> actually asks is simple: who holds the Operator, where, and when?"

## 3. How it works (0:30 - 0:55)

**Screen:** PyCharm with `operator_kills.py` open, then `minimap.py`. Scroll slowly,
don't read the code out.

**Say:**
> "The pipeline streams each compressed match file, keeps only kills with the chosen
> weapon, and records the killer, victim, round, side, and whether it was the
> opening kill of the round. Game coordinates are converted to minimap pixels using
> each map's official transform, and every position is matched to the nearest
> named callout, like B Screen or A Main. It runs on a laptop with no GPU."

## 4. Dashboard (0:55 - 1:45)

**Screen:** The Streamlit dashboard. Follow these clicks in order:
1. Point at the headline metrics: **55 kills, 16 opening kills**.
2. Open **Key findings**.
3. Scroll to the **Players** and **Maps** tables.
4. In the map picker choose **Pearl**, hover over two or three kill markers so the
   tooltip (round, victim, callout) shows.
5. Switch side to **Attack**: the chart shows "No operator kills". Switch back.

**Say:**
> "Here is the dashboard for Cloud9. 55 Operator kills, 16 of them opening kills,
> so almost a third of the time their Operator wins the first duel of the round.
>
> The findings are generated automatically. OXY takes 89 percent of the Operator
> kills. Their most-used maps are Pearl, Haven and Ascent.
>
> On Pearl, the kills cluster around B Screen. Each line goes from the shooter to
> the victim, and the gold stars are opening kills. Hovering shows the round and
> the callout.
>
> And here's the most useful finding: switch to attack, and there's nothing.
> Cloud9 never got an Operator kill on attack in these matches. If you're playing
> against them, you know which half to expect the Operator."

## 5. PDF report (1:45 - 2:10)

**Screen:** Click **Download scouting report (PDF)** in the sidebar, then open the PDF
(or open the one in `output/reports/`). Scroll from top to bottom.

**Say:**
> "One click exports everything as a one-page PDF: headline numbers, written
> findings, player and map tables, and heatmaps of the three most-played maps.
> It's built to be printed or dropped into a team chat before a match. It also
> says what to do: on Haven, four kills came from around B Site, so clear it or
> use utility there early."

## 6. Any team, any weapon (2:10 - 2:30)

**Screen:** In the sidebar, switch team to **Cloud9 GC** (wait for load), point at the
Players table. Then switch back to Cloud9 and set weapon to **outlaw**.

**Say:**
> "It works for any team and any weapon. For Cloud9 GC, marceline holds the
> Operator, 77 percent of their kills with it. And switching Cloud9 to the Outlaw
> shows 61 kills, more than with the Operator, which tells you how much this
> team relies on cheaper snipers."

## 7. Close (2:30 - 2:45)

**Screen:** The GitHub repo page (github.com/beastb728/valorant-scout), then a final
card with the repo URL.

**Say:**
> "valorant-scout is open source under the MIT license, built in Python with
> PyCharm. Point it at any team in the GRID data and you get their sniper's
> habits in under a minute. Thanks for watching."

---

## Closing card text

```
valorant-scout
github.com/beastb728/valorant-scout
Built for Sky's The Limit 2026 (Cloud9 x JetBrains), Category 1: VALORANT
valorant-scout was created under Riot Games' "Legal Jibber Jabber" policy using
assets owned by Riot Games. Riot Games does not endorse or sponsor this project.
```

## Upload checklist

- [ ] Length under 3:00 (the script runs about 2:45; cut scene 6 first if over).
- [ ] Uploaded to YouTube as **Public**. Devpost rejects unlisted, private and
      password-protected videos, and only the first 3 minutes are reviewed.
- [ ] Description has the repo link and the Riot disclaimer above.
- [ ] PyCharm is visible on screen at least once.
- [ ] No personal browser tabs, notifications or other accounts visible.
