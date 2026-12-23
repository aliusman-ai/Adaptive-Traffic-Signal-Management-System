"""Lightweight, resolution-independent HUD with mouse and keyboard controls."""
import os
from pathlib import Path

from direct.gui.DirectGui import DirectButton, DirectFrame
from panda3d.core import Filename, NodePath, TextNode, TransparencyAttrib

from gui.playback import DESTINATION
from traffic_engine.inputs import ROADS
from .mesh import rgb
from .world import MODES

INK = "f4fbff"
MUTED = "b4cadd"
MINT = "52f0c2"
GOLD = "ffcb67"
RED = "ff7981"
NAVY = (.033,.073,.123,.95)


class Hud:
    def __init__(self, base):
        self.base = base
        self.root = base.pixel2d.attachNewNode("Traffic HUD")
        self.root.setTransparency(TransparencyAttrib.MAlpha)
        self.fonts = []
        windows = os.environ.get("WINDIR")
        for filename in ("segoeui.ttf","segoeuib.ttf","consola.ttf"):
            path = Path(windows) / "Fonts" / filename if windows else None
            font = base.loader.loadFont(str(Filename.fromOsSpecific(str(path)))) if path and path.is_file() else base.loader.loadFont("cmr12")
            if hasattr(font, "setPixelsPerUnit") and not font.getNumPages():
                font.setPixelsPerUnit(46)
            self.fonts.append(font)
        self.last_size = None
        self.hud = self.root.attachNewNode("hud")
        self.left = self.panel(self.hud,18,16,316,154)
        self.panel(self.left,0,0,4,154,rgb(MINT))
        self.step = self.text(self.left,17,25,15,MUTED,1)
        self.title = self.text(self.left,17,59,27,MINT,1)
        self.reason = self.text(self.left,17,83,15)
        self.timer = self.text(self.left,17,113,17,INK,1)
        self.extra = self.text(self.left,17,138,14,GOLD,1)
        self.right = self.panel(self.hud,0,16,283,168)
        for x,heading in zip((15,106,172,230), ("APPROACH","CARS","WAIT","SCORE")):
            self.text(self.right,x,24,12,MUTED,1,heading)
        self.rows = {name:[self.text(self.right,x,52+i*25,16,INK,1 if not j else 0)
                           for j,x in enumerate((15,106,172,230))] for i,name in enumerate(ROADS)}
        self.note = self.text(self.right,15,153,13,GOLD,1)
        self.controls = self.panel(self.hud,0,0,1188,64)
        self.buttons = {}
        x = 10
        for key,caption,width,callback in [
            ("toggle","Start",92,base.toggle), ("restart","Restart",80,base.restart_replay),
            ("back","< Phase",89,lambda: base.seek("phase",-1)),
            ("next","Phase >",89,lambda: base.seek("phase",1)),
            ("prevRound","< Cycle",82,lambda: base.seek("cycle",-1)),
            ("nextRound","Cycle >",82,lambda: base.seek("cycle",1)),
            ("speed","1x speed",100,base.speed), ("camera","Intersection",166,base.camera_mode),
            ("edit","Edit traffic input",150,base.edit), ("report","View report",130,self.report)]:
            self.buttons[key] = self.button(self.controls,x,11,width,caption,callback,key=="toggle")
            x += width+12
        self.help = self.text(self.hud,0,0,15,INK,1,"Drag to orbit    /    Scroll to zoom")
        self.help_path = NodePath(self.help)
        self.help.setShadow(.05,.05)
        self.sheet = self.panel(self.root,0,0,760,566,(.032,.063,.103,.99))
        self.page_title = self.text(self.sheet,24,35,21,MINT,1)
        self.body = self.text(self.sheet,24,70,17,INK,2)
        self.button(self.sheet,24,509,122,"Previous",lambda:self.page(-1))
        self.button(self.sheet,157,509,110,"Next",lambda:self.page(1))
        self.button(self.sheet,603,509,130,"Close",self.report,True)
        self.sheet.hide()
        self.resize()

    def panel(self,parent,x,y,w,h,color=NAVY):
        return DirectFrame(parent=parent,frameSize=(0,w,-h,0),frameColor=color,pos=(x,0,-y))

    def text(self,parent,x,y,size,color=INK,style=0,value=""):
        text = TextNode("text")
        text.setFont(self.fonts[style])
        text.setText(value)
        text.setTextColor(*rgb(color))
        node = parent.attachNewNode(text)
        node.setPos(x,0,-y)
        node.setScale(size)
        return text

    def button(self,parent,x,y,w,caption,callback,primary=False):
        color = rgb(MINT if primary else "20374d")
        return DirectButton(parent=parent,text=caption,text_font=self.fonts[1],
                            text_scale=16,text_pos=(0,-5),text_fg=rgb("0a2231" if primary else INK),
                            pos=(x+w/2,0,-y-21),frameSize=(-w/2,w/2,-21,21),
                            relief="flat",frameColor=(color,rgb("48ae9d" if primary else "21495e"),
                            rgb("88ffdb" if primary else "395970"),color),
                            pressEffect=False,command=callback)

    def resize(self):
        size = self.base.win.getXSize(),self.base.win.getYSize()
        if size == self.last_size or min(size)<2:
            return
        self.last_size = size
        scale = min(size[0]/1240,size[1]/670)
        w,h = size[0]/scale,size[1]/scale
        self.root.setScale(scale)
        self.right.setX(w-301)
        self.controls.setPos((w-1188)/2,0,78-h)
        self.sheet.setPos((w-760)/2,0,(566-h)/2)
        self.help_path.setPos(w/2-122,0,-34)

    def page(self, offset):
        self.page_index = max(0,min(len(self.pages)-1,self.page_index+offset))
        self.page_title.setText(f"MARS 4.5    /    Round report      {self.page_index+1} of {len(self.pages)}")
        self.body.setText(self.pages[self.page_index])

    def report(self):
        if not self.sheet.isHidden():
            self.sheet.hide()
            self.hud.show()
            return
        self.base.replay.playing = False
        self.hud.hide()
        lines = self.base.replay.batch.report.splitlines()
        self.pages = ["\n".join(lines[i:i+19]) for i in range(0,len(lines),19)]
        self.page_index = 0
        self.page(0)
        self.sheet.show()

    def update(self,replay,mode):
        self.resize()
        scene = replay.scene
        phase, cycle = scene.phase, scene.cycle
        step = f"CYCLE  {cycle.number} / {len(replay.batch.cycles)}"
        if phase:
            step += f"       PHASE  {phase.number} / {len(cycle.phases)}"
        self.step.setText(step)
        self.title.setTextColor(*rgb(MINT if scene.active or replay.complete else GOLD))
        if scene.active:
            self.title.setText(f"{phase.selected}  →  {DESTINATION[phase.selected]}")
            self.reason.setText(phase.reason)
            self.timer.setText(f"Green  {max(0,scene.duration-replay.elapsed):.1f} / {phase.green_seconds} s")
            self.extra.setText(f"Served   {replay.crossed()} / {phase.served}      |      MIPS green phase")
        elif replay.complete:
            totals = replay.batch.totals
            self.title.setText("Simulation complete")
            self.reason.setText(f"Arrivals: {totals.arrivals}   /   New requests: {totals.emergency_requests}")
            self.timer.setText(f"{totals.served} served   /   {totals.green_seconds} s green")
            self.extra.setText("Final queues    •    View report for details")
        elif phase:
            self.title.setText("All red")
            self.reason.setText(f"{phase.selected} cleared")
            self.timer.setText(f"{phase.served} served in {phase.green_seconds} s")
            self.extra.setText("Signal change")
        else:
            self.title.setText("New arrivals")
            self.reason.setText(f"Vehicles: {cycle.totals.arrivals}   /   New requests: {cycle.totals.emergency_requests}")
            self.timer.setText("   ".join(f"{r[0]} +{n}" for r,n in zip(ROADS,cycle.arrivals.counts)))
            self.extra.setText(f"Cycle {cycle.number} complete    •    {cycle.totals.served} served")
        pending = []
        for name,q in replay.queues().items():
            emergency = q.emergency or (scene.kind == "arrivals" and cycle.final[name].emergency)
            if emergency:
                pending.append(name[0])
            protected = scene.active and phase.classes[name]==2
            color = MINT if name==scene.active else GOLD if protected else INK
            for j,(cell,value) in enumerate(zip(self.rows[name],(name+(" !" if emergency else ""),
                                              q.vehicles,f"{q.waiting}s",phase.scores[name] if phase else "-"))):
                cell.setText(str(value))
                cell.setTextColor(*rgb(RED if emergency and j==0 else color))
        self.note.setText("Emergency:  " + "  ".join(pending) if pending else
                          "Amber: 120 s waiting protection" if scene.active and 2 in phase.classes.values() else
                          "Scores and waits at phase start" if scene.active else "MIPS32    /    Round-based replay")
        self.note.setTextColor(*rgb(RED if pending else MUTED))
        for name,value in (("toggle","Pause" if replay.playing else "Start" if replay.complete or replay.now==0 else "Resume"),
                           ("speed",f"{replay.speed:g}x speed"),("camera",f"Cam: {MODES[mode]}")):
            if self.buttons[name]["text"] != value:
                self.buttons[name]["text"] = value
        self.help_path.show() if mode==2 else self.help_path.hide()
