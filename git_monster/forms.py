"""The evolution tree and what every form looks like.

    egg ─┬─ puff  ─┬─ sparkwing ─┬─ solarion
         │         │             └─ pixiebelle
         │         └─ fuzzhorn  ─┬─ bigfluff
         │                       └─ thornback
         ├─ grub  ─┬─ impling   ─┬─ cinderfiend
         │         │             └─ trickster
         │         └─ slithe    ─┬─ tidewyrm
         │                       └─ mudcoil
         └─ gloom ─┬─ spikeling ─┬─ razormaw
                   │             └─ prickleball
                   └─ shadeling ─┬─ nightwing
                                 └─ gloomhulk

Each form has an `aff` (affinity) = (happiness, pace) it "likes", both 0..1.
When the monster evolves, forms whose affinity is closest to how well the
monster was looked after get a higher chance (see rules.choose_form).

The look of a form is just a bag of parameters read by art.py:
  color  base body colour (hue gets nudged a little by the seed)
  body   (half-width, half-height) of the body ellipse
  ears / horns / wings / tail  - style name or None
  spikes, halo, third_eye, fangs, antenna, spots, stripes, blush, arms - on/off
"""

# Forms are listed parent-first so the tree is easy to read.
FORMS = {
    # ---------------- babies ----------------
    "puff": dict(stage=1, parent="egg", name="Puffkin", aff=(0.9, 0.5),
                 color="#c9a0ff", body=(34, 30), ears="round", blush=True),
    "grub": dict(stage=1, parent="egg", name="Grubbo", aff=(0.5, 0.9),
                 color="#8fd16a", body=(40, 26), antenna=True, spots=True),
    "gloom": dict(stage=1, parent="egg", name="Glumlet", aff=(0.1, 0.2),
                  color="#6f7fa8", body=(30, 28), spikes=True),

    # ---------------- teens ----------------
    "sparkwing": dict(stage=2, parent="puff", name="Sparkwing", aff=(0.95, 0.8),
                      color="#ffb3d9", body=(40, 38), wings="fairy", antenna=True, blush=True),
    "fuzzhorn": dict(stage=2, parent="puff", name="Fuzzhorn", aff=(0.7, 0.3),
                     color="#b88cff", body=(44, 38), horns="small", ears="round", tail="curl"),
    "impling": dict(stage=2, parent="grub", name="Impling", aff=(0.5, 0.9),
                    color="#ff9a4a", body=(40, 38), horns="small", tail="spade", fangs=True),
    "slithe": dict(stage=2, parent="grub", name="Slithe", aff=(0.3, 0.4),
                   color="#3fc4a8", body=(32, 46), tail="long", spikes=True),
    "spikeling": dict(stage=2, parent="gloom", name="Spikeling", aff=(0.3, 0.9),
                      color="#8e5ad1", body=(38, 38), spikes=True, third_eye=True),
    "shadeling": dict(stage=2, parent="gloom", name="Shadeling", aff=(0.0, 0.1),
                      color="#5b6190", body=(38, 40), ears="long", wings="small"),

    # ---------------- adults ----------------
    "solarion": dict(stage=3, parent="sparkwing", name="Solarion", aff=(0.95, 0.9),
                     color="#ffd166", body=(50, 50), wings="fairy", halo=True, horns="small",
                     tail="curl", blush=True, arms=True),
    "pixiebelle": dict(stage=3, parent="sparkwing", name="Pixiebelle", aff=(0.6, 0.3),
                       color="#ff8fc7", body=(46, 48), wings="fairy", ears="long", blush=True, arms=True),
    "bigfluff": dict(stage=3, parent="fuzzhorn", name="Bigfluff", aff=(0.9, 0.4),
                     color="#a97cf5", body=(62, 48), ears="round", blush=True, arms=True, spots=True),
    "thornback": dict(stage=3, parent="fuzzhorn", name="Thornback", aff=(0.4, 0.9),
                      color="#7a4fc9", body=(52, 50), horns="big", spikes=True, tail="spade", arms=True),
    "cinderfiend": dict(stage=3, parent="impling", name="Cinderfiend", aff=(0.3, 0.9),
                        color="#e0533d", body=(52, 50), horns="curl", wings="bat", tail="spade",
                        fangs=True, arms=True),
    "trickster": dict(stage=3, parent="impling", name="Trickster", aff=(0.8, 0.6),
                      color="#ff9a4a", body=(48, 50), ears="pointy", stripes=True, tail="long",
                      blush=True, arms=True),
    "tidewyrm": dict(stage=3, parent="slithe", name="Tidewyrm", aff=(0.7, 0.7),
                     color="#2fb5c9", body=(40, 58), wings="small", spikes=True, tail="long", halo=True),
    "mudcoil": dict(stage=3, parent="slithe", name="Mudcoil", aff=(0.1, 0.3),
                    color="#97a04a", body=(42, 58), horns="small", spots=True, fangs=True, tail="long"),
    "razormaw": dict(stage=3, parent="spikeling", name="Razormaw", aff=(0.2, 0.9),
                     color="#4b2f86", body=(54, 50), spikes=True, fangs=True, third_eye=True,
                     horns="big", arms=True),
    "prickleball": dict(stage=3, parent="spikeling", name="Prickleball", aff=(0.7, 0.5),
                        color="#b36bd9", body=(56, 50), spikes=True, blush=True, arms=True),
    "nightwing": dict(stage=3, parent="shadeling", name="Nightwing", aff=(0.5, 0.8),
                      color="#3d4170", body=(46, 50), wings="bat", ears="long", third_eye=True, arms=True),
    "gloomhulk": dict(stage=3, parent="shadeling", name="Gloomhulk", aff=(0.0, 0.1),
                      color="#6f7fa8", body=(60, 48), spots=True, horns="small", arms=True),
}


def children(parent_id):
    """Form ids that can evolve from `parent_id` ("egg" for the first evolution)."""
    return [fid for fid, f in FORMS.items() if f["parent"] == parent_id]
