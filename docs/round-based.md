# Round-based traffic model and Tkinter controls

[Adaptive Traffic Signal Management System](../README.md) · [Ali Usman (@aliusman-ai)](https://github.com/aliusman-ai) · © 2026 Ali Usman

For the main Panda3D application, see the [project README](../README.md). The two Tkinter launchers share the setup wizard and keep both MIPS implementations available for comparison.

From the project directory in PowerShell, run the following commands as needed.

```powershell
py -3.13 -m gui.main
py -3.13 -m gui.main --legacy
py -3.13 -m unittest discover -s tests -v
```

The first command opens the animated round simulator. The second opens the Step 7 dashboard. Both use Tkinter, Java on PATH and `tools/Mars4_5.jar`. The full test suite also requires Panda3D and a graphics desktop.

[Animated round dashboard](round-playback.png) · [Step 7 dashboard](phase2-dashboard.png)

## First run

Choose **Load Example** to read traffic.txt or fill in the four starting queues. Select one to five cycles. Click **Next** and enter each round's incoming totals and emergency flags, then **Start Simulation**. Each emergency flag means at least one of that road's vehicles is an emergency vehicle. Include it in the total. A flag requires a nonzero count.

The input still consists of four rows of vehicles, waiting seconds and emergency flag, then the cycle count, then two rows per cycle (counts followed by flags). The order is North, South, East, West. Step 7 limits are 10,000 initial vehicles, 100,000 waiting seconds and 200 arrivals per road per cycle.

## What runs in assembly

AdaptiveTrafficSystem_RoundBased.asm reads traffic.txt and writes round_report.txt relative to the working directory. The GUI uses a fresh temporary directory per run. The original Step 7 source and project text files are never rewritten by this runner. **View Report** opens the exact text retained from the temporary report. The next run replaces the in-memory batch.

A cycle now contains zero to four phases. At the beginning of each cycle MIPS clears servedThisCycle. For each phase MIPS recalculates all four scores, skips empty or already served roads and compares the remaining roads in this order.

1. Pending emergency, then waiting protection at 120 seconds, then ordinary priority.
2. Higher score `2 * vehicles + floor(waiting / 10)`.
3. Longer wait, then more vehicles, then the first road in input order.

The selected queue gets `min(40, max(10, 10 + floor(vehicles / 2)))` green seconds. MIPS serves `min(vehicles, floor(green / 2))`, resets that road's waiting counter and clears its emergency flag. Other nonempty queues accumulate green seconds, even if served earlier in this round. An empty queue has zero wait after the update. A road can reach the protection threshold between phases. It cannot take two turns in one cycle.

When no eligible road remains, MIPS adds the round's vehicles and requests exactly once. This also happens in empty rounds. New requests can affect the next cycle. Last-round arrivals remain in the final queues.

## Reading the timeline

The report starts with an initial snapshot. Each PHASE records the selected road, reason, scores, selection classes, before and after snapshots, green seconds and service count. Class 0 means ineligible, 1 ordinary, 2 protected and 3 emergency. A high score alone does not confer eligibility. END OF CYCLE includes both arrival vectors, cycle totals and updated queues. FINAL SUMMARY contains aggregate totals and the final snapshot.

MARS prints and writes the same report buffer. The Python runner compares both copies, checks the submitted data, validates snapshot continuity and totals, and rejects inconsistent output. Python schedules the recorded events. No selection, waiting time, green duration or service formula runs in the GUI.

For the supplied example the recorded first cycle is as follows.

| Phase | Origin | MIPS reason | Green seconds | Served | Queues after service (N S E W) |
|---|---|---|---:|---:|---|
| 1 | South | Emergency | 22 | 11 | 35 13 48 8 |
| 2 | West | Waiting protection | 14 | 7 | 35 13 48 1 |
| 3 | East | Normal | 34 | 17 | 35 13 31 1 |
| 4 | North | Normal, last eligible | 27 | 13 | 22 13 31 1 |

Only then do 2, 1, 4 and 0 vehicles arrive. The new South request is included in that one South vehicle. Queues become 24, 14, 35 and 1. South takes the next round's first phase.

## Playback controls and interpretation

- **Start** begins or resumes playback. **Pause** freezes the frame, countdown and automatic transitions. **Resume** continues. **Restart** replays the same batch from the first event.
- **Previous Phase** and **Next Phase** jump to green events. Cycle buttons jump to the first event of the requested cycle, including an arrivals-only cycle. Seeking preserves the playing or paused state. The event history follows the replay position.
- **Edit Input** pauses playback and reopens the wizard. Submit to calculate a new MARS batch. Cancel leaves the current batch paused.
- At 1x one recorded green second takes one playback second. The speed selector also provides 0.5x, 2x and 4x. **Playback left** is the estimated real time left in the current event at that speed. Each green has a visual 0.8-second all-red clearance, and each cycle a 3-second arrivals display, both scaled by playback speed. Neither contributes to the assembly totals.
- During green, **Served** counts stop-line crossings against the MIPS service target. Scores, waits and protection refer to the selection snapshot. The updated waits appear at clearance. The final screen shows total green time, served vehicles and the final queues.
- Each served vehicle has its own straight-through path. Sprites beyond the viewport are omitted. New arrivals advance into available visible queue slots. When the tail is offscreen the inbound edge bar and road badge show the arrival instead. The emergency sprite marks a pending request at the head of the queue. Step 7 provides a road flag, not individual ambulance identities or exact positions.
- Vehicle positions, acceleration and lane assignment are illustrations. MIPS records queue snapshots and service counts, not individual trajectories. There are no turns, pedestrian phases or lane changes.

## Original version

Step 7 selects one road per cycle. Run `py -3.13 -m traffic_engine` to compare its console and generated report with [the reference report](../examples/step7-report.txt) for the [sample input](../traffic.txt). Both assembly programs use working-directory paths. Direct MARS execution from the repository root writes a local `report.txt` or `round_report.txt`. The Python launchers keep these outputs in private temporary folders.
