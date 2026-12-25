# Adaptive Traffic Signal Management System

## Project overview

[Ali Usman](https://github.com/aliusman-ai) developed this four-road traffic simulation in **MIPS32 Assembly** as a Computer Organization and Assembly Language (COAL) final project. MARS 4.5 runs either of two controllers.

- The **Original MIPS32 Controller** selects one nonempty road per cycle, if any.
- The **Extended Round-Based MIPS32 Controller** gives each nonempty road one green phase per cycle, recalculating priorities before each selection.

The **3D Traffic Simulator** uses Python and Panda3D to replay the extended controller's decisions and animate vehicles crossing the intersection.

![A South ambulance crossing the junction in the 3D intersection view](docs/3d-intersection.png)

[Install on Windows](#installation-on-windows) · [Run the simulator](#running-the-project) · [Example input](#example-input) · [Tests](#testing)

## Features

- Configure initial queues, waiting counters and emergency flags for North, South, East and West. Enter arrivals for one to five rounds.
- Watch the controller rank emergency requests, protect roads waiting at least 120 seconds and adjust green time to the selected queue.
- Follow up to four phases per round. New emergency requests take effect in the next round.
- See vehicles queue, accelerate, cross and leave on four straight paths. Ambulances have flashing lights.
- Switch cameras, change speed, pause, resume, restart or step between phases and cycles.
- Inspect scores, wait times, queues, final statistics and the MIPS-generated report. The two Tkinter dashboards are available for comparison.

## Installation on Windows

1. Install [Git for Windows](https://git-scm.com/download/win). Clone the repository in PowerShell.

   ```powershell
   git clone https://github.com/aliusman-ai/Adaptive-Traffic-Signal-Management-System.git
   cd Adaptive-Traffic-Signal-Management-System
   ```

2. Install 64-bit [Python 3.13 for Windows](https://www.python.org/downloads/windows/) with the Python launcher and Tcl/Tk enabled. Install a 64-bit Java JDK, for example [Temurin 25](https://adoptium.net/temurin/releases/?version=25), with Java on PATH. Reopen PowerShell in the project root and check both installations. Close the small Tk test window after it opens.

   ```powershell
   py -3.13 --version
   py -3.13 -m tkinter
   java -version
   ```

3. Install [Panda3D](https://www.panda3d.org/) into the Python environment that will run the application. The only pip dependency is pinned in [requirements.txt](requirements.txt).

   ```powershell
   py -3.13 -m pip install -r requirements.txt
   ```

   For an isolated installation, create a virtual environment with `py -3.13 -m venv .venv`. Replace `py -3.13` with `.\.venv\Scripts\python.exe` in the pip, application and test commands.

4. Install **MARS 4.5**. The binary is excluded from Git. Download the executable JAR from the [official release](https://github.com/dpetersanderson/MARS/releases/tag/v.4.5.1) to `tools\Mars4_5.jar`. Alternatively, use the following PowerShell commands from the repository root. Check the [tested SHA-256 digest](tools/README.md) before running the JAR.

   ```powershell
   curl.exe -fL https://github.com/dpetersanderson/MARS/releases/download/v.4.5.1/Mars4_5.jar -o tools\Mars4_5.jar
   Get-FileHash tools\Mars4_5.jar -Algorithm SHA256
   ```

## Running the project

Launch the **3D Traffic Simulator** from the project root.

```powershell
py -3.13 -m game3d.main
```

Click **Load Example** to fill the entire wizard from [traffic.txt](traffic.txt), or enter your own queues. Select **Next** to review each round's arrivals. Click **Start Simulation** on the last page. The wizard runs MARS, then closes before Panda3D opens. Playback starts automatically.

| Other commands | Purpose |
| --- | --- |
| `py -3.13 -m game3d.main --example` | Run the example without the wizard |
| `py -3.13 -m game3d.main --no-shadows` | Disable shadow mapping on slower graphics hardware |
| `py -3.13 -m gui.main` | Open the 2D dashboard for the Extended Round-Based MIPS32 Controller |
| `py -3.13 -m gui.main --legacy` | Open the 2D dashboard for the Original MIPS32 Controller |
| `py -3.13 -m traffic_engine` | Compare the original controller's output with the Original Simulation Report |

### 3D controls

| Action | Shortcut |
| --- | --- |
| Start, pause or resume | Space |
| Restart the recorded batch | R |
| Previous or next green phase | Left or right arrow |
| Previous or next cycle | Down or up arrow |
| Change speed between 0.5×, 1×, 2× and 4× | S |
| Switch between Intersection, Chase and Free | C |
| Orbit and zoom in Free mode | Left drag and scroll wheel |
| View or close the report | Tab, then left or right arrow to change pages |
| Close the report or exit | Esc |

**Edit traffic input** reopens the wizard with the current values. Cancel returns to the paused batch. Submit to compute a new batch. **View report** shows the report kept in memory for that run. The Python launchers use temporary files and leave the sample unchanged.

## Screenshots

The views below are frames captured from the running application.

| Chase camera | Free camera |
| --- | --- |
| ![Chase view behind the ambulance](docs/3d-chase.png) | ![Free view across the four approaches](docs/3d-free.png) |

## Technologies used

| Technology | Role |
| --- | --- |
| MIPS32 Assembly | Road selection, timers, service counts, queue updates and statistics |
| MARS 4.5 and Java | Assembly and execution of the controller |
| Python 3.13 | Input validation, subprocess execution, report parsing and automated tests |
| Panda3D 1.10.16 | 3D meshes, lights, cameras, playback and HUD |
| Tkinter | Setup wizard and optional 2D interfaces |
| Git and GitHub | Version control, distribution and review |

## Project architecture

```mermaid
flowchart LR
    A[Wizard or example] --> B[Python input validation]
    B --> C[Temporary traffic.txt]
    C --> D[MARS 4.5 on Java]
    E[Extended Round-Based MIPS32 Controller] --> D
    D --> F[Console and round_report.txt]
    F --> G[Python parser and consistency checks]
    G --> H[Recorded rounds and phases]
    H --> I[3D Traffic Simulator]
    H --> J[Tkinter replay]
```

MARS executes the full batch before playback. The parser checks the console against the file, verifies continuity between phases and checks totals. Seeking and changing speed do not rerun selection. The dashboard for the Original MIPS32 Controller uses a separate MIPS program, runner and report format.

## Priority algorithm

Both controllers compute the same normal priority score for a road with `V` queued vehicles and `W` waiting seconds.

```text
P = 2 * V + floor(W / 10)
```

Both controllers skip empty roads. The extended controller also skips roads already served in the current round. Both rank eligible roads by priority class, highest first.

1. A pending emergency request.
2. A waiting counter of at least 120 seconds.
3. Other nonempty queues.

Within a class, the larger score wins. Ties go to the longer wait, then the higher vehicle count, then the first road in North, South, East, West order.

```text
Green seconds G = min(40, max(10, 10 + floor(V / 2)))
Vehicles served = min(V, floor(G / 2))
```

## Simulation flow

The Original MIPS32 Controller serves at most one road before processing each cycle's arrivals. The Extended Round-Based MIPS32 Controller follows the sequence below to give every eligible road a turn first.

1. At the start of a cycle, clear the four served flags.
2. Recompute scores and select the highest-ranked eligible road. Only that approach receives green.
3. Remove the served vehicles, reset the selected road's wait, and clear its emergency request. Other nonempty queues accumulate the green duration, including roads served earlier in this cycle.
4. Repeat until no eligible road remains. This gives zero to four phases per cycle.
5. Apply the entire cycle's arrival row and emergency flags. Even an empty round processes arrivals. Last-round arrivals remain in the final queues.

The animation shows the four paths South → North, North → South, West → East and East → West. During green, scores and waits reflect the selection snapshot. Queue counts change as vehicles cross the stop line. The updated waiting counters appear at clearance. See [the round report and 2D playback guide](docs/round-based.md).

## Example input

The [sample file](traffic.txt) uses **North, South, East, West** order throughout. The first four lines contain vehicles (0–10,000), waiting seconds (0–100,000) and a 0/1 emergency flag. The fifth line gives the number of cycles (1–5). Each cycle then has one row of arriving vehicle counts (0–200 per road) and one row of emergency flags. Count emergency vehicles in the total. A flag of 1 requires at least one vehicle in that group.

```text
35 40 0
24 70 1
48 20 0
8 125 0
5
2 1 4 0
0 1 0 0

0 3 2 1
0 0 0 0

5 0 3 2
0 0 0 0

2 2 0 1
0 0 0 0

1 0 4 2
0 0 0 0
```

The first round selects South for its emergency, West for waiting protection, then East and North by normal priority. Only after those four phases do the seven new vehicles arrive. South's new request affects the second round.

The Extended Round-Based MIPS32 Controller completes **20 phases**, serves **142 vehicles** and records **336 seconds of green**. Final queues are 1, 0, 5 and 2. The [Original Simulation Report](examples/step7-report.txt) shows different totals for the same input because the Original MIPS32 Controller serves at most one road per cycle.

## Testing

All 36 tests passed in a clean Windows checkout with Python 3.13.14, Panda3D 1.10.16, Java 25 and MARS 4.5. The suite covers both MIPS32 controllers, phase order within each round, emergency arrivals, input validation, report consistency, playback and 3D movement.

Run the full suite in a Windows desktop session with Java, the JAR, Tkinter and Panda3D available. Tests open real windows.

```powershell
py -3.13 -m unittest discover -s tests -v
```

To test MARS and the round parser without opening a graphics window, run the following command. Java and the JAR are still required.

```powershell
py -3.13 -m unittest discover -s tests -p test_rounds.py -v
```

## Project structure

```text
Adaptive-Traffic-Signal-Management-System/
├── AdaptiveTrafficSystem_RoundBased.asm   Extended Round-Based MIPS32 Controller
├── AdaptiveTrafficSystem.asm              Original MIPS32 Controller
├── game3d/                               3D Traffic Simulator
├── gui/                                  Wizard, shared timeline and Tkinter viewers
├── traffic_engine/                       Validators, runners and parsers
├── tests/                                MIPS, Tkinter and Panda3D tests
├── docs/                                 Screenshots and round guide
├── examples/step7-report.txt             Original Simulation Report
├── tools/README.md                       MARS installation and verification
├── traffic.txt                           Sample input for both controllers
├── requirements.txt
├── .gitignore
├── LICENSE                               MIT License
└── README.md
```

## Limitations

- This educational model is unsuitable for controlling real traffic signals. It assumes a service rate of one vehicle per two green seconds.
- Vehicles go straight through. The model omits turns, pedestrians, lane changes and live sensors.
- MIPS reports road-level requests and aggregate counts. Individual positions, acceleration and flashing lights illustrate those records. The renderer omits distant queue tails while retaining the full counts.
- All-red transitions and arrival animation add viewing time only. They do not increase MIPS green or waiting totals.

## Future improvements

Possible extensions include protected turns, pedestrian phases, measured traffic inputs and exportable comparisons of timing strategies.

## License and third-party components

The original project code and documentation are available under the [MIT License](LICENSE). Third-party software and fonts retain their own copyrights and license terms.

- [MARS 4.5](tools/README.md) by Pete Sanderson and Kenneth Vollmar is installed separately under its [own MIT license](https://github.com/dpetersanderson/MARS/blob/main/MARSlicense.txt).
- [Panda3D](https://www.panda3d.org/license/) is installed through pip under the Modified BSD License.
- The simulator builds the city and vehicle meshes procedurally. It loads fonts at runtime. The repository does not include third-party models, font files or simulator binaries.

## Author

**Ali Usman**

GitHub: [@aliusman-ai](https://github.com/aliusman-ai)

Project: [Adaptive Traffic Signal Management System](https://github.com/aliusman-ai/Adaptive-Traffic-Signal-Management-System)

© 2026 Ali Usman

