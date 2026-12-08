# 🐾 git-monster

**A pixel-art monster that lives in your git repo, and it is YOURS alone.** Its looks are grown
from your username (the seed), your commits feed it, you feed and clean it yourself, and it
evolves egg → baby → teen → adult into a fiercer version of the same creature.

> **Inspired by [git-bonsai](https://github.com/egorthinks/git-bonsai)** by Egor Fedorov (MIT).
> git-bonsai grows a one-of-a-kind pixel-art bonsai from your GitHub history and drops it into your
> profile README with a GitHub Action. git-monster borrows that idea (a pixel sprite that is unique
> per username and deterministic) but is a different program: no code or art is copied.

![Twelve different usernames, same care, twelve different adult monsters](screenshots/unique-adults-12-usernames.png)

*Twelve usernames raised with identical care (30 days of steady commits). Different body plan,
palette, horns, wings, tail, eyes and markings for every one.*

![Egg to adult](screenshots/life-line-razakworkemail.png)

## Quick start

You need Python 3.8+ and git. There are **no dependencies** (standard library only).

```bash
# in VS Code: open the git-monster folder, then Terminal > New Terminal
python3 -m git_monster init --seed razakworkemail --name Mochi   # an egg appears
python3 -m git_monster status                                    # look at it
python3 -m git_monster feed
python3 -m git_monster clean
python3 -m git_monster render        # writes output/card.svg and output/monster.svg
```

Open `output/card.svg` in your browser (or VS Code's preview) to see your monster card. The sprite
has a 4-frame idle animation (bob + blink). If Pillow is installed (`pip install pillow`),
`render` also writes `output/monster.png` and an animated `output/monster.gif`.

To put a monster inside **any** repo, run the commands there with `--dir`, and optionally
`pip install -e /path/to/git-monster` once so you get a plain `git-monster` command:

```bash
git-monster init --dir ~/code/my-project
git-monster status --dir ~/code/my-project
```

The monster's state is one file, `.git-monster/state.json`, inside the repo (commit it if
you want it to be shared/backed up). Run `git-monster --help` for all options.

## How it works

| Thing | How |
|---|---|
| **Format** | A small Python CLI + animated pixel SVG card (+ PNG/GIF with Pillow). Every command first catches up with time and your commits ("tick"), then does what you asked. |
| **Food = commits** | Every commit in the repo (`git log --all`, merges ignored) lowers **hunger by 8**, max 40/day, adds +2 happiness and +1 growth (max 5/day). Spam doesn't help. |
| **Cleaning = tidy commits or `clean`** | A commit whose message contains `fix`, `refactor`, `clean`, `tidy`, `lint`, `test`, `docs`, `chore`, `format` or `typo` scrubs it (+6 cleanliness, max 30/day). Or run `git-monster clean` (+45, only if cleanliness is below 85). |
| **`feed`** | Hunger −35 (only if hunger ≥ 15, so no overfeeding). Eating is messy: cleanliness −5. |
| **Stats** (0–100) | **Hunger** rises ~19/day (0 = full, high is bad). **Cleanliness** falls ~12/day. **Happiness** slowly drifts toward the average of "not hungry" and "clean", so a monster that is fed and clean becomes happy and a neglected one sulks. **Growth** is XP: it never falls. |
| **Growth speed** | 0.10/hour, ×0.5–1.5 depending on happiness, and only ×0.2 while it is starving (hunger > 60) or filthy (cleanliness < 30). So an ignored monster doesn't die, it just stalls. |
| **Mood art** | Happy: pixel aura and sparkles. Hungry: speech bubble with a red "!". Dirty: grime, flies and stink lines. Sad: faded colours and a tear. |
| **Evolution** | Growth thresholds: **egg → baby at 10, → teen at 45, → adult at 120** (3 evolutions). Roughly: baby after ~1 day, teen after ~1 week, adult after ~2–3 weeks with good care. |

### Your monster is unique (like the bonsai)

The **seed** (your GitHub username) is the one thing you can't change. It builds the monster's
**genome**, which stays the same through every evolution:

| Seeded by the username | Choices |
|---|---|
| **Palette** (6 colours + outline + a white-hot spot) | a seeded hue, a contrasting accent and a neon glow colour; body shades are hue-shifted (shadows cooler, highlights warmer) |
| **Body plan** | biped (humanoid), beast (four-legged prowler), serpent (rearing coil), wisp (hovering caster) |
| **Head** | wedge, skull, snout, crown |
| **Horns** | swept, ram, antler, spear, crown, blade |
| **Wings** | bat membrane, feather blades, ghost (dithered), fin |
| **Tail** | whip, blade, fan, flame, scorpion, club |
| **Eyes** | slit, visor, cyclops, triple (always glowing, no cute pupils) |
| **Markings** | runes, stripes, circuit, scales, chevrons |
| **Proportions, name, egg runes** | small seeded wobbles; a name such as *Drazuora* (override with `init --name`) |

That is 4 × 4 × 6 × 4 × 6 × 4 × 5 body-part combinations before colour and proportions, and
the sha256-based seeding means the same username always gives the same monster (and a different
username a different one). `tests/test_monster.py` checks that 12 usernames give 12 distinct sprites.

**What care and evolution change** (not the seed): how big and how fierce the parts are.

* The evolution branch is an **archetype** (radiant, wild, shadow, aquatic) with three style dials:
  *sleek* (slender, graceful, half-lidded eyes), *spiky* (longer horns and thorns) and *bulk*
  (a broad brute). Each form sets them, and the happiness/pace recorded at each evolution nudges them.
* Each archetype adds its own decoration and aura: **radiant** = a halo and twinkling stars,
  **wild** = a fur ruff and rising embers, **shadow** = a darker palette, floating crystal shards and
  violet motes, **aquatic** = head fins and bubbles.
* Each stage draws the same parts bigger and sharper on a bigger pixel grid:
  egg 24×24 → baby 28×28 → teen 40×40 → adult 56×56 (on a fixed 64×64 canvas), with more detail
  at each step (horns, wings, tail, armour plates, claws, markings, aura).
* Adults can be **sleek and elegant** (Dawn Empress, Ember Dancer, Tidal Sovereign, Nightveil Queen:
  slender, half-lidded eyes, flowing wings and tails) or **brutes** (Alpha Titan, Thornlord,
  Gloom Colossus: broad, armoured, heavily horned). All tasteful and non-explicit.

![The 21 archetypes on one username](screenshots/all-forms.png)

*The egg plus all 21 archetypes dressed in one username's genome ("ravi", a biped).*

### Which archetype do you get?

At each evolution the game looks at how you cared for it **during that stage**:

* **happiness** – its average happiness (0–1)
* **pace** – how fast it grew compared with a well-looked-after monster (0–1)

Every possible next form "likes" a (happiness, pace) point. The closer your care was to that
point, the heavier its weight: `weight = 1 + 8 × closeness²` (closeness = 1 − distance/1.2, never
below 0). A dice roll **seeded by your seed + the stage** then picks one. So care steers the outcome
but never fixes it, and the same seed always rolls the same dice (re-rendering never changes it).

```
egg ─┬─ Glintling ─┬─ Halo Striker ─┬─ Solar Sovereign   (happy + fast)
     │  (radiant)  │                └─ Dawn Empress      (happy, slow: pampered, few commits)
     │             └─ Wildhorn ─────┬─ Alpha Titan       (very happy, slow)
     │                              └─ Thornlord         (fast, less happy)
     ├─ Fangling ──┬─ Ash Reaver ───┬─ Inferno Warlord   (fast, grumpy)
     │  (wild)     │                └─ Ember Dancer      (fairly happy, fast)
     │             └─ Tide Stalker ─┬─ Tidal Sovereign   (happy and fast)
     │                              └─ Mire Wyrm         (unhappy, slow)
     └─ Gloamling ─┬─ Razor Wraith ─┬─ Razor Overlord    (fast, unhappy)
        (shadow)   │                └─ Starspike Oracle  (happy-ish, medium)
                   └─ Dusk Wraith ──┬─ Nightveil Queen   (medium, fast-ish)
                                    └─ Gloom Colossus    (very neglected, slow)
```

How much does care matter? `python3 tests/distribution.py` rolls 5,000 seeds per care style:

| Care style | Most common adults |
|---|---|
| Great care | Solar Sovereign 25%, Ember Dancer 21%, Inferno Warlord 11%, Tidal Sovereign 10% |
| Pampered, no commits | Alpha Titan 26%, Dawn Empress 17%, Solar Sovereign 13% |
| Messy middle | Thornlord 12%, Tidal Sovereign 12%, Starspike Oracle 12%, Alpha Titan 11% |
| Neglect | Gloom Colossus 40%, Nightveil Queen 12%, Mire Wyrm 10% |

(All 12 adult archetypes can appear under every style: that is the "random" part.)

### Moods

The sprite shows how it feels: **happy** = a glowing pixel aura and sparkles, **hungry** = a pixel
speech bubble with a red "!", **dirty** = brown grime, buzzing flies and stink lines, **sad / low
energy** = faded colours, dim eyes, droopy lids and a tear.

![Moods](screenshots/moods.png)

![Feed and clean](screenshots/feed-clean-interaction.png)

## Files (small enough to read in one sitting)

```
git_monster/
  config.py    every number in the game (decay speeds, thresholds...) - tweak here first
  forms.py     the evolution tree + each archetype's style dials (sleek / spiky / bulk)
  genome.py    the seed -> palette, body plan, parts, proportions, name
  creature.py  the parts as pixel shapes (heads, horns, wings, tails, 4 body plans, egg, markings)
  sprite.py    the tiny pixel engine: paint, auto-outline, auto-shade (light top-left)
  effects.py   aura, particles, grime, flies, speech bubble
  art.py       puts it on a 64x64 canvas; animated SVG, PNG/GIF export, status card
  rules.py     decay, growth, feed, clean, evolution (pure logic, no files/git)
  gitdata.py   reads commits with `git log`
  cli.py       the commands
tests/         unit tests, end-to-end simulation, screenshot scripts
examples/monster-workflow.yml   (inactive) GitHub Action example
```

**How the sprite is drawn:** every part is a *mask* (a set of pixels) made from simple shapes.
Painting a mask also draws a 1-pixel dark outline, so overlapping parts get separating lines.
`shade()` then colours each pixel light / mid / dark: light on top-left edges, dark on bottom-right
edges and underneath (dithered), exactly like hand-made sprites. Eyes, runes and energy are
never shaded, so they stay bright. The SVG is just `<rect>`s with `shape-rendering="crispEdges"`:
no anti-aliasing.

**Make it yours:** add a new head/horn/wing/tail style by adding an entry to the pools in
`genome.py` and a branch in `creature.py`. Change an archetype's look in `forms.py`.
Run `python3 tests/gallery.py` to see the result.

## Testing

```bash
python3 -m unittest discover -s tests   # fast unit tests
python3 tests/simulate.py               # builds sample repos in /tmp, runs the real CLI over simulated weeks, saves screenshots
python3 tests/interaction.py            # the feed / clean screenshot
python3 tests/distribution.py           # evolution odds
python3 tests/gallery.py                # sprite sheets: all archetypes, 12-username grid, life line, moods
```

Sprite sheets use Pillow, the card screenshots use headless Chrome (neither is needed to play).
`--now 2026-12-25T09:00:00Z` lets you pretend it is another time.

## Not done yet

* **Not published.** No GitHub repo, no Action running. `examples/monster-workflow.yml` shows a
  daily tick plus "Run workflow → feed / clean" buttons for a profile README.
* A profile-README Action only sees commits in the repo it runs in unless you check out your
  other repos (see the comments in the example) or add a GitHub-contributions source.

## License

MIT. Credit to [git-bonsai](https://github.com/egorthinks/git-bonsai) (MIT, © Egor Fedorov and
contributors) for the inspiration.
