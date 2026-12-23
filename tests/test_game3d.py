"""Exercise the real MARS batch and Panda3D scene. Requires a graphics desktop."""
import unittest

from panda3d.core import PerspectiveLens
from game3d.main import Game
from game3d.motion import LIMIT, STOP, LANES, Replay, distance
from game3d.world import MODES
from traffic_engine import rounds
from traffic_engine.inputs import Arrivals, Road, Scenario, ROADS


def setUpModule():
    global example
    scenario = Scenario.read(rounds.ROOT / "traffic.txt")
    example = rounds.run(scenario)


class PathTests(unittest.TestCase):
    def setUp(self):
        self.r = Replay(example)

    def test_mars_priority_order_and_phase_lengths(self):
        first = self.r.scenes[:8:2]
        self.assertEqual([s.active for s in first], ["South","West","East","North"])
        self.assertEqual([s.duration for s in first], [22,14,34,27])
        self.assertEqual([s.phase.served for s in first], [11,7,17,13])
        self.assertEqual([s.phase.classes[s.active] for s in first],[3,2,1,1])
        self.assertEqual(len(self.r.trips),142)
        self.assertEqual(len([s for s in self.r.scenes if s.active]),20)
        self.assertEqual(example.totals.green_seconds,336)

    def test_all_crossings_and_lane_spacing(self):
        r = self.r
        passed = set()
        for i,s in enumerate(r.scenes):
            r.seek(i)
            for frame in range(int(s.duration*10)+1):
                r.elapsed = frame/10
                lanes = {}
                inside = set()
                for car in r.cars():
                    self.assertIn(car.x,LANES)
                    self.assertLessEqual(abs(car.y),LIMIT)
                    lanes.setdefault((car.road,car.x),[]).append(car.y)
                    if car.y>14:
                        passed.add((car.road,car.serial))
                    if -11 < car.y < 11:
                        inside.add(car.road)
                    if car.road != s.active and car.y < 0:
                        self.assertLessEqual(car.y,STOP)
                self.assertTrue(inside <= {s.active})
                for cars in lanes.values():
                    cars.sort()
                    self.assertTrue(all(b-a >= 4.5 for a,b in zip(cars,cars[1:])))
            if s.active:
                self.assertEqual(r.crossed(), s.phase.served)
                self.assertEqual(r.queues()[s.active].vehicles,s.phase.after[s.active].vehicles)
        self.assertEqual(len(passed),example.totals.served)
        self.assertEqual(r.queues(), example.final)

    def test_launch_arrival_and_emergency(self):
        self.assertEqual(distance(0),0)
        self.assertGreater(distance(2)-distance(1),distance(1)-distance(0))
        empty = Road(0,0,0)
        scenario = Scenario((empty,)*4, (Arrivals((0,3,20,0),(0,1,0,0)), Arrivals((0,)*4,(0,)*4)))
        r = Replay(rounds.run(scenario))
        self.assertEqual(r.scene.kind, "arrivals")
        self.assertEqual(r.queues()["South"], empty)
        ys = []
        for second in [5,6,7,8]:
            r.elapsed = second
            ambulance, = [c for c in r.cars() if c.flashing]
            self.assertEqual(ambulance.road,"South")
            ys.append(ambulance.y)
        self.assertGreater(ys[1]-ys[0],ys[3]-ys[2])
        r.seek(1)
        self.assertEqual(r.scene.active,"South")
        self.assertEqual(r.queues()["South"].vehicles,3)
        self.assertTrue(any(c.flashing for c in r.cars()))

    def test_pause_navigation_restart_and_speed(self):
        r = self.r
        r.restart()
        r.speed = 4
        r.advance(1)
        r.toggle()
        pose = list(r.cars())
        r.advance(20)
        self.assertEqual(r.elapsed,4)
        self.assertEqual(pose,list(r.cars()))
        r.navigate("phase",1)
        self.assertEqual(r.scene.active,"West")
        r.navigate("cycle",1)
        self.assertEqual(r.scene.cycle.number,2)
        self.assertEqual(r.scene.phase.before, example.cycles[0].final)
        r.navigate("cycle",-1)
        self.assertEqual(r.index,0)
        r.restart()
        r.advance(1e3)
        self.assertTrue(r.complete)
        self.assertFalse(r.playing)
        self.assertEqual(r.queues(),example.final)

    def test_bounded_large_queue(self):
        large = Scenario((Road(10000,100000,1),)*4,(Arrivals((200,)*4,(1,)*4),))
        replay = Replay(rounds.run(large))
        self.assertLess(len(list(replay.cars())),200)
        self.assertEqual(len(replay.trips),80)
        replay.seek(len(replay.scenes)-1)
        self.assertEqual(replay.queues()["North"].vehicles,10180)


class EditTests(unittest.TestCase):
    def test_reopen_after_edit(self):
        game = Game(Replay(example))
        try:
            game.taskMgr.step()
            game.hud.buttons["edit"].commandFunc(None)
            self.assertTrue(game.editing)
        finally:
            game.destroy()
        reopened = Game(Replay(example))
        self.addCleanup(reopened.destroy)
        reopened.taskMgr.step()
        self.assertEqual(len(reopened.taskMgr.getTasksNamed("MIPS replay")),1)


class SceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Game(Replay(example))
        cls.addClassCleanup(cls.game.destroy)
        cls.game.graphicsEngine.renderFrame()

    def setUp(self):
        self.g = self.game
        self.r = self.g.replay
        self.r.seek(0)
        self.r.playing = False
        self.g.world.mode = 0
        self.g.paint(0)

    def test_real_geometry_and_perspective(self):
        self.assertIsInstance(self.g.camLens,PerspectiveLens)
        self.assertGreater(self.g.camera.getZ(),10)
        self.assertGreater(len(self.g.world.city.root.findAllMatches("**/+GeomNode")),50)
        self.assertGreater(self.g.world.nodes["South",0].getTightBounds()[1].z,2)
        self.assertIn(("South",0),self.g.world.beacons)

    def test_transform_directions_and_lights(self):
        for i,(road,dx,dy) in enumerate([("South",0,1),("West",1,0),("East",-1,0),("North",0,-1)]):
            self.r.seek(i*2)
            self.g.paint(0)
            self.assertEqual(self.g.world.city.active,road)
            self.assertEqual([n for n in ROADS if not self.g.world.city.strips[n].isHidden()],[road])
            car = self.g.world.nodes[road,0]
            start = car.getPos(self.g.render)
            self.r.elapsed = 3.6
            self.g.paint(.01)
            end = car.getPos(self.g.render)
            self.assertLess(start.x*dx+start.y*dy,-11)
            self.assertGreater(end.x*dx+end.y*dy,14)
            self.assertAlmostEqual((end.x-start.x)*dy-(end.y-start.y)*dx,0,places=4)
            self.r.seek(i*2+1)
            self.g.paint(0)
            self.assertIsNone(self.g.world.city.active)

    def test_camera_modes_and_report(self):
        g = self.g
        positions = []
        for _ in MODES:
            g.paint(.01)
            positions.append(tuple(g.camera.getPos()))
            g.hud.buttons["camera"]["command"]()
        self.assertEqual(len(set(positions)),3)
        g.world.mode = 2
        g.world.zoom(.9)
        self.assertLess(g.world.radius,49)
        g.hud.buttons["toggle"]["command"]()
        self.assertTrue(self.r.playing)
        g.hud.buttons["report"]["command"]()
        self.assertFalse(self.r.playing)
        self.assertIn("ROUND SIGNAL REPORT",g.hud.body.getText())
        g.hud.page(100)
        self.assertIn("FINAL SUMMARY",g.hud.body.getText())
        g.hud.report()
