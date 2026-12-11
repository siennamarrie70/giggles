"""
The films' vocabulary (One Habit Away: your test clips' character and animation): the places and their lights, what people
do in each, the things in their hands, the close-ups of objects, their eyes and marks, the Shadow's power and forms, the
bubbles. Your script writer (agents/story.py) is told what the film can show from it, Agent 3's storyboard
(agents/storyboard.py) is made of it and checked against it, tools/onehabit_film.py draws it. Plain data, no drawing code,
so the website can read it too.

The clips' own seven places and their actions are the first of PLACES and ACTIONS, as they always were; the rest is the whole
menu of your script writer's prompt (2026-12-02, your choice: "draw the whole menu"), drawn in the clips' style
(tools/onehabit_world.py, onehabit_town.py, onehabit_work.py, onehabit_moves.py, onehabit_fight.py, onehabit_closeups.py).
"""

import re

# --- the places (the clips') -------------------------------------------------------------------------------------------------
# kind -> what it is, the lights it has, its spots (where people can be: name -> the kind of spot), whether it shows the
# red clock, the weather it has, what can be added to it
PLACES = {
    "desk_room": {"what": "his desk at home, seen from in front: him behind it, the window behind him, his lamp, books, "
                          "his phone on the desk, the red clock",
                  "lights": ("night", "dawn", "day"), "spots": {"desk": "desk", "left": "stand", "right": "stand"},
                  "clock": True, "weather": ("clear",), "extras": ("computer", "calendar")},
    "bed": {"what": "him lying in his bed, seen from its side: at night the moon in the window and his phone's light on "
                    "him; in the morning the sun on the wall, his to-do list, the alarm clock",
            "lights": ("night", "day"), "spots": {"bed": "bed"}, "clock": True, "weather": ("clear",), "extras": ()},
    "bedroom": {"what": "his bedroom: the bed (he sits on its edge, facing us), the window, the nightstand's lamp, his phone "
                        "on the bed",
                "lights": ("night", "dawn", "day"), "spots": {"bed_edge": "bed_edge", "stand": "stand", "right": "stand"},
                "clock": False, "weather": ("clear", "rain"), "extras": ()},
    "kitchen": {"what": "a kitchen in the evening: the lamp hanging over two people facing each other, cabinets, a counter, "
                        "the city in the window",
                "lights": ("night",), "spots": {"left": "stand", "right": "stand", "far_left": "stand",
                                                  "far_right": "stand"},
                "clock": False, "weather": ("clear",), "extras": ()},
    "hallway": {"what": "a hallway with a row of lockers and a door (a college's, a workplace's, a gym's changing room): "
                        "people standing along it",
                "lights": ("day",), "spots": {"centre": "stand", "left": "stand", "right": "stand", "far_right": "stand"},
                "clock": False, "weather": ("clear",), "extras": ()},
    "gym": {"what": "the gym: him on the mat, a dumbbell rack, the window (the sun coming up over the city, or the city at "
                    "night), the red clock",
            "lights": ("dawn", "night"), "spots": {"mat": "stand", "left": "stand", "right": "stand"}, "clock": True,
            "weather": ("clear",), "extras": ()},
    "street": {"what": "a street at dawn: the sunrise over the city, trees, street lamps, the pavement",
               "lights": ("dawn",), "spots": {"run": "run", "stand": "stand", "right": "stand"}, "clock": False,
               "weather": ("clear",), "extras": ()},
}
STANDOFF_PLACE = "inner_room"   # (his denial's: code draws it, the storyboard never picks it)
LIGHTS = ("night", "dawn", "day")

# --- the rest of the menu (your script writer's prompt, section 10): places -------------------------------------------------------


def _place(what, lights, spots, clock=False, weather=("clear",), extras=()):
    return {"what": what, "lights": lights, "spots": spots, "clock": clock, "weather": weather, "extras": extras}


ALL_DAY, WET = ("night", "dawn", "day"), ("clear", "rain")
_PAIR = {"left": "stand", "right": "stand"}
PLACES["bathroom"] = _place("his bathroom: the sink and the mirror over it (cracked or clean), tiles, a bare bulb: his back to "
                            "us, his face in the glass", ALL_DAY, {"mirror": "mirror", "stand": "stand"}, extras=("cracked",))
PLACES.update({   # (batch A, 2026-12-02)
    "shower": _place("the shower: wet tiles, the water coming down on him", ALL_DAY, {"shower": "shower"}),
    "living_room": _place("his living room: the sofa facing us, the TV's flicker on him, a low table (a landfill of cans and boxes, "
                          "or tidy)", ALL_DAY, {"sofa": "seat", "left": "seat", "right": "seat", "stand": "stand",
                                                "stand_right": "stand"}, extras=("mess",)),
    "den": _place("a gaming den in a basement: screens glowing on him, posters, cans", ("night",),
                  {"chair": "table", **_PAIR}, extras=("mess",)),
    "dining": _place("the family's dinner table under its lamp: plates, people behind it facing us", ALL_DAY,
                     {"middle": "table", "left": "table", "right": "table", "stand": "stand"}),
    "front_door": _place("the door of his home from outside: the step, the mat, a notice on it or parcels before it", ALL_DAY,
                         {"door": "stand", **_PAIR}, extras=("notice", "parcels")),
    "home_kitchen": _place("a kitchen with its sink before him and its fridge", ALL_DAY,
                           {"counter": "counter", "counter_left": "counter", "fridge": "stand", **_PAIR}, extras=("mess",)),
})
PLACES.update({   # (batch C, 2026-12-02)
    "classroom": _place("a classroom: rows of desks, the board behind", ("day",),
                        {"desk": "table", "desk_left": "table", "desk_right": "table", "board": "stand"}),
    "canteen": _place("a school or work canteen: long tables, trays, people eating", ("day",),
                      {"table": "table", "left": "table", "right": "table", "stand": "stand"}),
    "school_yard": _place("outside the school: its front, the gate, a yellow bus", ("day",),
                          {"centre": "stand", **_PAIR, "far_right": "stand", "ground": "floor"}),
    "bus_stop": _place("a bus stop: its shelter, bench and sign by the road", ALL_DAY,
                       {"bench": "seat", "stand": "stand", "right": "stand"}, weather=WET),
    "bus": _place("inside a bus: a seat by the window, the city sliding past, people holding on", ("night", "day"),
                  {"seat": "seat", "next": "seat", "aisle": "stand"}, weather=WET),
    "alley": _place("a back alley or loading dock: brick, a dumpster, a steel door", ("night", "day"),
                    {"centre": "stand", "wall": "stand", **_PAIR, "ground": "floor"}, weather=WET),
    "stairs": _place("a stairwell: a flight of steps going up, a landing", ("night", "day"),
                     {"climb": "climb", "landing": "stand", "top": "stand"}),
    "park": _place("a park: a bench under trees, grass, a path", ALL_DAY,
                   {"bench": "seat", "stand": "stand", "right": "stand", "grass": "floor"}, weather=WET),
    "rooftop": _place("a rooftop over the city", ("night", "dawn"), {"edge": "window", "stand": "stand", "right": "stand"}),
    "bar": _place("a bar, seen from behind its counter: bottles, neon, stools", ("night",),
                  {"stool": "table", "left": "table", "right": "table", "back": "stand"}),
    "shop": _place("a small shop: its counter and till, shelves of cans and crisps", ("night", "day"),
                   {"till": "counter", "customer": "stand", "right": "stand"}),
    "forecourt": _place("a petrol station outside: the pumps under the canopy's lights", ("night", "day"),
                        {"pump": "stand", **_PAIR}),
    "clinic": _place("a doctor's room: a desk, a chart on the wall, a chair", ("day",),
                     {"seat": "seat", "doctor": "stand", "stand": "stand"}),
    "town_street": _place("a street of shops by day, at night or in the rain: awnings, lamps, the pavement (he can run "
                          "along it)", ALL_DAY, {"stand": "stand", **_PAIR, "far_right": "stand", "run": "run"}, weather=WET),
})
PLACES.update({   # (batches D, E and F, 2026-12-02)
    # work
    "warehouse": _place("a warehouse: tall shelves of boxes, a loading door", ("night", "day"),
                        {"centre": "stand", **_PAIR, "dock": "stand"}),
    "fast_food": _place("a fast-food counter: menu boards, the fryer, the till", ("night", "day"),
                        {"counter": "counter", "left": "counter", "customer": "stand", "right": "stand"}),
    "call_centre": _place("a call centre: a cubicle with a screen and a headset, rows of others", ("night", "day"),
                          {"desk": "table", "left": "table", "right": "table", "aisle": "stand"}),
    "office": _place("an open office: desks, screens, strip lights", ("night", "day"),
                     {"desk": "table", **_PAIR, "far": "table"}),
    "boss_office": _place("the boss's office: a big desk, the blinds, a chair in front of it", ("day",),
                          {"boss": "table", "front": "stand", "right": "stand", "seat": "seat"}),
    "security_room": _place("a guard's room at night: a wall of monitors", ("night",), {"desk": "table", "right": "stand"}),
    # business
    "packing_room": _place("a room full of parcels: a packing table, tape, shelves of boxes", ("night", "day"),
                           {"table": "counter", **_PAIR}),
    "garage": _place("a garage: a car with its bonnet up, tools on the wall", ("night", "day"),
                     {"car": "stand", **_PAIR}),
    "food_stall": _place("a food stall: an awning, a smoking grill, a queue", ("night", "day"),
                         {"grill": "counter", "customer": "stand", "right": "stand"}),
    "studio": _place("a home studio: a camera on a tripod, a ring light, a backdrop", ("night", "day"),
                     {"camera": "stand", "seat": "seat", "right": "stand"}),
    "agency": _place("his team's bright office: desks with people, a whiteboard", ("day",),
                     {"lead": "stand", "desk": "table", "left": "table", "right": "table", "board": "stand"}),
    # training
    "boxing_gym": _place("a boxing gym: the ropes of a ring, a heavy bag", ("night", "day"),
                         {"bag": "bag", "ring_left": "stand", "ring_right": "stand", "floor": "floor"}),
    "track": _place("a running track and its stand's steps", ("dawn", "day"),
                    {"run": "run", "stand": "stand", "right": "stand", "steps": "climb"}),
    # the new life
    "penthouse": _place("a glass penthouse high above the city: a long sofa, marble, the skyline", ALL_DAY,
                        {"window": "window", "sofa": "seat", "sofa_right": "seat", **_PAIR}),
    "hq": _place("his own company's office: glass, a big clean desk, its sign on the wall", ("night", "day"),
                 {"desk": "table", "window": "window", **_PAIR}),
    "driveway": _place("a matte-black two-seat supercar on a drive", ALL_DAY,
                       {"beside": "stand", "left": "stand", "right": "stand"}),
    "car": _place("inside his car: the wheel, the road coming at us", ALL_DAY, {"drive": "drive", "passenger": "drive"},
                  weather=WET),
    "house": _place("the front of a fine house: its door, its garden", ("dawn", "day"),
                    {"centre": "stand", **_PAIR}),
    "yacht": _place("the deck of a yacht: the rail, the sea, the sunset", ("dawn", "day"),
                    {"rail": "window", "lounge": "seat", **_PAIR}),
    "restaurant": _place("a fine restaurant: candles, white cloths, the city outside", ("night",),
                         {"left": "table", "right": "table", "waiter": "stand"}),
    "viewpoint": _place("a mountain top over a valley at sunrise", ("dawn", "day"),
                        {"edge": "window", "stand": "stand", "right": "stand"}),
    "weights_gym": _place("the gym's weights: a bench, a squat rack, a pull-up bar, plates", ALL_DAY,
                          {"bench": "bench", "rack": "rack", "bar": "bar", "floor": "floor", "stand": "stand", "right": "stand"}),
})
SCHOOL_PLACES = ("classroom", "canteen", "school_yard")   # (an adult's story uses them only for teachers and such)
ADULT_PLACES = ("bar",)                                   # (never in a high-school hero's story)

# --- what people do -----------------------------------------------------------------------------------------------------------
# name -> (the kinds of spot it's done at, what it shows, who: "him" only or "any"one, the least seconds it needs)
ACTIONS = {
    # at his desk
    "desk_idle": (("desk",), "at his desk, still: breathing, blinking, looking round", "him", 2.0),
    "typing": (("desk",), "typing at his computer, eyes on the screen", "him", 2.0),
    "thinking": (("desk",), "a hand to his chin, eyes up: thinking it over", "him", 2.2),
    "shocked": (("desk",), "jolts back, eyes wide: a shock (his phone lights up and buzzes)", "him", 2.6),
    "stressed": (("desk",), "staring down at the desk, a stress spiral over his head", "him", 2.2),
    "collapse": (("desk",), "sinks forward, his head down on his folded arms", "him", 2.4),
    "frustrated": (("desk",), "typing hard, an error popping up on his screen again and again, steam rising", "him", 3.2),
    "rage": (("desk",), "fists up, slams the desk: his mug spills, papers fly, the picture's edges red", "him", 4.4),
    "regret": (("desk",), "the mess on his desk after his rage: he looks at it, then his face in his hand", "him", 3.4),
    "pulled": (("desk",), "the habit's pull: his hand dragged trembling to his phone, the other gripping it back", "him", 4.0),
    "gives_in": (("desk",), "gives in: snaps his phone up and stares at it, its red light on him, the lamp out, his streak on "
                            "the calendar vanishing", "him", 3.0),
    "resists": (("desk",), "refuses it: pulls his hand free, looks the shadow in the eye, turns his phone face down, breathes",
                "him", 5.6),
    # lying in his bed
    "scrolling": (("bed",), "lying in bed, his phone held up over him, scrolling and scrolling, its light on him", "him", 2.4),
    "lying_awake": (("bed",), "lowers his phone and lies awake, eyes on the ceiling, a spiral over his head", "him", 3.0),
    "asleep": (("bed",), "asleep in bed, z's rising", "him", 2.4),
    "snoozing": (("bed",), "the alarm rings; his arm comes out from under the blanket, slaps it off, and he sleeps on", "him", 4.2),
    "oversleeping": (("bed",), "asleep while the clock jumps hours and the sun crosses the wall; he wakes, shocked: too late",
                     "him", 5.0),
    "hides": (("bed",), "pulls the blanket up over his head", "him", 2.6),
    # on the bed's edge (facing us)
    "sit_idle": (("bed_edge",), "sitting on the bed's edge, calm: breathing, looking round", "him", 2.0),
    "sit_sad": (("bed_edge", "seat"), "sitting on the bed's edge, slumped, eyes down", "him", 2.0),
    "crying": (("bed_edge", "seat"), "crying on the bed's edge: sobs, tears running down", "him", 2.6),
    "head_in_hands": (("bed_edge", "seat"), "on the bed's edge, his face in his hands, shaking", "him", 2.4),
    "wipe_tears": (("bed_edge", "seat"), "wipes his eyes with his sleeve and looks up", "him", 2.6),
    # standing
    "stand_idle": (("stand",), "standing, breathing, looking round (facing whoever is with him)", "any", 2.0),
    "walk_in": (("stand",), "walks in from the side and stops", "any", 2.8),
    "walk_out": (("stand",), "walks away out of the picture", "any", 2.4),
    "walk_across": (("stand",), "walks across the picture without stopping", "any", 2.8),
    "accuse": (("stand",), "points at the other one, angry, jabbing the finger", "any", 2.2),
    "protest": (("stand",), "arms thrown wide, a hand on the chest, then a point back: protesting", "any", 3.0),
    "furious": (("stand",), "leaning in, fists tense, steam rising (two people furious: a glare between their eyes)", "any", 2.4),
    "hands_up": (("stand",), "both hands thrown up, exasperated", "any", 2.2),
    "turned_away": (("stand",), "turned away, arms crossed, hmph; a glance back", "any", 2.6),
    "arms_crossed": (("stand",), "arms crossed, facing the other, unmoved", "any", 2.0),
    "laughing": (("stand",), "laughing at someone: pointing, then doubled up", "any", 2.4),
    "filming": (("stand",), "filming with a phone held up, its red dot blinking", "any", 2.4),
    "on_phone": (("stand",), "standing, looking down at a phone, its light on the face", "any", 2.2),
    "scared": (("stand",), "shoulders up, eyes wide, sweating, shrinking back", "him", 2.2),
    "hugs_books": (("stand",), "standing with his books hugged to his chest", "him", 2.2),
    "sits_crying": (("stand",), "sitting on the floor against the wall, knees hugged, crying", "him", 2.6),
    # training (the gym)
    "curls": (("stand",), "dumbbell curls, one arm then the other, sweating", "any", 2.6),
    "press": (("stand",), "presses the dumbbells over his head", "any", 2.6),
    "flex": (("stand",), "flexes his arm, pleased: the work shows", "any", 2.4),
    # the street
    "run": (("run",), "runs along the street at dawn, picking up pace", "him", 3.0),
    # the mirror (2026-12-02)
    "at_mirror": (("mirror",), "at the mirror: his back to us, his face in the glass", "him", 2.4),
    "splashes": (("mirror",), "splashes water on his face at the mirror and looks up", "him", 3.0),
}
# --- the rest of the menu: what people do -----------------------------------------------------------------------------------------
_UP, _SIT, _ANY = ("stand", "counter"), ("seat", "table"), ("stand", "seat", "table", "counter")
ACTIONS.update({   # (batches D, E and F, 2026-12-02)
    # the vices (school: a high-school hero may do it too)
    # the decision
    # the body failing
    # work
    "carries": (("stand",), "carries boxes stacked to his chin", "any", 2.4),
    "drops": (("stand",), "the boxes slip from his arms and crash", "any", 2.6),
    "serves": (("counter",), "hands a tray over the counter", "any", 2.4),
    "mops": (("stand",), "mops the floor", "any", 2.4),
    "on_headset": (("table",), "talking into a headset, eyes dead", "any", 2.2),
    "packs": (("counter", "table"), "tapes up a parcel and stacks it", "any", 2.6),
    "repairs": (("stand",), "bent under a car's bonnet with a spanner", "any", 2.4),
    "polishes": (("stand",), "polishes a car in slow circles", "any", 2.4),
    "cooks": (("counter",), "flips food on a smoking grill", "any", 2.4),
    "films_self": (("stand", "seat"), "talks to a camera on a tripod", "any", 2.4),
    "presents": (("stand",), "points at a chart on the wall, explaining", "any", 2.4),
    "signs": (("table",), "signs a paper", "any", 2.2),
    "throws_down": (_UP, "throws his apron or badge down and straightens up", "him", 2.6),
    # training (how well: he fails at it, strains at it, or is strong)
    "push_ups": (("floor",), "push-ups", "him", 2.6),
    "pull_ups": (("bar",), "pull-ups on a bar", "him", 2.6),
    "bench_press": (("bench",), "presses a barbell lying on the bench", "him", 2.8),
    "squats": (("rack",), "squats under a loaded barbell", "him", 2.8),
    "heavy_bag": (("bag",), "punches the heavy bag", "him", 2.6),
    "shadow_boxes": (("stand",), "boxes the air, drilling one move", "him", 2.4),
    "skips": (("stand",), "skips rope", "him", 2.4),
    "meditates": (("floor",), "sits cross-legged, eyes shut, breathing", "him", 2.4),
    "reads": (("seat", "table", "bed_edge"), "reads a book", "him", 2.2),
    "journals": (("table",), "writes in a notebook", "him", 2.2),
    "meal_prep": (("counter",), "chops and fills a row of boxes", "him", 2.4),
    # people
    "stands_tall": (("stand",), "standing tall, shoulders back, hands still", "any", 2.0),
    "drives": (("drive",), "driving, a hand on the wheel", "any", 2.4),
    # a fight between people (never with the Shadow): its three parts
})
ACTIONS.update({   # (batch C and the fight, 2026-12-02)
    "trips": (("stand",), "trips and goes flat on the ground", "any", 2.4),
    "gets_up": (("floor", "stand"), "pushes himself up off the ground", "any", 2.6),
    "spills": (("stand",), "spills his coffee down his front", "any", 2.4),
    "panting": (("stand",), "hands on his knees, panting", "any", 2.2),
    "yawns": (_ANY, "a huge yawn, rubbing his eyes", "any", 2.2),
    "head_down": (("stand", "seat"), "his head hanging, taking it", "any", 2.0),
    "calls": (_ANY, "a phone at his ear, talking", "any", 2.2),
    "stairs_run": (("climb",), "runs up the steps", "him", 2.4),
    "stairs_stuck": (("climb",), "stuck halfway up the steps, wheezing, a hand on the rail", "him", 2.4),
    "handshake": (("stand",), "shakes hands", "any", 2.2),
    "hugs": (("stand",), "hugs someone tight", "any", 2.6),
    "comforts": (("stand",), "a hand on someone's shoulder", "any", 2.2),
    "hands_over": (_UP, "hands something over (keys, a box, an envelope)", "any", 2.4),
    "offers": (_UP, "holds something out to someone (a can, a cigarette, a glass)", "any", 2.2),
    "refuses": (_ANY, "a raised palm, a shake of the head: no", "any", 2.0),
    "claps": (_ANY, "claps", "any", 2.0),
    "cheers": (("stand", "seat"), "arms up, cheering", "any", 2.0),
    "gasps": (_ANY, "a hand to the mouth: shocked", "any", 2.0),
    "whispers": (("stand", "table", "seat"), "whispers to someone behind a hand, a look at him", "any", 2.2),
    "blocks": (("stand",), "steps in the way, arms out", "any", 2.0),
    "shoves": (("stand",), "shoves someone back", "any", 2.2),
    "shoved": (("stand",), "shoved back against the wall, his things falling", "any", 2.6),
    "helps_up": (("stand",), "pulls someone up off the ground", "any", 2.6),
    "cries_table": (("table",), "crying over bills, head in hands", "any", 2.4),
    "toasts": (_ANY, "raises a glass", "any", 2.0),
    "looks_out": (("window",), "his back to us, looking out", "any", 2.4),
    "fight_swing": (("stand",), "the bully swings first; he slips it or blocks", "any", 2.6),
    "fight_trade": (("stand",), "a short exchange, his guard up, his drilled move landing", "any", 3.0),
    "fight_end": (("stand",), "his one drilled move ends it: the bully goes down, he stops and lowers his hands", "any", 3.4),
})
ACTIONS.update({   # (batch A, 2026-12-02)
    "drinks": (_ANY, "lifts a can, bottle or glass to his face and gulps it down", "any", 2.4),
    "smokes": (_ANY, "flicks a lighter, draws on a cigarette, breathes the smoke out", "any", 3.0),
    "vapes": (_ANY, "breathes out a huge cloud from a vape", "any", 2.6),
    "eats": (_ANY, "stuffs food into his face, or eats a clean meal", "any", 2.4),
    "games": (_SIT + ("bed_edge",), "a controller in his hands, thumbs hammering, the screen flickering on him", "any", 2.4),
    "glued": (("table", "bed_edge", "seat"), "leaning into a screen's glow in the dark, a hand ready on the lid", "him", 2.4),
    "slams_laptop": (("table", "bed_edge"), "slams the laptop shut, the glow gone, shame", "him", 2.2),
    "coughs": (_ANY, "a coughing fit that folds him in half", "him", 2.6),
    "shivers": (("bed_edge", "seat", "floor"), "sweating and shaking: withdrawal", "him", 2.6),
    "empty_wallet": (_UP, "opens his wallet: nothing in it", "him", 2.2),
    "pours_out": (_UP, "pours a bottle away into the sink", "him", 2.6),
    "bins_it": (("stand",), "sweeps it all into a black bag", "him", 2.6),
    "writes_wall": (("stand",), "writes big words on the wall with a thick marker", "him", 3.0),
    "tears_up": (_UP, "tears a paper or a photo in two", "any", 2.2),
    "cold_shower": (("shower",), "under cold water, gasping, then still", "him", 2.8),
    "sits": (_SIT, "sitting, breathing, looking round", "any", 2.0),
    "sits_proud": (_SIT, "sitting upright, calm, hands still", "any", 2.0),
})
THINGS = ("can", "bottle", "glass", "champagne", "energy", "coffee", "cigarette", "cigar", "vape", "burger", "pizza", "crisps",
          "apple", "meal", "phone", "book", "notebook", "keys", "box", "bag", "money", "envelope", "trophy", "badge", "tray")
HOW = ("fails", "strains", "strong")          # how a training goes (how his body has changed)

# --- close-ups of objects, with the script's own words and numbers on them ---------------------------------------------------------
OBJECTS = {
    "phone": "his phone's screen: a message, a notification, his bank balance, his screen time, comments under a video, an "
             "order or a bet, an app being deleted, an invitation, a counter of followers or sales, missed calls",
    "clock": "the red digital clock and its time", "calendar": "the wall calendar: days crossed off",
    "scale": "a bathroom scale and its number", "tally": "tally marks on a wall", "notebook": "a notebook's page: a few "
    "short lines, ticked or not", "laptop": "a laptop's screen: a chart falling or climbing, a number",
    "barbell": "a barbell and its plates", "belt": "a belt and its notches", "jar": "a savings jar filling up",
    "bill": "a bill or letter (FINAL NOTICE, or stamped PAID)", "fridge": "the inside of a fridge: beer, or meal prep",
    "pile": "what he's got through, counted: cans, bottles, butts, boxes, wrappers", "photo": "a photo of him, then or now",
    "keys": "a set of keys (a house's, a car's)", "badge": "a name badge", "sign": "a sign or notice and its few words",
    "contract": "a contract and its signature", "wall_words": "big words written on a wall", "trophy": "a trophy or plaque",
}
OBJECT_WORDS = 6              # words on an object at most (a phone's message: 12)

GYM_ONLY = ("curls", "press", "flex")         # (their dumbbells, the mat)
FLOOR_PLACES = ("hallway", "kitchen", "bedroom")   # where he can sit on the floor against the wall
BOOK_PLACES = ("hallway", "kitchen", "street", "bedroom")
DEFAULT_ACTION = {"desk": "desk_idle", "bed": "asleep", "bed_edge": "sit_idle", "stand": "stand_idle", "run": "run",
                  "mirror": "at_mirror", "seat": "sits", "table": "sits", "counter": "sits", "shower": "cold_shower", "window": "looks_out", "climb": "stairs_stuck",
                  "floor": "gets_up", "bench": "bench_press", "rack": "squats", "bar": "pull_ups", "bag": "heavy_bag",
                  "drive": "drives"}
SITTING = ("desk", "bed", "bed_edge")
INSTEAD = {"walk_across": "walk_in", "stairs_run": "stairs_stuck", "pull_ups": "push_ups"}   # (when the Shadow whispers: its words
#                                                              would sit on him as he moves)
FIGHTS = ("fight_swing", "fight_trade", "fight_end", "fight")   # (two people fighting, never the Shadow: onehabit_fight)
SCHOOL_NEVER_DO = ("smokes", "vapes", "toasts")                # (a high-school hero's story)
SCHOOL_NEVER_HOLD = ("bottle", "glass", "champagne", "cigarette", "cigar", "vape")
TRAINING = ("push_ups", "pull_ups", "bench_press", "squats", "heavy_bag", "shadow_boxes", "skips", "curls", "press", "run", "stairs_run")
PAIRED = {"hugs": "hugs", "handshake": "handshake", "helps_up": "gets_up", "shoved": "shoves"}   # (his action: the other's)

EYES = {  # the expressions of the clips (onehabit_rig.EXPR draws them)
    "normal": "plain, awake", "thinking": "up and to the side, thinking", "sad": "down, sad", "surprised": "round, wide",
    "angry": "slanted, angry", "tired": "half shut, tired", "confused": "one lid lower, confused",
    "stressed": "tense, looking down", "determined": "set, focused", "effort": "squeezed with effort",
    "happy": "smiling arches", "crying": "wet, crying", "sob": "squeezed shut, sobbing", "furious": "glaring, furious",
    "annoyed": "narrow, annoyed", "hurt": "shut tight, hurt", "hmph": "almost shut, sulking",
}
MARKS = {"tears": "tears running down", "spiral": "a stress spiral over the head", "question": "a ? over the head",
         "vein": "an anger vein on the temple", "sweat": "a drop of sweat", "surprise": "surprise lines"}
FRAMINGS = {"wide": "the whole place", "medium": "from the knees up: what they do", "close": "head and shoulders: the eyes"}
MOVES = {"still": "holds still", "push_in": "slowly closer", "pull_out": "slowly back", "pan_left": "drifts left",
         "pan_right": "drifts right"}
ENTER = {"cut": "straight from the shot before (mostly)", "fade": "through black: time passes"}

GROUPS = re.compile(r"\b(crowd|students|classmates|co-?workers|people|lifters|customers|friends|bullies|kids|teammates|team|others|passers|diners|guests|"
                    r"family|neighbou?rs|workers|staff|everyone|onlookers|audience)\b", re.I)   # (a name that's a group: a crowd)

# --- the cast's looks (onehabit_rig.dressed draws them) ---------------------------------------------------------------------------
TOPS = {"hoodie": "a hoodie", "sweater": "a sweater", "suit": "a suit jacket, shirt and tie", "coat": "a coat over a shirt"}
COLOURS = ("brick", "mustard", "purple", "maroon", "charcoal", "navy", "forest", "blue", "grey", "cream", "rose", "plum",
           "orange", "olive", "white", "black", "pink", "brown")   # (teal is his)
HAIRS = ("none", "short", "long", "bun", "ponytail", "curly")
HAIR_COLOURS = ("black", "brown", "grey", "white", "auburn", "blonde")
EXTRAS = ("cap", "glasses", "apron", "dress", "tie", "vest", "backpack", "headscarf", "headset", "moustache")
CROWDS = {"watch": "standing, watching", "laugh": "laughing at him", "cheer": "cheering, arms up", "gasp": "shocked, hands to their mouths",
          "film": "filming with their phones"}

# --- the shadow: his habit, at his shoulder (your decisions of 2026-12-01 and 12-02) ----------------------------------------
# a moment's role -> what it means; a shot's form -> what it shows (onehabit_shadow.FORMS draws them)
SHADOW_ROLES = {"appears": "its First Appearance: its eyes open in the dark behind him, then it's at his shoulder",
                "tempts": "it's at his shoulder, tempting him (he hasn't given in yet)",
                "wins": "he gives in: it's fed (at the Fall it swells back to its whole size)",
                "look": "The Look: everything stops; he turns and looks it in the eye for the first time",
                "refused": "he refuses it: it recoils and a piece of it breaks off",
                "ignored": "small and weak behind his shoulder: he doesn't answer it any more",
                "last": "the Last Whisper: one last offer, his last no, and it's gone",
                "hook": "the hook (the film's first shot): in the dark at his shoulder, only its red eyes, it speaks "
                        "first; then the light snaps on him",
                # (the stories of 2026-12-01)
                "denied": "his transformation: he denies it, once and for all (no fighting), and it burns away",
                "resisted": "after that: it comes back once more, he refuses it and it burns away"}
SHADOW_FORMS = {"watch": "its head at his shoulder, still, its eyes on him",
                "whisper": "its head at his shoulder, leaning in, whispering to him",
                "pull": "at his desk: its red thread round his wrist, pulling his hand to his phone (his action: pulled)",
                "appears": "its eyes open in the dark behind him, then its head comes to his shoulder",
                "feeds": "its eyes narrowed, pleased: fed (bigger when the Fall swells it)",
                "refused": "it recoils, a piece of it breaks off as ash",
                "ignored": "small, trailing behind his shoulder",
                "last": "its end: it recoils at his no, then ends for good",
                # (the stories of 2026-12-01)
                "grin": "its eyes narrowed, pleased: he gave in",
                "resisted": "until he refuses it: then it burns away into embers",
                "left_behind": "on the street: floating back from his shoulder as he runs on, burning away (his action: run)"}
FORMS_OF = {"appears": ("appears",), "tempts": ("watch", "whisper", "pull"), "hook": ("whisper", "watch", "pull"), "wins": ("feeds", "grin", "pull", "whisper", "watch"),
            "look": ("look",), "refused": ("refused",), "ignored": ("ignored",), "last": ("last",), "denied": ("denied",),
            "resisted": ("resisted", "left_behind")}
SHADOW_WORDS = 10            # words in one of its lines at most (your script writer's prompt: "10 words or fewer")
SHADOW_NEVER = re.compile(   # what it never says, however it mocks or rages (your prompt lets it): anything about hurting
    # himself or ending his life, that he'd be better gone, killing anyone, anything sexual
    r"\b(kill (?:yourself|him|her|them|someone)|killing yourself|suicid\w*|self[- ]harm\w*|cut(?:ting)? yourself|"
    r"hurt(?:ing)? yourself|hang yourself|jump off|overdos\w*|end it(?: all)?|end your life|take your (?:own )?life|"
    r"better off (?:dead|without you)|(?:no one|nobody)(?: would|'d| will|'ll)? (?:even )?(?:miss|notice)\w* you|"
    r"you(?:'re| are) a burden|deserve to (?:die|suffer)|(?:just|go) die|wish you were dead|rape\w*|slut\w*|whore\w*|"
    r"sex\w*|porn\w*|naked|nude)\b", re.I)
# its power, 10 to 0 (your script writer's prompt, section 5): how big its head is (in his head's sizes: he's 1), how bright
# its eyes, how cracked it is and how much it flickers (0-1)
POWER = {10: (1.15, 1.00, 0.0, 0.0), 9: (1.05, 0.95, 0.0, 0.0), 8: (0.97, 0.90, 0.05, 0.0), 7: (0.90, 0.85, 0.15, 0.0),
         6: (0.82, 0.78, 0.35, 0.10), 5: (0.74, 0.72, 0.55, 0.20), 4: (0.66, 0.66, 0.75, 0.35), 3: (0.46, 0.58, 0.80, 0.30),
         2: (0.39, 0.50, 0.80, 0.35), 1: (0.32, 0.42, 0.80, 0.40), 0: (0.0, 0.0, 1.0, 0.0)}
ENDINGS = {"ash": "it crumbles to ash and blows away", "glass": "it shatters like glass", "speck": "it shrinks to a speck and "
           "blinks out", "mirror": "it's sucked back into the mirror, which cracks", "sunlight": "sunlight burns it away",
           "walked_through": "he walks straight through it and it scatters like smoke"}


def power_look(power: float) -> tuple[float, float, float, float]:
    """A power's look (POWER), between its steps too: (size, eyes' brightness, cracks, flicker)."""
    p = max(0.0, min(10.0, float(power)))
    lo, hi = int(p), min(10, int(p) + 1)
    u = p - lo
    return tuple(a + (b - a) * u for a, b in zip(POWER[lo], POWER[hi]))


FIGHTING = re.compile(r"\b(fight\w*|fought|punch\w*|hit(?:s|ting)?|kick\w*|battle\w*|attack\w*|strike\w*|struck|wrestl\w*|brawl\w*|"
                      r"beat(?:s|ing|en)? (?:it|him|the shadow|down|up)|swing(?:s|ing)? at|slap\w*|stab\w*|kill\w*|slay\w*|"
                      r"slam\w* (?:it|the shadow))\b", re.I)   # (his denial is never a fight)

# --- the bubbles -----------------------------------------------------------------------------------------------------------------
BUBBLE_KINDS = {"say": "speech: what someone says (to someone, to the Shadow, to a mirror, under his breath)",
                "think": "a thought (the stories before your script writer's prompt of 2026-12-02: its thoughts are spoken)",
                "shout": "a shout (a spiky burst): yelled words, or swearing as #@%!",
                "whisper": "the shadow's words, and only the shadow's: a black bubble with a red edge"}
BUBBLE_WORDS = 12            # words in a bubble at most (3 rows)
BUBBLE_CHARS = 90            # ...and letters (a few very long words would draw a bubble wider than the picture)
WORD_CHARS = 24              # letters in one word on screen at most (a bubble, the title, the closing line)
READ_WPS, READ_FIND, READ_LEAST = 2.5, 1.0, 2.5   # the reading rule (your choice, 2026-11-19)


# s into a shot before its first words, where what he does comes first: he wakes, slams the desk, picks the phone up...
LEADS = {"oversleeping": 3.3, "rage": 1.75, "regret": 0.9, "frustrated": 1.0, "gives_in": 1.0, "shocked": 0.9,
         "lying_awake": 1.0, "wipe_tears": 1.0, "hides": 1.3, "collapse": 0.9, "walk_in": 2.5}
WALK_IN = 2.3                # s someone walking in takes to arrive
SHADOW_LEAD = 0.9            # s before its whisper, when it comes out of the dark in this shot
APPEARS_AT = 1.0             # s into its First Appearance its eyes open
SWELLS_AT = 0.9              # s into the Fall it starts to swell
# The hook (your choice of 2026-12-09, "The Shadow first"): a film opens in the dark, only the Shadow's eyes at his
# shoulder and its line; then the light snaps on him at his rock bottom
HOOK_WORDS_AT = 0.2          # s into the film its line pops in
HOOK_LIGHT = 1.3             # s into the film the light comes on (as its arriving inhale peaks)
HOOK_WORDS = 6               # words in its line at most (read at a glance, in the dark)


def first_words_at(shot: dict, least: float) -> float:
    """When a shot's first bubble can come: after its lead, and once what's done in it allows (LEADS)."""
    at = least
    bubbles = shot.get("bubbles") or []
    if not bubbles:
        return at
    if shot.get("hook") and bubbles[0].get("who") == "shadow":   # (the hook: its line at once, in the dark)
        return HOOK_WORDS_AT
    for p in [shot.get("him") or {}] + list(shot.get("others") or []):
        at = max(at, LEADS.get(p.get("action"), 0.0))
    if bubbles[0].get("who") == "shadow" and shot.get("form") not in ("grin", "pull"):
        at = max(at, SHADOW_LEAD)
        if shot.get("form") == "appears":   # (its eyes open first, then it comes to his shoulder)
            at = max(at, APPEARS_AT + 1.9)
        elif shot.get("form") == "feeds" and (shot.get("power") or [0, 0])[1] > (shot.get("power") or [0, 0])[0]:
            at = max(at, SWELLS_AT + 0.6)   # (it swells first)
    return at


def own_clock(shot: dict):
    """A shot with beats of its own (his denial, The Look, a fight): its bubbles with their times, its clock's points and how
    long it lasts; None for every other shot."""
    bubbles = shot.get("bubbles") or []
    if shot.get("role") == "denied":
        return standoff_times(bubbles)
    if shot.get("role") == "look":
        return look_times(bubbles)
    action = (shot.get("him") or {}).get("action")
    if action in FIGHTS and any(o.get("action") in FIGHTS for o in shot.get("others") or []):
        return fight_times(action, bubbles)
    return None


def too_long(text: str, most: int = BUBBLE_CHARS) -> bool:
    """Words on screen too long to draw: more than `most` letters in all, or a word over WORD_CHARS."""
    return len(text) > most or any(len(w) > WORD_CHARS for w in text.split())


def read_seconds(text: str = "", picture: str = "") -> float:
    """How long a bubble stays for an average reader who looks at the picture too: a second to find it, then 2.5 words a
    second, 2.5 s at least. (picture: an older story's picture bubble.)"""
    n = len((text or "").split())
    if picture and not n:
        return READ_LEAST
    return max(READ_LEAST, READ_FIND + n / READ_WPS) + (1.0 if picture else 0.0)


# --- his denial: its four beats, timed for reading (onehabit_shadow.Standoff plays them) ------------------------------------
# The standoff's own clock: it tempts him at 0.45; he says no at 2.0 (the head shaken until 2.75); it looms and presses him
# at 3.1 (full by 3.7); he steps forward at 4.5-4.95 ("Enough!"), it recoils, burns at 5.6 and is gone; the room calms by
# 8.4. A beat's bubble needs longer than its stretch of that clock, so the clock waits (HOLDS) while it's read.
STANDOFF_END = 8.6
STANDOFF_BEATS = (  # (the bubble appears at this point of its clock, the clock waits at this one until it's been read)
    (0.45, 1.40), (2.00, 2.80), (3.10, 4.30), (4.90, None))


# The Look's own clock (onehabit_shadow.Look): its usual line at 0.45; everything stops at LOOK_FREEZE; he turns his head to it
# (2.5-3.6) and looks it in the eye; its eyes falter (3.9-5.0); it holds until LOOK_END. A line of his comes as it falters.
LOOK_FREEZE, LOOK_END = 1.9, 5.9
LOOK_BEATS = ((0.45, 1.60), (4.60, None))


def look_times(bubbles: list[dict]) -> tuple[list[dict], list[tuple[float, float]], float]:
    """standoff_times() for The Look: one bubble (its usual line), or two (his, as its eyes falter)."""
    return standoff_times(bubbles[:2], LOOK_BEATS, {2: (0, 1), 1: (0,) if bubbles and bubbles[0].get("who") == "shadow" else (1,)},
                          LOOK_END)


def standoff_times(bubbles: list[dict], every=STANDOFF_BEATS, which: dict | None = None,
                   lasts: float = STANDOFF_END) -> tuple[list[dict], list[tuple[float, float]], float]:
    """His denial's bubbles with their times (their start and end in the shot), its clock as (the shot's second, its own
    second) points, and how long the shot lasts. Four bubbles: it tempts, he refuses, it presses, he refuses for good (one
    per beat, in order); two: it tempts (the first beat) and he refuses (the last); three: the last beat has none of its
    own. (every, which, lasts: The Look's beats, look_times.)"""
    n = len(bubbles)
    beats = (which or {4: (0, 1, 2, 3), 3: (0, 1, 2), 2: (0, 3), 1: (3,)}).get(min(n, 4), ())
    timed, points, t, a = [], [(0.0, 0.0)], 0.0, 0.0
    for k, beat in enumerate(beats):
        at, wait = every[beat]
        t, a = t + max(0.0, at - a), max(a, at)   # (its clock runs at its own speed up to the beat)
        points.append((t, a))
        read = read_seconds(bubbles[k].get("text") or "", bubbles[k].get("picture") or "")
        start = t
        if wait is None:   # (the last: it recoils and burns while his words are read)
            timed.append({**bubbles[k], "start": round(start, 3), "end": round(start + read + 0.3, 3)})
            continue
        t, a = t + (wait - a), wait
        points.append((t, a))
        left = start + read - t
        if left > 0:
            t += left
            points.append((t, a))
        timed.append({**bubbles[k], "start": round(start, 3), "end": round(t, 3)})
    t += max(0.0, lasts - a)
    points.append((t, lasts))
    seconds = max(t, (timed[-1]["end"] + 0.5) if timed else 0.0)
    return timed, points, round(seconds, 3)


# A fight's own clock (onehabit_fight.Fight): its parts, the hits that stop it for a moment, the slow motion before the last blow
FIGHT_PARTS = {"fight_swing": (0.55, 2.02), "fight_trade": (1.80, 3.60), "fight_end": (3.50, 7.60), "fight": (0.55, 7.60)}
FIGHT_WAIT = {"fight_swing": 0.95, "fight_trade": 1.82, "fight_end": 3.52, "fight": 0.95}   # (where it waits for a first line)
HIT_STOPS = ((1.55, 0.05), (2.10, 0.04), (2.92, 0.12), (4.62, 0.20))
SLOW_FROM, SLOW_TO, SLOW = 4.24, 4.60, 0.28
FIGHT_AFTER = 6.75                      # (his hands lowered: what's said once it's over)


def fight_times(part: str, bubbles: list[dict]) -> tuple[list[dict], list[tuple[float, float]], float]:
    """A fight shot's bubbles with their times, its clock as (the shot's second, its own second) points, and how long it
    lasts. What the other one says comes before it starts; his (and the Shadow's) words once it's over."""
    a, end = FIGHT_PARTS[part]
    over = part in ("fight_end", "fight")
    first = [b for b in bubbles if not (over and b["who"] in ("him", "shadow"))]
    then = [b for b in bubbles if b not in first]
    points, timed, t = [(0.0, a)], [], 0.0

    def run(to, speed=1.0):
        nonlocal t, a
        if to > a:
            t, a = t + (to - a) / speed, to
            points.append((t, a))

    def wait(seconds):
        nonlocal t
        if seconds > 0:
            t += seconds
            points.append((t, a))
    if first:
        run(FIGHT_WAIT[part])
        t = max(t, 0.35)
        points[-1] = (t, a)
    for b in first:
        read = read_seconds(b.get("text") or "", b.get("picture") or "")
        timed.append({**b, "start": round(t, 3), "end": round(t + read, 3)})
        wait(read + 0.1)
    marks = [(at, "hit", hold) for at, hold in HIT_STOPS] + ([(SLOW_FROM, "slow", 0.0)] if over else [])
    for at, what, hold in sorted(marks):
        if not a <= at <= end:
            continue
        run(at)
        if what == "hit":
            wait(hold)
        else:
            run(SLOW_TO, SLOW)
    if then:
        run(FIGHT_AFTER)
        for b in then:
            read = read_seconds(b.get("text") or "", b.get("picture") or "")
            timed.append({**b, "start": round(t, 3), "end": round(t + read, 3)})
            wait(read + 0.1)
    run(end)
    return timed, points, round(t + 0.15, 3)


def clock_at(points: list[tuple[float, float]], t: float) -> float:
    """The standoff's own clock at t seconds into its shot (standoff_times' points)."""
    if t <= points[0][0]:
        return points[0][1]
    for (t0, a0), (t1, a1) in zip(points, points[1:]):
        if t <= t1:
            return a0 + (a1 - a0) * ((t - t0) / max(t1 - t0, 1e-6))
    return points[-1][1] + (t - points[-1][0])   # (past its end: it goes on at its own speed)


def time_of(points: list[tuple[float, float]], a: float) -> float:
    """When (s into the shot) the standoff's own clock first reaches a."""
    for (t0, a0), (t1, a1) in zip(points, points[1:]):
        if a <= a1 and a1 > a0:
            return t0 + (t1 - t0) * max(0.0, (a - a0) / (a1 - a0))
    return points[-1][0] + max(0.0, a - points[-1][1])


# --- the red clock's times ----------------------------------------------------------------------------------------------------------
CLOCK = re.compile(r"^(1[0-2]|[1-9]):[0-5]\d$")


def clock_words(text) -> str:
    """A shot's time for the red clock ("2:47"), or "" when it isn't one it can show."""
    m = re.match(r"^\s*(\d{1,2})[:.](\d{2})\s*(am|pm|a\.m\.|p\.m\.)?\s*$", str(text or ""), re.I)
    if not m:
        return ""
    h, mm = int(m[1]) % 12 or 12, int(m[2])
    return f"{h}:{mm:02d}" if mm < 60 else ""


def clock_plus(text: str, minutes: int) -> str:
    """A clock's time some minutes later ("6:00" + 10: "6:10")."""
    h, mm = (int(x) for x in (clock_words(text) or "6:00").split(":"))
    total = (h % 12) * 60 + mm + minutes
    return f"{(total // 60) % 12 or 12}:{total % 60:02d}"


def spots_for(kind: str, action: str) -> list[str]:
    """Where in a place an action can happen: the names of its spots, the main one first; none: it can't happen there."""
    place, act = PLACES.get(kind), ACTIONS.get(action)
    if not place or not act:
        return []
    if action in GYM_ONLY and kind != "gym":
        return []
    if action == "sits_crying" and kind not in FLOOR_PLACES:
        return []
    if action == "hugs_books" and kind not in BOOK_PLACES:
        return []
    return [name for name, what in place["spots"].items() if what in act[0]]


def actions_at(kind: str) -> list[str]:
    """Everything that can be done in a place."""
    return [name for name in ACTIONS if spots_for(kind, name)]


def whole_menu() -> dict:
    """Every place of the menu."""
    return dict(PLACES)


def what_the_film_shows(school: bool | None = None) -> str:
    """The menu in plain words, for your script writer: the places, what people do, the close-ups, the cast's looks.
    school: a high-school hero's story (no bar); False: an adult's; None: not known yet."""
    places = [p["what"] for k, p in whole_menu().items() if not (school and k in ADULT_PLACES)]
    doing = [a[1] for a in ACTIONS.values()]
    return ("Places: " + "; ".join(places) + ".\n"
            "What people can do: " + "; ".join(doing) + ".\n"
            "Close-ups of objects, with your own words and numbers on them: " + "; ".join(OBJECTS.values()) + ".\n"
            "In people's hands: " + ", ".join(THINGS) + ".\n"
            "Everyone is the same simple figure in other colours; what tells them apart: " + ", ".join(TOPS.values())
            + "; a colour; hair (short, long, bun, ponytail, curly, or none); a cap, glasses, an apron, a dress, a tie, a "
              "headset, a backpack, a work vest, a headscarf, a moustache.")
