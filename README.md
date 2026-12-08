# 🐾 git-monster

### 👉 [Play in your browser: razakworkemail.github.io/git-monster](https://razakworkemail.github.io/git-monster/)
*(type a GitHub username, hatch your own monster: no install, no sign-in)*

**A pixel-art monster that lives in your git repo, and it is YOURS alone.** It is generated at random
from your username (the seed), your commits feed it, you feed and clean it yourself, and it
evolves egg → baby → teen → adult. How well you look after it pushes its look: size, bulk,
spikes, brightness, posture and grime.

> **Inspired by [git-bonsai](https://github.com/egorthinks/git-bonsai)** by Egor Fedorov (MIT).
> git-bonsai grows a one-of-a-kind pixel-art bonsai from your GitHub history and drops it into your
> profile README with a GitHub Action. git-monster borrows that idea (a pixel sprite that is unique
> per username and deterministic) but is a different program: no code or art is copied.

![Sixteen usernames, same care, sixteen different adult monsters](screenshots/unique-adults-16-usernames.png)

*Sixteen usernames raised with identical care (30 days of steady commits). Nothing is hand-designed:
every body, face, horn, wing, tail and colour is rolled from the username.*

![Egg to adult](screenshots/life-line-razakworkemail.png)

*One username, egg to adult. Only the egg is hand-drawn; the hatched stages are generated.*

## Play in your browser

**https://razakworkemail.github.io/git-monster/** is the same game as a static web page (plain HTML, CSS and
JavaScript in [`docs/`](docs), no build step, no frameworks, no tracking).

* Type a GitHub username (and optionally a name): an egg hatches into **your** monster. The same name
  always gives the same monster, **identical to the command-line version** (the JavaScript is a line-by-line
  port, and `python3 tests/parity.py` proves it pixel by pixel).
* **Feed**, **Clean** (same rules and cooldowns as the CLI), watch hunger, cleanliness and happiness change in
  real time, and watch it evolve egg → baby → teen → adult (with a flashy moment).
* **Feed with my commits** reads your public pushes from GitHub's open API (no login, no token). Tidy
  commits (fix, test, docs...) clean it. GitHub allows 60 requests an hour per network without a token, and
  its push list no longer includes commit counts, so the page opens the newest few pushes and counts one
  commit per push for the rest.
* **Share link** (`?u=<username>&name=<name>`) shows a preview of someone's monster; **Download card**
  saves a PNG.
* **Battle!** Fight a friend's monster (paste their battle code or link) or a "wild" copy of any GitHub
  username's monster. See [Battles](#battles) below.
* A clearly labelled **DEMO** section moves a pretend clock forward so you can see evolutions without waiting days.
* The monster is saved in your browser only (`localStorage`). The web version hatches straight into a baby
  (so you see the hatching at once), and it lowercases the username, so use the lowercase name as `--seed`
  in the CLI to get the same monster.

![The web version: hatching, feeding and evolving](screenshots/web-hatch-sequence.png)

![The web version on a laptop](screenshots/web-play-adult.png)

## Quick start

You need Python 3.8+ and git. The game itself has **no dependencies** (standard library only).
Pillow is optional and only needed if you also want PNG/GIF files.

**Install** (either way):

```bash
pip install git+https://github.com/Razakworkemail/git-monster
# or from a clone:
git clone https://github.com/Razakworkemail/git-monster
cd git-monster && pip install -e .
```

**Play**, inside any git repo you work in:

```bash
cd ~/code/my-project
git-monster init --name Mochi     # an egg appears (the seed defaults to the repo folder name)
git-monster status               # stats + mood, and it draws the card
git-monster feed                 # when it is hungry
git-monster clean                # when it is dirty
git-monster render               # writes output/card.svg and output/monster.svg
git-monster battle torvalds      # fight a wild copy of any username's monster (or paste a friend's GM1-... code)
```

* Want *your* monster to be the same everywhere? Use `git-monster init --seed <your-github-username>`.
  (Without `--seed`, the seed is the folder name, so it is tied to that repo.)
* `git-monster --help` lists all options (`--dir`, `--watch`, `--out`, `--now`).

Every command first catches the monster up with the time that passed and with new commits
("tick"), then does what you asked. Open `output/card.svg` in your browser (or VS Code's preview)
to see the card. The sprite has a 4-frame idle animation (bob + blink). If Pillow is installed,
`render` also writes `output/monster.png` and an animated `output/monster.gif`.

The monster's state is one file, `.git-monster/state.json`, inside the repo (commit it if you want it
shared or backed up).

![Feed and clean](screenshots/feed-clean-interaction.png)

*Left alone for a few days (hungry, grime, flies, grey card frame), then fed, then cleaned.*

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

### Your monster is random, and unique (like the bonsai)

There are **no hand-designed monsters and no fixed list of forms**. Only the egg is drawn by hand.
Everything that hatches is generated by a seeded random generator (`genome.py` + `creature.py`):

1. **The genome** (from the seed, never changes). The username rolls about 40 independent traits:

   | Group | Random choices |
   |---|---|
   | **Colour** | one of 5 palette harmonies (analogous, complement, triad, split, mono), hue, saturation, a neon eye/glow colour, horn tone |
   | **Body** | 8 torso shapes (egg, barrel, v-taper, pear, slim, diamond, blob, bell), 8 head shapes (round, square, wedge, oval, skull, bucket, pointy, toad), plus width/height/neck jitters |
   | **Face** | 1 to 4 eyes, 6 eye styles (angry, slit, orb, round, hollow, visor), brows, 8 mouths (none, fangs, grin, maw, beak, tusks, mandibles, smirk), nostrils |
   | **Head extras** | 12 tops (horns, ram, antlers, unicorn, cat ears, long ears, frill, mohawk, antennae, crown, halo...), 5 side bits (ear fins, cheek spikes, side horns...) |
   | **Limbs** | 8 arm kinds (stub, claw, blade, fist, tentacle, four arms, raised...), 8 leg kinds (stubs, long, digitigrade, spider legs, tentacles, serpent coil, floating wisp, golem blocks) |
   | **Extras** | 7 wing kinds, 7 tail kinds (always on one random side), 6 armour kinds, 8 marking patterns, a particle style for the aura |
   | **Name** | a random pronounceable name (`init --name` overrides it) |

   That is far more than a billion combinations. Same username = same genome, always (sha256, never
   Python's random `hash()`).

2. **The traits** (from the stage and from how you cared for it). Each stage draws the same parts, but:
   * **stage** sets the grid and the proportions: baby 28x28 (huge head, big eyes, no wings, tiny
     horns), teen 40x40, adult 56x56 (full wings, armour, horns), all on a 64x64 canvas.
   * **happiness** (how happy it was while growing into that stage) pushes **shine**: vivid, brighter
     colours and a stronger aura, or **neglect**: washed-out dull colours, a hunched posture (head sunk
     into the shoulders, drooping arms and wings, shorter horns) and heavy eyelids.
   * **pace** (how fast it grew compared with a well-looked-after monster) pushes **size**, **bulk**
     (body and limb width) and **spikes** (horn and spike length).
   * the live mood (right now) adds the overlays below.

3. **Names and titles.** Each stage gets a random title from the seed, tinted by how it was raised
   (for example *Gleaming Spawnling* → *Gleaming Brawler* → *Fierce Sentinel*; a neglected one gets
   *Gloom*, *Hollow*, *Rust*...). The status card shows the whole line.

Care never changes the parts themselves, so a baby, teen and adult are clearly the same animal.

**Variety is checked, not hoped for.** `python3 tests/variety.py` compares genomes and finished
silhouettes; the unit tests fail if any two of 40 usernames differ in fewer than 5 of the 19 trait axes, or if
any two adult silhouettes overlap by more than 93%. Over 80 usernames the closest pair still differs in
about 8 of 19 trait axes.

![Same monster, different care](screenshots/care-changes-traits.png)

*The same genome with six different care histories (calm mood, no aura). Great care and fast growth
= big, bulky, bright and spiky. Neglect = dull, hunched and small.*

### Evolution (the tree is gone)

There are still **3 evolutions** (egg → baby at growth 10, → teen at 45, → adult at 120), but
nothing is chosen from a list. When it evolves, the game records the average happiness and the
growth pace of the stage it just finished; that record drives the traits above and the new title.
Same username and same history always give the same monster.

### Moods

The sprite shows how it feels right now: **happy** = a subtle glowing outline, a few sparkles
(the particle style comes from the seed) and brighter colours, **hungry** = a pixel speech bubble with
a red "!", **dirty** = brown grime, buzzing flies and stink lines, **sad / low energy** = faded
colours, dim eyes, droopy lids and a tear.

![Moods](screenshots/moods.png)

![Feed and clean](screenshots/feed-clean-interaction.png)

## Battles

Press **Battle!** in the browser (or run `git-monster battle <code-or-username>`).

**Stats.** Every monster gets HP, ATK, DEF and SPD, plus an **element**, all worked out from the monster itself:

* *Body plan* (the random parts) shapes the stats: a heavy blob has more HP and less SPD, long legs are quick,
  fists hit hard, a golem is a wall. Every body has the **same total power** (the four weights multiply to 1),
  so there is no "best body", only different styles (tank, glass cannon, speedster...).
* *Stage* scales everything: baby x0.55, teen x0.78, adult x1.0. A baby is a heavy underdog against an adult.
* *Care* nudges it by about +/-8% (happiness, cleanliness, hunger, the average happiness and growth pace while it grew up).
  A well cared for adult beats a neglected adult about 87% of the time: most of the time, not always.
* *Element* comes from the palette's hue: **Flame** burns **Bloom**, Bloom soaks up **Tide**, Tide douses Flame
  (x1.15 damage, and x0.90 the other way round).
* *Moves* (2-3) come from its parts: horns give **Gore**, wings **Dive**, tentacles **Bind** (slows), a glow **Beam**
  (ignores some DEF), fangs **Bite** (heals), claws **Slash**, fists **Pummel**, blades **Cleave**, a golem **Stomp**...

**The fight** is turn based: the faster monster goes first each round, each action picks a move (mostly the best
expected one, sometimes a random one), then rolls for accuracy, a crit and a damage spread. It is **deterministic**:
the dice are seeded by both battle codes plus a rematch number, so the same fight always plays out the same way
(and the browser and the Python CLI play it out identically: `tests/parity.py` checks every event).

**Challenging someone.** Your **battle code** (`GM1-...`) is a small base64 snapshot (username, name, stage, care numbers)
with a checksum. Send it or the link (`?b=GM1-...`) to a friend. **It is for fun, not anti-cheat**: the checksum only catches typos,
anyone can write a code with any numbers. Or type any GitHub username to fight a wild copy of their monster at your
stage with average care (no network needed).

**Rewards.** A win gives +5 happiness and +0.5 growth, **at most 3 times a day** (more wins still count in your record),
a loss costs 3 happiness. The win/loss record is saved in `localStorage` (or `state.json`).

**Balance.** All the numbers are in [`git_monster/battle_config.py`](git_monster/battle_config.py). After changing them run
`python3 tests/battle_sim.py 3000` (thousands of simulated battles); the last report is in
[`tests/battle_balance_report.txt`](tests/battle_balance_report.txt).

## Files (small enough to read in one sitting)

```
git_monster/
  config.py    every number in the game (decay speeds, thresholds...) - tweak here first
  genome.py    the seed -> every random trait, palette, name and titles
  creature.py  the random parts as pixel shapes (torso, head, arms, legs, wings, tails, horns...) + the hand-made egg
  face.py      big glowing eyes, brows, mouths
  sprite.py    the tiny pixel engine: paint, auto-outline, auto-shade (light top-left)
  effects.py   aura, particles, grime, flies, speech bubble
  art.py       puts it on a 64x64 canvas; animated SVG, PNG/GIF export, status card
  rules.py     decay, growth, feed, clean, evolution (pure logic, no files/git)
  gitdata.py   reads commits with `git log`
  battle_config.py  every battle number (stats, elements, moves, damage, rewards)
  battle.py    stats, moves, battle codes, the deterministic fight (pure logic)
  cli.py       the commands
tests/         unit tests, end-to-end simulation, screenshot scripts
docs/          the web version (GitHub Pages serves this folder)
  index.html, style.css          the page
  data.json                      shared tables, exported from the Python package (do not edit by hand)
  js/                            a port of the generator + rules, battle.js (battle logic port), battleui.js (the arena), github.js (commit feeding), app.js (the game screens)
tools/export_data.py            writes docs/data.json from git_monster/ (run it after changing pools or config.py)
examples/monster-workflow.yml   (inactive) GitHub Action example
```

**How the sprite is drawn:** every part is a *mask* (a set of pixels) made from simple shapes.
Painting a mask also draws a 1-pixel dark outline, so overlapping parts get separating lines.
`shade()` then colours each pixel light / mid / dark: light on top-left edges, dark on bottom-right
edges and underneath (dithered), exactly like hand-made sprites. Eyes, runes and energy are
never shaded, so they stay bright. The SVG is just `<rect>`s with `shape-rendering="crispEdges"`:
no anti-aliasing.

**Make it yours:** add a new head/horn/wing/tail style by adding its name to the pool in
`genome.py` and a branch in `creature.py` (or `face.py` for eyes and mouths).
Run `python3 tests/gallery.py` to see the result.

## Testing

```bash
python3 -m unittest discover -s tests   # fast unit tests
python3 tests/simulate.py               # builds sample repos in /tmp, runs the real CLI over simulated weeks, saves screenshots
python3 tests/interaction.py            # the feed / clean screenshot
python3 tests/variety.py 80             # how different are 80 random usernames? (closest pairs)
python3 tests/gallery.py                # sprite sheets: 16-username grid, life line, care, moods
python3 tests/parity.py                 # web version vs Python: same genomes, names, pixels, battle stats and every fight event (needs node)
python3 tests/battle_sim.py 3000        # balance report: win rates for care, stage, types, every body part and move
python3 tests/web_e2e.py                # plays the web version in headless Chrome (needs: pip install playwright)
```

Sprite sheets use Pillow, the card screenshots use headless Chrome (neither is needed to play).
`--now 2026-12-25T09:00:00Z` lets you pretend it is another time.

## Show your monster on your GitHub profile (optional)

`examples/monster-workflow.yml` is an **example only, not active**. To use it, copy it to
`<your-profile-repo>/.github/workflows/monster.yml`:

* once a day it catches the monster up with time and with commits;
* on the repo's **Actions** tab, "Run workflow" gives you feed / clean buttons;
* it commits the new `output/card.svg` and `monster.svg`, and you embed `output/card.svg` in your
  profile README.

A profile-README Action only sees commits in the repo it runs in, unless you also check out your
other repos (see the comments in the example).

## Not done yet

* Automatic use of GitHub's contribution graph (commits across all your repos) as food.

## License

MIT. Credit to [git-bonsai](https://github.com/egorthinks/git-bonsai) (MIT, © Egor Fedorov and
contributors) for the inspiration.
