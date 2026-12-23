"""Run with py -3.13 -m game3d.main from the project directory."""
import argparse
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox

from panda3d.core import ClockObject, loadPrcFileData
from direct.showbase.ShowBase import ShowBase

from gui.setup_dialog import BLANK, Setup
from gui.theme import configure, label, center
from traffic_engine import rounds
from traffic_engine.inputs import Scenario
from .hud import Hud
from .motion import Replay, RATES
from .world import World


def wizard(initial):
    """Tk owns the main thread only while Panda is closed."""
    root = tk.Tk()
    root.title("Traffic Simulation Setup")
    configure(root)
    root.overrideredirect(True)
    center(root,1,1)
    root.update()
    result = []
    pool = ThreadPoolExecutor(max_workers=1)

    def submit(scenario):
        form.grab_release()
        form.withdraw()
        center(root,360,80)
        status = label(root,"Running round-based MIPS in MARS…",16)
        status.pack(expand=True)
        future = pool.submit(rounds.run,scenario)

        def poll():
            if not future.done():
                root.after(60,poll)
                return
            try:
                result.append((scenario,Replay(future.result())))
            except Exception as error:
                status.destroy()
                center(root,1,1)
                form.deiconify()
                form.grab_set()
                messagebox.showerror("MARS simulation failed",str(error)[:1000],parent=form)
            else:
                root.quit()
        poll()

    form = Setup(root,initial,submit,root.quit)
    root.mainloop()
    root.destroy()
    pool.shutdown(wait=False)
    return result[0] if result else None


class Game(ShowBase):
    def __init__(self, replay, shadows=True):
        loadPrcFileData("traffic", "window-title Adaptive Traffic 3D  |  MIPS32\n"
                        "win-size 1152 600\naudio-library-name null\nsync-video 1\n"
                        "framebuffer-multisample 1\nmultisamples 4\n")
        super().__init__()
        self.replay = replay
        self.editing = False
        self.world = World(self,shadows)
        self.hud = Hud(self)
        self.accept("space",self.toggle)
        self.accept("r",self.restart_replay)
        self.accept("c",self.camera_mode)
        self.accept("s",self.speed)
        self.accept("arrow_right",self.seek,["phase",1])
        self.accept("arrow_left",self.seek,["phase",-1])
        self.accept("arrow_up",self.seek,["cycle",1])
        self.accept("arrow_down",self.seek,["cycle",-1])
        self.accept("tab",self.hud.report)
        self.accept("escape",self.escape)
        self.paint(0)
        self.replay_task = self.taskMgr.add(self.tick,"MIPS replay")

    def destroy(self):
        # ShowBase instances share a task manager. An edit starts a new window.
        if getattr(self, "replay_task", None) is not None:
            self.taskMgr.remove(self.replay_task)
            self.replay_task = None
        super().destroy()

    def userExit(self):
        self.taskMgr.stop()

    def escape(self):
        if self.hud.sheet.isHidden():
            self.userExit()
        else:
            self.hud.report()

    def edit(self):
        self.replay.playing = False
        self.editing = True
        self.taskMgr.stop()

    def toggle(self):
        if self.hud.sheet.isHidden():
            self.replay.toggle()

    def restart_replay(self):
        if self.hud.sheet.isHidden():
            self.replay.restart()

    def seek(self, unit, direction):
        if self.hud.sheet.isHidden():
            self.replay.navigate(unit,direction)
        else:
            self.hud.page(direction)

    def speed(self):
        self.replay.speed = RATES[(RATES.index(self.replay.speed)+1)%len(RATES)]

    def camera_mode(self):
        self.world.change_camera()

    def paint(self, dt):
        self.world.draw(self.replay,dt)
        self.hud.update(self.replay,self.world.mode)

    def tick(self, task):
        # Do not skip a whole intersection after a window drag or a GPU stall.
        dt = min(.1,ClockObject.getGlobalClock().getDt())
        self.replay.advance(dt)
        self.paint(dt)
        return task.cont


def main():
    parser = argparse.ArgumentParser(description="Panda3D traffic replay")
    parser.add_argument("--example", action="store_true", help="Load traffic.txt without the wizard")
    parser.add_argument("--no-shadows",action="store_true",help="Disable the GPU shadow map")
    args = parser.parse_args()
    if args.example:
        scenario = Scenario.read(rounds.ROOT/"traffic.txt")
        replay = Replay(rounds.run(scenario))
    else:
        setup = wizard(BLANK)
        if not setup:
            return
        scenario,replay = setup
    replay.playing = True
    while True:
        app = Game(replay,not args.no_shadows)
        try:
            app.run()
        finally:
            app.destroy()
        if not app.editing:
            break
        setup = wizard(scenario)
        if setup:
            scenario,replay = setup
            replay.playing = True


if __name__ == "__main__":
    main()
