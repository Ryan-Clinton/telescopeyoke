# The focuser's electronics box (finder-shoe version)

Designed 1 December 2026; not printed or fitted yet. It holds the Nano's
screw-terminal board and the TMC2209 carrier (`docs/focuser.md`), with a pod
for the MLX90614 and a shelter for the BME280. Print in PETG or ASA.

- `focuser_box_shoe.scad`: the source (OpenSCAD).
- Six STLs: box, lid, pod, podback, screen (the BME280 shelter), and slice
  (the bottom 16 mm of the box, to try the foot and the Nano's holes first).
- The foot is not here (CC BY-NC-SA): Printables
  [1295293](https://www.printables.com/model/1295293-svbony-sv241-powerbox-finder-foot),
  31 mm wide, holes 20 mm apart, two M4 x 16 screws into M4 nuts in the floor.

Outside: 110.6 mm across the tube, 75 along it, 65 tall with the lid (the
lid's lip adds 2 mm all round near the top). The foot is off-centre, 42.5 mm
from the focuser side. The Nano's board is measured.

Weather: the lid is solid with a lip outside the walls, drains in the floor,
vents high on the driver's end wall only (the driver is off between moves).
It is not sealed: the box turns with the mount, so no face always points
down. The thermistor lead goes through a PG7 gland; the motor lead's plug is
too big for one, so a grommet or hot glue, and a cable tie inside. A cord
goes from the lug to the tube ring.

Sky sensor: the dew shield reaches 250 mm past the front of the tube. Its rim
is then about 15 degrees below a level sensor's line (assuming the sensor is
about 80 mm behind the front and 90 above the shield: neither measured), so
the pod leans 35 degrees outward and the rim is about 50 off its axis. The
BAA's 45 degree half view is where it is half as sensitive, so the rim can
still count a little: compare readings with the shield on and off. It no
longer looks exactly where the telescope does, and at some pointings it
leans towards the horizon. Check both sensors against readings taken outside
the box before relying on them.

Print: 0.2 mm layers, 4 walls, 25-35% infill, the foot more. The pod needs
supports. Foot and slice first.

Not yet checked: clearance to the focuser, motor and tube ring; the foot's
fit in the shoe and its stiffness under the loaded box; the driver's real
size (42 mm square, 24 deep assumed); the GY-906 board's size.
