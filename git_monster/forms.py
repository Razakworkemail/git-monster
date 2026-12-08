"""The evolution tree, and the STYLE of each branch.

    egg ─┬─ Glintling ─┬─ Halo Striker ─┬─ Solar Sovereign
         │  (radiant)  │                └─ Dawn Empress
         │             └─ Wildhorn ─────┬─ Alpha Titan
         │                              └─ Thornlord
         ├─ Fangling ──┬─ Ash Reaver ───┬─ Inferno Warlord
         │  (wild)     │                └─ Ember Dancer
         │             └─ Tide Stalker ─┬─ Tidal Sovereign
         │                              └─ Mire Wyrm
         └─ Gloamling ─┬─ Razor Wraith ─┬─ Razor Overlord
            (shadow)   │                └─ Starspike Oracle
                       └─ Dusk Wraith ──┬─ Nightveil Queen
                                        └─ Gloom Colossus

A form is NOT a fixed drawing any more. It is an "archetype": a style that
the seeded monster is dressed in.
  arch   radiant | wild | shadow | aquatic  -> which aura / energy effect it gets
  sleek  0..1  slender, graceful proportions, flowing lines, half-lidded eyes
  spiky  0..1  more and longer spikes, horns, blades
  bulk   ~1    body width / heft (>1.2 = a big heavy brute)
The monster's own seed picks the actual parts and colours (see genome.py), so
two users who both reach "Nightveil Queen" get different creatures.

`aff` = (happiness, pace) the form "likes". When the monster evolves, forms
whose affinity is closest to how well it was looked after are more likely.
(Odds and evolution logic are unchanged from the first version.)
"""

FORMS = {
    # ---------------- babies ----------------
    "glintling": dict(stage=1, parent="egg", name="Glintling", aff=(0.9, 0.5),
                      look=dict(arch="radiant", sleek=0.4, spiky=0.15, bulk=1.0)),
    "fangling": dict(stage=1, parent="egg", name="Fangling", aff=(0.5, 0.9),
                     look=dict(arch="wild", sleek=0.3, spiky=0.4, bulk=1.0)),
    "gloamling": dict(stage=1, parent="egg", name="Gloamling", aff=(0.1, 0.2),
                      look=dict(arch="shadow", sleek=0.3, spiky=0.5, bulk=0.95)),

    # ---------------- teens ----------------
    "halo_striker": dict(stage=2, parent="glintling", name="Halo Striker", aff=(0.95, 0.8),
                         look=dict(arch="radiant", sleek=0.6, spiky=0.35, bulk=0.9)),
    "wildhorn": dict(stage=2, parent="glintling", name="Wildhorn", aff=(0.7, 0.3),
                     look=dict(arch="wild", sleek=0.3, spiky=0.5, bulk=1.1)),
    "ash_reaver": dict(stage=2, parent="fangling", name="Ash Reaver", aff=(0.5, 0.9),
                       look=dict(arch="wild", sleek=0.45, spiky=0.75, bulk=1.0)),
    "tide_stalker": dict(stage=2, parent="fangling", name="Tide Stalker", aff=(0.3, 0.4),
                         look=dict(arch="aquatic", sleek=0.7, spiky=0.4, bulk=0.9)),
    "razor_wraith": dict(stage=2, parent="gloamling", name="Razor Wraith", aff=(0.3, 0.9),
                         look=dict(arch="shadow", sleek=0.5, spiky=0.95, bulk=0.9)),
    "dusk_wraith": dict(stage=2, parent="gloamling", name="Dusk Wraith", aff=(0.0, 0.1),
                        look=dict(arch="shadow", sleek=0.7, spiky=0.6, bulk=0.9)),

    # ---------------- adults ----------------
    "solar_sovereign": dict(stage=3, parent="halo_striker", name="Solar Sovereign", aff=(0.95, 0.9),
                            look=dict(arch="radiant", sleek=0.8, spiky=0.4, bulk=1.0)),
    "dawn_empress": dict(stage=3, parent="halo_striker", name="Dawn Empress", aff=(0.6, 0.3),
                         look=dict(arch="radiant", sleek=1.0, spiky=0.3, bulk=0.85)),
    "alpha_titan": dict(stage=3, parent="wildhorn", name="Alpha Titan", aff=(0.9, 0.4),
                        look=dict(arch="wild", sleek=0.1, spiky=0.5, bulk=1.35)),
    "thornlord": dict(stage=3, parent="wildhorn", name="Thornlord", aff=(0.4, 0.9),
                      look=dict(arch="wild", sleek=0.2, spiky=1.0, bulk=1.2)),
    "inferno_warlord": dict(stage=3, parent="ash_reaver", name="Inferno Warlord", aff=(0.3, 0.9),
                            look=dict(arch="wild", sleek=0.4, spiky=0.9, bulk=1.15)),
    "ember_dancer": dict(stage=3, parent="ash_reaver", name="Ember Dancer", aff=(0.8, 0.6),
                         look=dict(arch="wild", sleek=0.95, spiky=0.5, bulk=0.85)),
    "tidal_sovereign": dict(stage=3, parent="tide_stalker", name="Tidal Sovereign", aff=(0.7, 0.7),
                            look=dict(arch="aquatic", sleek=0.85, spiky=0.4, bulk=0.95)),
    "mire_wyrm": dict(stage=3, parent="tide_stalker", name="Mire Wyrm", aff=(0.1, 0.3),
                      look=dict(arch="aquatic", sleek=0.2, spiky=0.6, bulk=1.3)),
    "razor_overlord": dict(stage=3, parent="razor_wraith", name="Razor Overlord", aff=(0.2, 0.9),
                           look=dict(arch="shadow", sleek=0.3, spiky=1.0, bulk=1.2)),
    "starspike_oracle": dict(stage=3, parent="razor_wraith", name="Starspike Oracle", aff=(0.7, 0.5),
                             look=dict(arch="shadow", sleek=0.7, spiky=0.8, bulk=0.95)),
    "nightveil_queen": dict(stage=3, parent="dusk_wraith", name="Nightveil Queen", aff=(0.5, 0.8),
                            look=dict(arch="shadow", sleek=1.0, spiky=0.5, bulk=0.85)),
    "gloom_colossus": dict(stage=3, parent="dusk_wraith", name="Gloom Colossus", aff=(0.0, 0.1),
                           look=dict(arch="shadow", sleek=0.1, spiky=0.5, bulk=1.4)),
}


def children(parent_id):
    """Form ids that can evolve from `parent_id` ("egg" for the first evolution)."""
    return [fid for fid, f in FORMS.items() if f["parent"] == parent_id]
