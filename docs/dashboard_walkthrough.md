# Bike dashboard: live walkthrough and polish plan

All figures are from the gold layer: 1,008,726 validated rides, Citi Bike Jersey City, Dec 2024 to Nov 2025, joined to 8,760 hours of Open-Meteo weather.

## 1. 60-second opening

Say this while the full dashboard is on screen. Point at each KPI card as you name it.

> "Our operations team decides every day how many bikes to put out and how many people to schedule. This dashboard turns one year of rides, about **one million**, into a planning rule.
>
> On an average day we see **2,760 rides**. That is the baseline the depots plan against.
>
> The average ride is **9.5 minutes**: short hops, which means bikes turn over fast and station balance matters more than total fleet size.
>
> **78% of rides are by members**. Our demand is commuters, and commuters are predictable: they ride at the same hours and react to weather in the same way.
>
> So the question is not *how many* rides, but *when* and *in what weather*. Three visuals answer that, and they lead to one decision: **plan staff and bikes from the weather forecast.**"

Why this works: every KPI is tied to an operational lever (baseline volume, rebalancing pressure, predictability) instead of being read out as a number.

## 2. Visual-by-visual talking points

One message per visual. Say the message first, then point at the evidence.

### Hourly rides

- **Message:** "Demand has two peaks: **08:00** and **17:00 to 18:00**. The evening peak is the biggest."
- **Point at:** the two tallest bar groups, then the weekday vs weekend legend.
- **Operational meaning:** "Bikes must be in place *before* 08:00 and *before* 17:00. Rebalancing runs belong at night and in the midday trough."
- **Avoid:** reading out individual hours. Two peaks are the story.

### Dry vs wet: rides per hour

- **Message:** "A wet hour has **95 rides**, a dry hour **119**. Rain costs us **20%** of demand."
- **Why rides per hour, not total rides:** "There are far more dry hours than wet hours in a year. Totals would exaggerate the gap, so I normalise by the number of hours in each condition." (This shows analytical maturity. Say it unprompted.)
- **Operational meaning:** "When rain is forecast, plan about one fifth fewer rides for those hours and shift staff to maintenance."

### Rides per hour by temperature band

- **Message:** "Temperature is the strongest driver: **56** rides per hour below 0°C, up to **196** above 30°C. That's about **3.5×**."
- **Point at:** the staircase, from cold to hot.
- **Operational meaning:** "On cold days, scale down shifts. On hot days, expect peak volumes and full stations at popular destinations."

### Daily rides across the year

- **Message:** "Summer days carry several times the winter volume, so season and temperature move together."
- **Use it to set up the caveat:** "That's why I compare rides *per hour* within conditions, and why the next step is to separate weather from season."
- **Avoid:** commenting on single spikes unless asked.

### Closing line (10 seconds)

> "Decision: **staff to the forecast**. Bikes in place before 08:00 and 17:00 every day, about 20% fewer rides planned in rainy hours, and reduced shifts in freezing weather."

## 3. Polish plan (about 20 minutes, in priority order)

### Must fix before presenting

1. **Temperature chart order: cold to hot.** It currently runs 30°C+ first. Fastest fix: click the chart's **⋯ → Sort axis → Rides per Hour → Sort ascending**. Because rides rise with temperature, this gives <0°C → 30°C+.
2. **Hourly chart: use a fair measure and clear labels.** Swap **Total Rides** for **Avg Rides per Day** in the Y-axis. Weekdays have 5 days and weekends 2, so totals are unfair. Rename the legend: right-click **is\_weekend** in the Legend well → **Rename for this visual** → "Weekend" (the values still read False/True; say "blue = weekday, dark = weekend" out loud).
3. **Title bar.** Replace the small serif text box with a header: **Segoe UI Semibold 20pt**, text "Plan bikes and staff from the weather forecast". Add a second line in **Segoe UI 12pt, grey**: "Wet hours −20% rides · Freezing hours 3.5× fewer · Peaks 08:00 and 17:00–18:00".
4. **Line chart.** Title "Daily rides across the year" and Y-axis minimum = 0, so the seasonal swing is honest.

### Make it look like a product

5. **One colour story.** Dry = orange (#F28C28), Wet = blue (#2F6FDB). In temperature bands, use blue for cold bands and orange for warm. Everything else neutral grey. (Format → Columns → Colors → fx or per-category.)
6. **KPI cards.** Format → Callout value: **Segoe UI Semibold 32pt**. Display units so they read **1.01M**, **2.76K**, **9.5 min** (set decimal places to 1), **78%** (0 decimals). Category label 11pt grey.
7. **Grid alignment.** Select visuals together → **Format → Align → Align top / Distribute horizontally**. Keep the same gap (about 12 px) everywhere. Set **View → Snap to grid**.
8. **Slicers to the top.** Move **season** and **rider\_type** into a single row under the title, as **Dropdown** or **Tile** style (Format → Slicer settings → Style). Filters belong where the eye starts.
9. **Clean the charts.** Turn off gridlines and the Y-axis where data labels are on (they say the same thing). Data labels 12pt. Remove the subtitle text "by temp\_band" by giving each chart a plain-English title: "Rides per hour: dry vs wet", "Rides per hour by temperature".
10. **Canvas.** Format page → Canvas background: light grey (#F5F3EE); visuals white with a 6 px rounded border. Turn off visual headers in reading view (Format → Header icons off) for a cleaner live demo.

### Live-demo tips

- Click **Winter** in the season slicer, then **Summer**: the dry/wet gap and the peaks stay, but volumes change. That proves the pattern is not just seasonal.
- Click **casual**: weekend and midday bars grow. That shows two rider populations with different needs.
- Clear all slicers before you hand over.

## 4. Stakeholder questions and answers

**"Isn't the rain effect just winter?"** "Partly, yes. Rain and cold cluster in winter. I normalise by hours in each condition, and the effect still shows when you filter to a single season. The rigorous next step is comparing the same hour in the same month, or a regression with season and hour as controls."

**"How do you define a wet hour?"** "Precipitation of 0.1 mm or more in that hour, from Open-Meteo, matched to the hour each ride started."

**"Why rides per hour and not total rides?"** "A year has far more dry hours than wet ones. Totals compare unequal amounts of time. Rides per hour compares like with like."

**"Can we trust the data?"** "1,009,063 rides came in. 99.97% passed seven quality rules. 337 were quarantined with a reason, mostly rides over 24 hours, which are lost or broken bikes. 3,646 with a missing end station were flagged and kept. A reconciliation check proves no row was lost, and every fact row joins its dimensions: zero orphans."

**"Is this Jersey City only?"** "Yes: 97 stations, one year. The pipeline is the same for all of New York, which is much larger. DuckDB scales well on one machine. Beyond that I'd move the transforms to Spark."

**"How fresh is it?"** "It's a historical year, December 2024 to November 2025. To go live, the same scripts can run on a daily schedule and Power BI refreshes from Cloud SQL."

**"Can it predict tomorrow?"** "Not yet. This is descriptive. The natural next step is a forecast model on hour, weekday, season and the weather forecast, compared against a simple baseline such as the same hour last week."

**"What about security?"** "Credentials sit in environment variables, never in code. The databases accept only allow-listed IPs. For the demo, Power BI connects without SSL; in production I'd use the Cloud SQL Auth Proxy."

**"What would you do differently?"** "Station-level demand: which stations empty first in the morning peak. That turns the rule into a rebalancing route."
