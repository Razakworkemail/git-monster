# 🐾 git-monster

**A monster pet that lives in your git repo.** Your commits feed it, you feed and clean it
yourself, and as it grows it evolves into one of 12 original monsters.

> **Inspired by [git-bonsai](https://github.com/egorthinks/git-bonsai)** by Egor Fedorov (MIT).
> git-bonsai grows a pixel-art tree from your GitHub history and drops it into your profile
> README with a GitHub Action. git-monster borrows that idea (a pet that grows with your git
> activity, deterministic per user) but is a different program: no code or art is copied.

![Mochi, hungry and dirty, then fed, then cleaned](screenshots/feed-clean-interaction.png)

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

Open `output/card.svg` in your browser (or VS Code's preview) to see your monster. It animates
(bobbing, blinking, flapping).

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
| **Format** | A small Python CLI + SVG card. Every command first catches up with time and your commits ("tick"), then does what you asked. |
| **Food = commits** | Every commit in the repo (`git log --all`, merges ignored) lowers **hunger by 8**, max 40/day, adds +2 happiness and +1 growth (max 5/day). Spam doesn't help. |
| **Cleaning = tidy commits or `clean`** | A commit whose message contains `fix`, `refactor`, `clean`, `tidy`, `lint`, `test`, `docs`, `chore`, `format` or `typo` scrubs it (+6 cleanliness, max 30/day). Or run `git-monster clean` (+45, only if cleanliness is below 85). |
| **`feed`** | Hunger −35 (only if hunger ≥ 15, so no overfeeding). Eating is messy: cleanliness −5. |
| **Stats** (0–100) | **Hunger** rises ~19/day (0 = full, high is bad). **Cleanliness** falls ~12/day. **Happiness** slowly drifts toward the average of "not hungry" and "clean", so a monster that is fed and clean becomes happy and a neglected one sulks. **Growth** is XP: it never falls. |
| **Growth speed** | 0.10/hour, ×0.5–1.5 depending on happiness, and only ×0.2 while it is starving (hunger > 60) or filthy (cleanliness < 30). So an ignored monster doesn't die, it just stalls. |
| **Mood art** | Happy: smile and hearts. Hungry: open mouth and a "feed me!" bubble. Dirty: mud, flies and stink lines. Sad: frown and a tear. |
| **Evolution** | Growth thresholds: **egg → baby at 10, → teen at 45, → adult at 120** (3 evolutions). Roughly: baby after ~1 day, teen after ~1 week, adult after ~2–3 weeks with good care. |

### Which monster do you get?

At each evolution the game looks at how you cared for it **during that stage**:

* **happiness** – its average happiness (0–1)
* **pace** – how fast it grew compared with a well-looked-after monster (0–1)

Every possible next form "likes" a (happiness, pace) point. The closer your care was to that
point, the heavier its weight: `weight = 1 + 8 × closeness²` (closeness = 1 − distance/1.2, never below 0). A dice roll **seeded by your
seed + the stage** then picks one. So care steers the outcome but never fixes it, and the
same seed always rolls the same dice (re-rendering never changes the monster). The seed also
nudges the colour hue by up to ±25°, so two Puffkins never look identical.

```
egg ─┬─ Puffkin ─┬─ Sparkwing ─┬─ Solarion     (happy + fast)
     │ (happy)   │             └─ Pixiebelle   (happy, slow: pampered, few commits)
     │           └─ Fuzzhorn ──┬─ Bigfluff     (very happy, slow)
     │                         └─ Thornback    (fast, less happy)
     ├─ Grubbo ──┬─ Impling ───┬─ Cinderfiend  (fast, grumpy)
     │ (fast)    │             └─ Trickster    (fairly happy, fast)
     │           └─ Slithe ────┬─ Tidewyrm     (happy and fast)
     │                         └─ Mudcoil      (unhappy, slow)
     └─ Glumlet ─┬─ Spikeling ─┬─ Razormaw     (fast, unhappy)
       (neglect) │             └─ Prickleball  (happy-ish, medium)
                 └─ Shadeling ─┬─ Nightwing    (medium, fast-ish)
                               └─ Gloomhulk    (very neglected, slow)
```

![The egg and all 21 monsters](screenshots/all-forms.png)

How much does care matter? `python3 tests/distribution.py` rolls 5,000 seeds per care style:

| Care style | Most common adults |
|---|---|
| Great care | Solarion 25%, Trickster 21%, Cinderfiend 11%, Tidewyrm 10% |
| Pampered, no commits | Bigfluff 26%, Pixiebelle 17%, Solarion 13% |
| Messy middle | Thornback 12%, Tidewyrm 12%, Prickleball 12%, Bigfluff 11% |
| Neglect | Gloomhulk 40%, Nightwing 12%, Mudcoil 10% |

(All 12 adult forms can appear under every style: that is the "random" part.)

## Files (small enough to read in one sitting)

```
git_monster/
  config.py    every number in the game (decay speeds, thresholds...) - tweak here first
  forms.py     the evolution tree + what each form looks like
  rules.py     decay, growth, feed, clean, evolution (pure logic, no files/git)
  gitdata.py   reads commits with `git log`
  art.py       draws the monster and the status card as SVG
  cli.py       the commands
tests/         unit tests, end-to-end simulation, screenshot scripts
examples/monster-workflow.yml   (inactive) GitHub Action example
```

**Make it yours:** add a monster by adding an entry to `FORMS` in `forms.py` (give it a
`parent`, an `aff` and some look options like `horns="curl"`); run
`python3 tests/gallery.py` to see it.

## Testing

```bash
python3 -m unittest discover -s tests   # fast unit tests
python3 tests/simulate.py               # builds sample repos in /tmp, runs the real CLI over simulated weeks, saves screenshots
python3 tests/interaction.py            # the feed / clean screenshot
python3 tests/distribution.py           # evolution odds
python3 tests/gallery.py                # all forms and moods
```

Screenshots are made with headless Chrome (only needed for screenshots, not to play).
`--now 2026-12-25T09:00:00Z` lets you pretend it is another time.

## Not done yet

* **Not published.** No GitHub repo, no Action running. `examples/monster-workflow.yml` shows a
  daily tick plus "Run workflow → feed / clean" buttons for a profile README.
* A profile-README Action only sees commits in the repo it runs in unless you check out your
  other repos (see the comments in the example) or add a GitHub-contributions source.

## License

MIT. Credit to [git-bonsai](https://github.com/egorthinks/git-bonsai) (MIT, © Egor Fedorov and
contributors) for the inspiration.
