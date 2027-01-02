"""Hyundai Ioniq 6, model year 2023 (before the facelift), as the owner ordered it.

Sources: Hyundai's EU press kit of January 2023 (length, width, height, wheelbase,
overhangs) and Hyundai Australia's Specification Guide of 2023 (tracks with 20-inch wheels,
clearance, tyres). The facelift (model years 2026 and 2027) is 70 to 80 mm longer: never
take numbers from its documents.

LINES is the shape. Its numbers were read from the side and top drawings of Hyundai's rescue
sheet KMH-CE1-RSB-01-202206, on a grid in real millimetres: a line of the body that shows in
both views gives y from the top view and z from the side view. `tools/trace_views.py`
compares the model with the drawings. No drawing shows the front or the rear, so the lines
near both ends, and everything between two lines, come from Hyundai's three-quarter photos.
"""

from math import cos, radians, sin

from .car import Band, Bar, Car, Fin, Lamp, Lip, Mirror, Panel, Seam, Wing

# One row per station, real mm: x, then the lines of the right side from the roof to the sill:
# z on the centre line; y, z of the edge of the roof or the windscreen; of the top of the side
# windows (the rail); of the beltline and the fender crest; of the widest point; of the lower
# side; of the bottom corner.
LINES = (
    #  x   centre    roof edge     rail       belt       widest     low side     bottom
    (   0,  600,  100,  598,  130,  588,  150,  565,  160,  480,  155,  360,  140,  275),
    (  12,  618,  150,  611,  220,  599,  275,  574,  310,  505,  300,  370,  285,  268),
    (  30,  642,  190,  632,  280,  616,  350,  584,  395,  515,  385,  380,  370,  258),
    (  60,  680,  240,  664,  350,  640,  455,  598,  520,  525,  512,  390,  495,  246),
    ( 100,  720,  290,  697,  430,  662,  572,  610,  660,  535,  652,  395,  632,  236),
    ( 150,  760,  330,  735,  505,  695,  655,  632,  748,  550,  740,  400,  718,  230),
    ( 200,  793,  380,  768,  565,  735,  722,  660,  808,  570,  800,  400,  776,  225),
    ( 250,  817,  430,  797,  625,  768,  772,  682,  848,  580,  840,  400,  814,  221),
    ( 300,  836,  480,  820,  675,  795,  808,  700,  880,  592,  872,  400,  846,  217),
    ( 450,  882,  550,  860,  765,  828,  852,  766,  934,  630,  926,  402,  898,  206),
    ( 575,  919,  590,  893,  778,  854,  864,  815,  940,  670,  930,  405,  900,  202),
    ( 700,  951,  600,  922,  770,  888,  856,  858,  940,  700,  928,  410,  898,  200),
    ( 850,  983,  600,  955,  760,  929,  838,  905,  940,  715,  926,  412,  896,  200),
    (1030, 1012,  600,  985,  745,  970,  822,  950,  937,  725,  922,  415,  892,  200),
    (1200, 1056,  620, 1034,  738, 1006,  822,  968,  934,  732,  920,  418,  890,  200),
    (1370, 1140,  662, 1084,  755, 1030,  825,  986,  933,  735,  918,  420,  888,  200),
    (1500, 1205,  690, 1130,  783, 1052,  825,  997,  933,  735,  918,  420,  886,  200),
    (1600, 1253,  685, 1183,  782, 1090,  825, 1006,  934,  733,  918,  420,  886,  200),
    (1700, 1298,  670, 1235,  760, 1160,  825, 1010,  935,  730,  918,  420,  886,  200),
    (1800, 1343,  648, 1280,  735, 1225,  824, 1013,  935,  728,  918,  420,  886,  200),
    (1900, 1385,  625, 1320,  712, 1270,  823, 1016,  936,  725,  918,  420,  886,  200),
    (2000, 1420,  612, 1356,  695, 1310,  822, 1019,  936,  722,  918,  420,  886,  200),
    (2200, 1461,  590, 1408,  670, 1370,  819, 1026,  937,  720,  918,  420,  886,  200),
    (2500, 1488,  570, 1436,  648, 1397,  815, 1035,  937,  720,  918,  420,  886,  200),
    (2700, 1495,  563, 1440,  645, 1398,  810, 1038,  937,  720,  918,  420,  886,  200),
    (3000, 1487,  548, 1428,  650, 1375,  800, 1037,  936,  722,  918,  420,  886,  200),
    (3200, 1468,  542, 1405,  662, 1340,  793, 1034,  936,  726,  919,  420,  887,  200),
    (3350, 1447,  545, 1382,  680, 1305,  788, 1030,  936,  730,  920,  420,  888,  200),
    (3500, 1418,  560, 1350,  703, 1255,  783, 1026,  938,  735,  922,  420,  890,  200),
    (3620, 1386,  585, 1316,  715, 1208,  780, 1020,  939,  738,  924,  420,  892,  202),
    (3800, 1322,  610, 1255,  728, 1133,  772, 1010,  940,  740,  925,  422,  893,  206),
    (4000, 1250,  620, 1180,  722, 1070,  758,  984,  938,  735,  922,  425,  890,  212),
    (4100, 1212,  615, 1142,  708, 1045,  750,  962,  935,  730,  918,  428,  886,  216),
    (4200, 1168,  602, 1105,  692, 1020,  738,  940,  925,  720,  907,  430,  874,  222),
    (4300, 1108,  588, 1060,  675,  992,  727,  922,  906,  705,  889,  432,  856,  232),
    (4400, 1066,  570, 1030,  655,  970,  714,  905,  885,  690,  868,  434,  834,  248),
    (4500, 1040,  540, 1010,  630,  950,  697,  885,  860,  672,  843,  436,  808,  262),
    (4600, 1000,  500,  976,  590,  926,  667,  860,  825,  652,  808,  440,  772,  275),
    (4650,  976,  468,  956,  563,  914,  642,  853,  797,  639,  780,  442,  744,  280),
    (4690,  953,  432,  935,  532,  900,  615,  846,  765,  625,  748,  445,  712,  284),
    (4705,  915,  418,  902,  522,  875,  608,  826,  752,  620,  736,  446,  701,  287),
    (4715,  860,  402,  853,  512,  836,  600,  803,  742,  615,  726,  448,  692,  290),
    (4740,  785,  370,  782,  490,  772,  580,  746,  703,  602,  688,  450,  656,  298),
    (4770,  735,  340,  732,  460,  722,  550,  700,  645,  590,  630,  455,  600,  312),
    (4800,  695,  300,  692,  400,  684,  475,  668,  545,  575,  533,  460,  508,  330),
    (4835,  655,  180,  652,  250,  645,  300,  628,  335,  550,  328,  465,  312,  352),
    (4855,  610,  100,  608,  140,  600,  165,  580,  180,  500,  176,  440,  166,  375),
)

# The windows with their black frames, from the same drawings. The side window runs from the
# door mirror to the tip behind the rear door, with the pillars between the panes as lines.
WINDOWS = (
    Panel("side_window", "from_side", (
        (1492, 996), (1560, 1050), (1630, 1110), (1700, 1160), (1800, 1225), (1900, 1270),
        (2000, 1310), (2100, 1345), (2200, 1370), (2350, 1390), (2500, 1397), (2700, 1398),
        (2850, 1392), (3000, 1375), (3200, 1340), (3350, 1303), (3500, 1253), (3600, 1215),
        (3700, 1176), (3800, 1131), (3900, 1080), (4000, 1015), (4058, 977), (3900, 1000),
        (3700, 1018), (3500, 1026), (3300, 1032), (3000, 1037), (2700, 1038), (2400, 1033),
        (2200, 1026), (2000, 1019), (1800, 1013), (1650, 1008)),
        pair=True, lines=(((2470, 1060), (2585, 1375)), ((2662, 1060), (2692, 1375)),
               ((3375, 1275), (3445, 1190), (3428, 1055)))),
    Panel("windscreen", "from_top", (
        (1152, 0), (1158, 200), (1175, 400), (1210, 550), (1255, 650), (1310, 715),
        (1380, 752), (1440, 752), (1600, 712), (1800, 660), (1950, 618), (2025, 608),
        (2000, 540), (1965, 400), (1945, 200), (1935, 0))),
    Panel("rear_window", "from_top", (
        (3633, 0), (3625, 250), (3612, 480), (3608, 560), (3625, 600), (3680, 618),
        (3850, 630), (4000, 636), (4070, 630), (4130, 600), (4190, 540), (4235, 440),
        (4262, 280), (4280, 120), (4285, 0))),
)

# The black trim. The heights come from the side view; how the parts meet at the nose comes from
# the photos. Two layers thick, so that they bend round the corners.
TRIM = (
    Band("sill", "from_side",
         lower=((1235, 180), (3440, 180)),
         upper=((1235, 268), (1800, 275), (2400, 285), (2900, 297), (3130, 308), (3200, 340),
                (3330, 462), (3440, 480)), pair=True, draft=55),
    Band("grille", "around_front",
         lower=((0, 352), (60, 352), (160, 355)),
         upper=((0, 425), (60, 424), (160, 420)), standing=True),
    Band("side_vent", "around_front",
         lower=((192, 312), (270, 314), (335, 330), (366, 338)),
         upper=((192, 530), (240, 512), (300, 450), (350, 392), (366, 377)), pair=True,
         standing=True, brim=4),
    Band("front_lip", "around_front",
         lower=((0, 240), (200, 205), (500, 185)),
         upper=((0, 318), (200, 286), (500, 270)), standing=True),
    Band("rear_cladding", "around_rear",
         lower=((4855, 330), (4800, 295), (4700, 255), (4400, 220), (4150, 190)),
         upper=((4855, 605), (4790, 600), (4700, 575), (4530, 548), (4150, 527)), draft=62,
         standing=True, brim=4),
)

# The headlights. Their outline comes from the side view, the lights in them from the photos: two
# projectors over two rows of pixels. At 1:24 a pixel is smaller than a line of the nozzle, so a
# group of them is one dash. The upper edge is about 10 mm (real) too low: higher up, the fender
# bends in two directions, and the flat lamp would have to stretch by 2.8 % instead of 1.0 %.
LAMPS = (
    Lamp("headlight", "around_front",
         lower=((150, 668), (200, 666), (300, 682), (350, 705), (450, 762), (560, 804)),
         upper=((150, 692), (200, 730), (250, 770), (300, 794), (400, 815), (560, 826)),
         pair=True, draft=35, colour="white",
         lit=((0.355, 0.545, 0.42, 0.72), (0.447, 0.545, 0.51, 0.72),
              (0.18, 0.21, 0.32, 0.33), (0.355, 0.16, 0.51, 0.27), (0.545, 0.20, 0.66, 0.31),
              (0.18, 0.44, 0.32, 0.55), (0.355, 0.35, 0.51, 0.46), (0.545, 0.415, 0.66, 0.525))),
)

# Two strips that go round the corners of the car: the black one across the nose, with the sensors
# behind it, and the light bar across the tail. Their lower edges must lie in a plane. The edges
# are those of the pocket, and the bar is about 0.5 mm (printed) lower: that is a lot for the
# thin sensor bar, so its pocket is 5 mm (real) higher than the strip in the drawing.
BARS = (
    Bar("sensor_bar", "around_front",
        lower=((0, 570), (200, 571), (465, 576)),
        upper=((0, 615), (200, 617), (465, 623))),
    Bar("tail_light", "around_rear",
        lower=((4855, 779), (4720, 778), (4650, 770), (4500, 752), (4350, 738), (4300, 734)),
        upper=((4855, 843), (4700, 845), (4650, 842), (4500, 810), (4350, 770), (4300, 758)),
        colour="red", light=(0.36, 0.62)),
)

# The two spoilers. Plan and heights come from the same drawings; how they curve across the
# car comes from the photos, so that is less exact.
DUCKTAIL = Lip(
    edge=((0, 4765, 930), (200, 4761, 930), (350, 4750, 929), (450, 4736, 925),
          (520, 4716, 913), (570, 4691, 893), (610, 4660, 866), (640, 4632, 842)),
    length=130, thickness=20)
WING = Wing(
    outline=((4296, 0), (4292, 120), (4275, 285), (4250, 440), (4262, 520), (4310, 566),
             (4370, 578), (4430, 562), (4500, 515), (4535, 450), (4560, 350), (4575, 250),
             (4586, 130), (4590, 0)),
    front=(4285, 1150), rear=(4590, 1112), crown=(560, 24))

# The door mirrors, from the side view and the top view. The real arm stands on the door just under
# the side window. Here it goes through the window: black on black, and there is room for a hole.
MIRROR = Mirror(
    window="side_window", glass=((1703, 893), (1772, 1072)), arm=1059,
    sections=((0, 0, 195, 1005, 1136), (8, -4, 200, 1003, 1138), (32, -20, 198, 1002, 1141),
              (61, -42, 179, 1003, 1138), (97, -56, 129, 1008, 1120), (118, -60, 60, 1015, 1098),
              (133, -46, -10, 1030, 1065)))

# The gaps round the doors and the lids, and the flush handles: from the side view, the top view and
# official photos (the wheels fix their scale). Those of the hood and of the trunk are the least
# exact. A line ends a little inside the pocket of a window, a strip or a lamp, or in an arch.
SEAMS = (
    Seam("front_door", "from_side", ((1545, 1016), (1445, 985), (1380, 932), (1345, 820),
                                     (1332, 570), (1345, 375), (1362, 262))),
    Seam("rear_door", "from_side", ((2549, 1045), (2529, 960), (2522, 780), (2514, 570),
                                    (2486, 430), (2490, 270))),
    Seam("rear_door_end", "from_side", ((3600, 1030), (3640, 930), (3643, 865), (3622, 785),
                                        (3590, 712), (3572, 645))),
    *(Seam(f"{door}_handle", "from_side", smooth=False, points=(
        (x, z), (x + 190, z), (x + 190, z + 38), (x, z + 38), (x, z)))
      for door, x, z in (("front", 2270, 841), ("rear", 3290, 848))),
    Seam("front_bumper", "from_side", ((545, 806), (640, 775), (722, 700))),
    Seam("rear_bumper", "from_side", ((4312, 746), (4180, 700), (4035, 632))),
    Seam("hood", "from_top", ((440, 826), (520, 798), (620, 800), (760, 808), (1000, 812),
                              (1180, 803), (1270, 770), (1345, 712))),
    Seam("hood_front", "from_top", ((130, 0), (135, 150), (147, 330), (158, 480), (160, 575))),
    Seam("quarter", "from_top", ((3895, 746), (3950, 712), (4045, 640), (4080, 588))),
    Seam("trunk", "from_top", ((3975, 751), (4090, 742), (4200, 727), (4350, 707), (4490, 693),
                               (4560, 696), (4615, 712))),
    Seam("trunk_lid", "from_rear", ((0, 697), (150, 697), (300, 698), (400, 704), (452, 727),
                                    (474, 790))),
    Seam("charging_door", "from_side", side="right", points=tuple(
        (4135 + 88 * cos(t), 826 + 88 * sin(t)) for t in (radians(k) for k in range(0, 361, 30)))),
)

# The aerial: its place from the top view, its height from the side view.
FIN = Fin(front=3415, rear=3590, width=50, height=55)

IONIQ6 = Car(
    name="ioniq6",
    title="Hyundai Ioniq 6 (2023), Nocturne Gray Metallic",
    length=4855,
    width=1880,
    height=1495,
    wheelbase=2950,
    front_overhang=850,
    rear_overhang=1055,
    front_track=1630,
    rear_track=1639,
    clearance=141,
    tyre=(245, 40, 20),
    body_colour="anthracite",
    lines=LINES,
    windows=WINDOWS,
    trim=TRIM,
    lamps=LAMPS,
    bars=BARS,
    lip=DUCKTAIL,
    wing=WING,
    mirror=MIRROR,
    seams=SEAMS,
    fin=FIN,
    arches=((850, 355, 415), (3800, 340, 415)),
)
