// The NEMA 17 focuser's electronics box for the 150P's finder shoe, with the
// BME280 on it and places for a sky sensor later. Across the tube is x, along it y (y = 0 towards the
// front), outward z. The driver's end (large x) is the focuser's side.
// The foot is Printables 1295293 (31 wide, holes 20 apart), on two M4 x 16
// screws into M4 nuts dropped in the floor before the driver goes in.
//
// Parts, each printed on its own (PETG or ASA, not PLA): "box", "lid", "screen" (BME280), "slice" (the bottom 16 mm of the
// box, to try the foot and the Nano's holes first), "all" to look at. "pod" and
// "podback" are a draft for a 90 degree sensor on a post: not for printing.
// openscad -D 'part="box"' -o focuser_box_shoe_box.stl focuser_box_shoe.scad
part = "all";
$fn = 48;

// ---- measure these on the real boards and change them ----
nano = [53, 36.5];      // screw-terminal board, holes 42 apart along it
nano_tall = 30;         // its height with the Nano in it, from the board's underside
drv = 42;               // red driver board, square; holes 35.56 apart
drv_depth = 24;         // how far the TMC2209 (with heatsink and the
                        // carrier's capacitor) stands off the board's face
gy_w = 11.5; gy_l = 17; gy_t = 1.6; can_d = 9.2; can_c = 5.5;   // GY-906
// -----------------------------------------------------------

wall = 2.5; floor_t = 7; lid_t = 3;
post_h = 6;                                 // Nano board's height above the floor
drv_off = 6;                                // driver standoffs' length
gap = 3;                                    // between the Nano and the TMC2209
in_x = 2 + nano[0] + gap + drv_depth + 1.6 + drv_off + 1 + 15;   // 105.6
in_y = 70;
in_h = 55;
out_x = in_x + 2*wall; out_y = in_y + 2*wall; out_h = floor_t + in_h;

// inside coordinates: origin at the inside corner on the floor's top
nano_c = [6 + nano[0]/2, in_y/2];
drv_face = in_x - drv_off - 1.6;            // the driver board's front face
drv_c = [in_y/2, 5 + drv/2];              // its centre (y, z) on the end wall
bar_x = in_x - 40;                             // the foot's middle

// lid screws: two at the Nano end corners, two along the side walls in
// the driver's bay, clear of its board
lid_screws = [[3.2, 3.2], [3.2, in_y - 3.2], [in_x - drv_off - 1.6 - 9, 3.2], [in_x - drv_off - 1.6 - 9, in_y - 3.2]];

module rr(l, w, h, r=3) { hull() for (x=[r, l-r], y=[r, w-r]) translate([x,y,0]) cylinder(r=r, h=h); }
module at_in(p) translate([wall + p[0], wall + p[1], floor_t]) children();

skin = 0.8;     // left over each blind hole, to be drilled out when wanted
tilt = 15;      // the pod's lean outward, and the height of its post: together
riser = 50;     // they keep the dew shield (250 past the front) to about 5% of
                // what the sensor sees, by calculation
skirt = 3; skirt_t = 1.6; skirt_fit = 0.4;  // the lid's lip outside the walls

// the BME280 shelter on the front wall, in the driver's half, and the
// pod on the lid in the Nano's half
scr = [26, 18, 30];                         // across, out from the wall, tall
scr_x = 52; scr_z = 16;
pod_l = 20; pod_w = 28; pod_h = 26; sens_z = 14; hood_half = 50;
pod_x = 28; pod_y = 6;                      // pod's middle across, its front from the lid's front edge

module box() {
  difference() {
    rr(out_x, out_y, out_h);
    translate([wall, wall, floor_t]) cube([in_x, in_y, in_h + 1]);
    // M4 nut pockets and screw holes for the foot
    for (s = [-10, 10]) at_in([bar_x, in_y/2 + s]) {
      translate([0, 0, -3.6]) cylinder(d=7.3*1.155, h=5, $fn=6);
      translate([0, 0, -floor_t - 1]) cylinder(d=4.4, h=floor_t + 2);
    }
    // drains near the corners
    for (x = [12, in_x - 4], y = [4, in_y - 4]) at_in([x, y]) translate([0, 0, -floor_t - 1]) cylinder(d=3, h=floor_t + 2);
    // Nano end wall (x=0): the USB-C panel socket (flange 37 x 17,
    // screws 28 apart, the plug through a 15 x 10 opening)
    translate([-1, wall + in_y/2 - 7.5, floor_t + 22]) cube([wall + 2, 15, 10]);
    for (s = [-14, 14]) translate([-1, wall + in_y/2 + s, floor_t + 27]) rotate([0, 90, 0]) cylinder(d=2.6, h=wall + 2);
    // front wall (y=0): the thermistor lead through a PG7 gland, at the Nano end
    translate([wall + 18, -1, floor_t + 12]) rotate([-90, 0, 0]) cylinder(d=12.6, h=wall + 2);
    // back wall (y=in_y), in the driver's bay: the 12 V DC-099 socket low
    // down and the motor lead (its plug through 10 mm) high up
    translate([wall + nano[0] + 20, out_y - wall - 1, floor_t + 9]) rotate([-90, 0, 0]) cylinder(d=11, h=wall + 2);
    translate([wall + nano[0] + 20, out_y - wall - 1, floor_t + 38]) rotate([-90, 0, 0]) cylinder(d=10, h=wall + 2);
    // for a sky sensor mounted elsewhere: a second PG7 hole, blind from inside
    translate([wall + 18, skin, floor_t + 38]) rotate([-90, 0, 0]) cylinder(d=12.6, h=wall + 2);
    // the BME280's wires into its shelter, and the shelter's two screws
    translate([scr_x, -1, scr_z + scr[2] - 9]) rotate([-90, 0, 0]) cylinder(d=5, h=wall + 2);
    for (dx = [-scr[0]/2 - 4, scr[0]/2 + 4]) translate([scr_x + dx, -1, scr_z + scr[2]/2]) rotate([-90, 0, 0]) cylinder(d=3.4, h=wall + 2);
    // vents in the driver end wall, either side of its standoffs
    for (y = [10:5:in_y - 10]) if (abs(abs(y - in_y/2) - 35.56/2) > 6) translate([out_x - wall - 1, wall + y - 1.5, floor_t + in_h - 10]) cube([wall + 2, 3, 5]);
  }
  // a lug on the mirror-end wall for a cord to the tube ring
  translate([25, out_y - 0.2, 0]) difference() { cube([14, 10, 6]); translate([7, 5.5, -1]) cylinder(d=4.5, h=8); }
  // Nano posts: the board's two holes, one in the middle of each short end
  for (s = [-1, 1]) at_in([nano_c[0] + s*21, nano_c[1]]) translate([0, 0, -0.2])
    difference() { cylinder(d=7, h=post_h + 0.2); translate([0, 0, 1]) cylinder(d=2.6, h=post_h); }
  // driver standoffs, out from the end wall
  for (sy = [-1, 1], sz = [-1, 1]) translate([wall + in_x + 0.2, wall + drv_c[0] + sy*35.56/2, floor_t + drv_c[1] + sz*35.56/2])
    rotate([0, -90, 0]) difference() { cylinder(d=7, h=drv_off + 0.2); translate([0, 0, 1]) cylinder(d=2.6, h=drv_off); }
  // lid screw posts
  for (p = lid_screws) at_in(p) translate([0, 0, -0.2])
    difference() { cylinder(d=7, h=in_h + 0.2); translate([0, 0, 1]) cylinder(d=2.8, h=in_h); }
}

// the lid, modelled flat side down; in place it is turned over
pod_screws = [for (s = [-1, 1]) [pod_x + s*(pod_w/2 + 5), pod_y + pod_l/2 + 2]];
pod_wire = [pod_x, pod_y + 12];

module lid() {
  difference() {
    union() {
      rr(out_x, out_y, lid_t);
      // the lip outside the walls
      difference() {
        translate([-skirt_t - skirt_fit, -skirt_t - skirt_fit, 0]) rr(out_x + 2*(skirt_t + skirt_fit), out_y + 2*(skirt_t + skirt_fit), lid_t + skirt, 4);
        translate([-skirt_fit, -skirt_fit, lid_t]) rr(out_x + 2*skirt_fit, out_y + 2*skirt_fit, skirt + 1);
      }
      translate([wall + 0.3, wall + 0.3, lid_t]) difference() {
        cube([in_x - 0.6, in_y - 0.6, 3]);
        translate([1.5, 1.5, -1]) cube([in_x - 3.6, in_y - 3.6, 5]);
      }
    }
    for (p = lid_screws) {
      translate([wall + p[0], wall + p[1], -1]) cylinder(d=3.4, h=lid_t + 5);
      translate([wall + p[0], wall + p[1], lid_t]) cylinder(d=8, h=4);
    }
    // for a sky sensor's post later: two M3 holes 38 apart and a wire hole,
    // blind from outside, to be drilled through when wanted
    for (p = pod_screws) translate([p[0], out_y - p[1], skin]) cylinder(d=3.4, h=lid_t + 5);
    translate([pod_wire[0], out_y - pod_wire[1], skin]) cylinder(d=6, h=lid_t + 5);
  }
}

// The pod, modelled as it sits on the lid's top face (z=0), looking along
// -y out past the box's front end.
module lean() translate([0, pod_y + pod_l, riser]) rotate([-tilt, 0, 0]) translate([0, -pod_y - pod_l, 0]) children();

module pod() {
  fit = 0.4;
  difference() {
    union() {
      lean() translate([pod_x - pod_w/2, pod_y, 0]) rr(pod_w, pod_l, pod_h, 2);
      hull() {          // the wedge under it
        lean() translate([pod_x - pod_w/2, pod_y, 0]) rr(pod_w, pod_l, 2, 2);
        translate([pod_x - pod_w/2, pod_y + pod_l*(1 - cos(tilt)), 0]) rr(pod_w, pod_l*cos(tilt), riser, 2);
      }
      hull() for (p = pod_screws) translate([p[0], p[1], 0]) cylinder(d=9, h=4);
      lean() translate([pod_x, pod_y + 0.01, sens_z]) rotate([90, 0, 0])
        cylinder(d1=can_d + 6, d2=can_d + 6 + 2*5*tan(hood_half), h=5);
    }
    for (p = pod_screws) { translate([p[0], p[1], -1]) cylinder(d=3.4, h=6); translate([p[0], p[1], 4]) cylinder(d=7, h=riser); }
    translate([pod_wire[0], pod_wire[1], -1]) cylinder(d=6, h=riser + 8);
    lean() {
      // the opening flares wider than the BAA's 45 degree half view
      translate([pod_x, pod_y + 0.02, sens_z]) rotate([90, 0, 0])
        cylinder(d1=can_d + 1, d2=can_d + 1 + 2*5.1*tan(hood_half), h=5.1);
      translate([pod_x, pod_y - 1, sens_z]) rotate([-90, 0, 0]) cylinder(d=can_d + 0.6, h=pod_l);
      translate([pod_x - (gy_w + fit)/2, pod_y + 3.5, sens_z - can_c - fit/2]) cube([gy_w + fit, pod_l, gy_l + fit]);
      translate([pod_x - 5, pod_y + 3.5 + gy_t + fit, 2]) cube([10, pod_l, pod_h - 5]);
      translate([pod_x - pod_w/2 + 2, pod_y + pod_l - 2, 2]) cube([pod_w - 4, 3, pod_h - 4]);
      for (s = [-1, 1]) translate([pod_x + s*10, pod_y + pod_l - 10, pod_h/2 + s*6]) rotate([-90, 0, 0]) cylinder(d=2.2, h=12);
      // a drain from the hood's mouth, ahead of the sensor
      translate([pod_x, pod_y - 2.2, -1]) cylinder(d=3, h=sens_z);
    }
  }
}

// modelled in the pod's own, unleaned, position
module podback() {
  fit = 0.4;
  difference() {
    union() {
      translate([pod_x - pod_w/2 + 2.2, pod_y + pod_l - 2, 2.2]) cube([pod_w - 4.4, 2, pod_h - 4.4]);
      translate([pod_x + 1.5, pod_y + 3.5 + gy_t + fit + 0.2, sens_z - 2]) cube([3.5, pod_l - 3.5 - gy_t - fit - 2.2 + 0.2, 10]);
    }
    for (s = [-1, 1]) translate([pod_x + s*10, pod_y + pod_l - 3, pod_h/2 + s*6]) rotate([-90, 0, 0]) cylinder(d=2.8, h=5);
  }
}

// The BME280's shelter, modelled in place on the front wall (y=0 outside
// face), hanging forward from it: louvres, an open floor, a solid roof.
// The board is held in the middle by a small cable tie through the louvres,
// touching no wall; it is never sealed in.
module screen() {
  difference() {
    union() {
      translate([scr_x - scr[0]/2, -scr[1], scr_z]) cube([scr[0], scr[1], scr[2]]);
      translate([scr_x - scr[0]/2 - 3, -scr[1] - 3, scr_z + scr[2] - 2]) cube([scr[0] + 6, scr[1] + 3, 2]);
      for (s = [-1, 1]) hull() for (dx = [scr[0]/2 - 1, scr[0]/2 + 4]) translate([scr_x + s*dx, 0, scr_z + scr[2]/2]) rotate([90, 0, 0]) cylinder(d=8, h=3);  // reaches into the shelter's wall
    }
    translate([scr_x - scr[0]/2 + 1.6, -scr[1] + 1.6, scr_z + 1.6]) cube([scr[0] - 3.2, scr[1], scr[2] - 3.6]);
    for (dx = [-scr[0]/2 - 4, scr[0]/2 + 4]) translate([scr_x + dx, 1, scr_z + scr[2]/2]) rotate([90, 0, 0]) cylinder(d=3.4, h=5);
    for (z = [scr_z + 4 : 4 : scr_z + scr[2] - 8]) {
      translate([scr_x - scr[0]/2 - 1, -scr[1] + 3, z]) cube([scr[0] + 2, scr[1] - 6, 2]);
      translate([scr_x - scr[0]/2 + 3, -scr[1] - 1, z]) cube([scr[0] - 6, 3, 2]);
    }
    for (x = [-scr[0]/2 + 4 : 4 : scr[0]/2 - 4]) translate([scr_x + x - 1, -scr[1] + 3, scr_z - 1]) cube([2, scr[1] - 6, 3]);
  }
}

// stand-ins for the boards, for the picture only
module boards() {
  at_in([nano_c[0] - nano[0]/2, nano_c[1] - nano[1]/2]) translate([0, 0, post_h]) {
    color("blue") cube([nano[0], nano[1], 1.6]);
    color("teal") translate([8, 8, 1.6]) cube([nano[0] - 16, nano[1] - 16, nano_tall - 1.6]);
  }
  translate([wall + drv_face, wall + drv_c[0] - drv/2, floor_t + drv_c[1] - drv/2]) {
    color("red") cube([1.6, drv, drv]);
    color("purple") translate([-drv_depth, drv/2 - 8, drv/2 - 10]) cube([drv_depth, 16, 20]);
  }
}

if (part == "box") box();
else if (part == "slice") intersection() { box(); translate([-20, -20, -1]) cube([200, 200, 17]); }
else if (part == "lid") lid();
else if (part == "pod") translate([0, 0, 0]) pod();
else if (part == "podback") rotate([-90, 0, 0]) translate([0, -pod_y - pod_l, 0]) podback();
else if (part == "screen") rotate([-90, 0, 0]) screen();          // open back down
else {
  color("dimgray") box();
  boards();
  color("silver") translate([0, out_y, out_h + lid_t]) rotate([180, 0, 0]) lid();
  color("orange") screen();
  // the foot, as measured from its file: 31 wide at the shoe, 18 at the box
  color("green") translate([wall + bar_x, wall + in_y/2 + 20, -20]) rotate([90, 0, 0]) linear_extrude(40)
    polygon([[-15.5, 0], [15.5, 0], [9, 11.3], [9, 20], [-9, 20], [-9, 11.3]]);
}
