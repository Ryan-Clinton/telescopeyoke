# The focuser's electronics box (finder-shoe version)

Designed 1 December 2026; not printed or fitted yet. It holds the Nano's
screw-terminal board and the TMC2209 carrier (`docs/focuser.md`), with a pod
for the MLX90614 and a shelter for the BME280. Print in PETG or ASA.

- `focuser_box_shoe.scad`: the source (OpenSCAD). The comments about the top
  bar are from the older version; `mount = "shoe"` is this one.
- The five STLs: box, lid, pod, podback, screen (the BME280 shelter).
- The foot is not here (CC BY-NC-SA): Printables
  [1295293](https://www.printables.com/model/1295293-svbony-sv241-powerbox-finder-foot),
  31 mm wide, holes 20 mm apart, two M4 x 16 screws into M4 nuts in the floor.

Outside: 110.6 mm across the tube, 75 along it, 65 tall with the lid. The
foot is off-centre, 42.5 mm from the focuser side.

Not yet checked: clearance to the focuser, motor and tube ring; the foot's
fit in the Sky-Watcher shoe; the driver's real size (42 mm square, 24 deep
assumed); the GY-906 board's size; whether the dew shield enters the sky
sensor's view. The lid's cooling slots can face the sky.
