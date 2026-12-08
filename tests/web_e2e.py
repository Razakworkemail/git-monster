"""End-to-end check of the web version in a real (headless) Chrome. Needs: pip install playwright (and Chrome).

    python3 tests/web_e2e.py            # serves docs/ locally, plays the game, writes screenshots/web-*.png

GitHub's API is replaced by fake answers here (page.route), so the test never uses your real rate limit.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from git_monster import battle as BT  # noqa: E402  (the Python battle code: the web result must match it)
SHOTS = os.path.join(ROOT, "screenshots")
import socket
with socket.socket() as _s:                      # ask the OS for a free port (other servers may already be running)
    _s.bind(("127.0.0.1", 0))
    PORT = _s.getsockname()[1]
BASE = f"http://127.0.0.1:{PORT}/"
CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")
problems, errors = [], []


def check(cond, what):
    print(("  ok   " if cond else "  FAIL ") + what)
    if not cond:
        problems.append(what)


def watch(page, allow=()):
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: m.type == "error" and not any(a in m.text for a in allow) and errors.append(f"console: {m.text}"))
    page.on("requestfailed", lambda r: errors.append(f"request failed: {r.url}"))


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def fake_github(page, mode="ok"):
    now = datetime.now(timezone.utc)

    def handler(route):
        url = route.request.url
        cors = {"access-control-allow-origin": "*", "access-control-expose-headers": "x-ratelimit-remaining, x-ratelimit-reset"}
        if mode == "limit":
            return route.fulfill(status=403, headers={**cors, "x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(time.time()) + 1800)}, body="{}")
        if mode == "404":
            return route.fulfill(status=404, headers=cors, body="{}")
        if "/events/public" in url:
            ev = [{"id": str(i), "type": "PushEvent", "created_at": iso(now - timedelta(minutes=30 * (i + 1))),
                   "repo": {"name": f"someone/repo{i}"}, "payload": {"head": "b" * 40, "before": "a" * 40}} for i in range(3)]
            ev.append({"id": "x", "type": "WatchEvent", "created_at": iso(now), "repo": {"name": "a/b"}, "payload": {}})
            return route.fulfill(status=200, headers={**cors, "x-ratelimit-remaining": "55"}, body=json.dumps(ev))
        if "/compare/" in url:
            commits = [{"parents": [{}], "commit": {"message": m}} for m in ("Add a feature\n\nbody", "fix: typo in docs")]
            return route.fulfill(status=200, headers={**cors, "x-ratelimit-remaining": "54"}, body=json.dumps({"commits": commits}))
        return route.fulfill(status=404, headers=cors, body="{}")

    page.route("https://api.github.com/**", handler)


def wait_text(page, selector, text, timeout=10000):
    """Wait until an element's text contains `text` (done without eval: the page's CSP forbids it)."""
    page.locator(selector).filter(has_text=text).wait_for(state="attached", timeout=timeout)


def saved_state(page, seed="razakworkemail"):
    return json.loads(page.evaluate("(k) => localStorage.getItem(k)", "git-monster:v1:" + seed))


def pixels_in(page, canvas_id):
    return page.evaluate("(id) => { const c = document.getElementById(id); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; "
                         "let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n; }", canvas_id)


def friend(seed, stage=3, care=(40, 60, 55, 55, 50), name="Zed"):
    hu, cl, ha, rh, rp = care
    return {"v": 1, "u": seed, "n": name, "s": stage, "hu": hu, "cl": cl, "ha": ha, "rh": rh, "rp": rp}


def banner_result(page):
    return "win" if "VICTORY" in page.inner_text("#bt-winner") else "lose"


def stage_text(page):
    return page.inner_text("#mon-title")


def stitch():
    """Glue the little screen captures into two sheets (needs Pillow; skipped without it)."""
    try:
        from PIL import Image
    except ImportError:
        return
    for out, names in (("web-hatch-sequence.png", ["web-hatch-1", "web-hatch-2", "web-hatch-3", "web-evo-1"]),
                       ("web-moods.png", ["web-mood-happy", "web-mood-hungry", "web-mood-dirty", "web-mood-sad"])):
        ims = [Image.open(f"/tmp/{n}.png").convert("RGB") for n in names if os.path.exists(f"/tmp/{n}.png")]
        if not ims:
            continue
        sheet = Image.new("RGB", (sum(i.width for i in ims) + 10 * (len(ims) - 1), max(i.height for i in ims)), (13, 12, 31))
        x = 0
        for im in ims:
            sheet.paste(im, (x, 0))
            x += im.width + 10
        sheet.save(os.path.join(SHOTS, out))


def main():
    from playwright.sync_api import sync_playwright
    os.makedirs(SHOTS, exist_ok=True)
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(PORT), "--bind", "127.0.0.1", "--directory", os.path.join(ROOT, "docs")],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
            ctx = browser.new_context(viewport={"width": 1100, "height": 900}, accept_downloads=True)
            page = ctx.new_page()
            watch(page, allow=("status of 403", "status of 404"))
            fake_github(page)

            print("hatch form")
            page.goto(BASE)
            page.wait_for_selector("#hatch-form")
            check(page.is_visible("#hatch-view") and not page.is_visible("#play-view"), "first visit shows the hatch form")
            page.fill("#in-user", "razakworkemail")
            page.wait_for_timeout(700)
            egg_px = page.evaluate("(() => { const c = document.getElementById('hsprite'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n; })()")
            check(egg_px > 100, f"the hatch screen shows your egg ({egg_px} pixels)")
            page.screenshot(path=os.path.join(SHOTS, "web-hatch-form.png"))

            print("hatching")
            page.fill("#in-user", "RazakWorkEmail")
            page.click("#hatch-form button[type=submit]")
            page.wait_for_selector("#play-view:not([hidden])")
            time.sleep(0.9)
            check("egg" in page.inner_text("#msg").lower() or "moving" in page.inner_text("#msg").lower(), "egg wobble message while hatching")
            page.locator("#screen").screenshot(path="/tmp/web-hatch-1.png")
            time.sleep(1.9)
            page.locator("#screen").screenshot(path="/tmp/web-hatch-2.png")
            wait_text(page, "#banner", "hatched", 15000)
            time.sleep(0.4)
            page.locator("#screen").screenshot(path="/tmp/web-hatch-3.png")
            time.sleep(2.2)
            check("Baby" in stage_text(page), "hatched into a baby")
            drawn = page.evaluate("(() => { const c = document.getElementById('sprite'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i]) n++; return n; })()")
            check(drawn > 150, f"the sprite canvas has pixels ({drawn})")
            check(page.inner_text("#mon-name") != "", f"random name: {page.inner_text('#mon-name')}")
            name1 = page.inner_text("#mon-name")
            check(page.url.endswith("?u=razakworkemail&name=" + name1.replace(" ", "+")) or "u=razakworkemail" in page.url, "URL carries the lowercase username")
            page.screenshot(path=os.path.join(SHOTS, "web-play-baby.png"))

            print("feed / clean")
            page.click("#btn-feed")
            wait_text(page, "#msg", "Nom nom")
            check("messy" in page.inner_text("#msg"), "feed message mentions the mess")
            hunger = int(page.inner_text("#val-hunger"))
            check(hunger < 30, f"feeding lowered hunger (now {hunger})")
            page.screenshot(path=os.path.join(SHOTS, "web-feed.png"))
            page.click("#btn-clean")
            wait_text(page, "#msg", "Splish")
            check(int(page.inner_text("#val-clean")) >= 85, "cleaning raised cleanliness")
            page.click("#btn-clean")
            check("sparkling" in page.inner_text("#msg"), "clean refuses when already sparkling")
            for _ in range(3):
                page.click("#btn-feed")
                time.sleep(0.2)
            check("Not hungry" in page.inner_text("#msg"), "feed refuses when not hungry")

            print("reload keeps the monster")
            page.reload()
            page.wait_for_selector("#play-view:not([hidden])")
            check(page.inner_text("#mon-name") == name1, "same monster after reload (localStorage)")

            print("commits")
            page.click("#btn-commits")
            wait_text(page, "#msg", "commit")
            msg = page.inner_text("#msg")
            check("Fed with 6 commits from 3 pushes" in msg or "Fed with" in msg, "commit sync: " + msg[:120])
            check("tidy" in msg, "tidy commits mentioned")
            page.screenshot(path=os.path.join(SHOTS, "web-commits.png"))
            page.wait_for_timeout(300)
            page.click("#btn-commits")
            check("Easy there" in page.inner_text("#msg"), "button is rate limited locally")

            print("share")
            page.click("#btn-share")
            url = page.input_value("#share-url")
            check("?u=razakworkemail&name=" in url, "share link: " + url)

            print("demo: grow up")
            page.click("summary")
            page.click("#demo-evolve")
            wait_text(page, "#banner", "Evolved", 20000)
            page.locator("#screen").screenshot(path="/tmp/web-evo-1.png")
            page.wait_for_timeout(3600)
            check("Teen" in stage_text(page), "evolved to teen")
            page.screenshot(path=os.path.join(SHOTS, "web-play-teen.png"))
            page.click("#demo-evolve")
            wait_text(page, "#mon-title", "Adult", 25000)
            page.wait_for_timeout(3600)
            check("Adult" in stage_text(page), "evolved to adult")
            check(page.is_visible("#demo-badge"), "DEMO badge is shown after a time skip")
            page.screenshot(path=os.path.join(SHOTS, "web-play-adult.png"), full_page=True)

            print("card png")
            with page.expect_download() as dl:
                page.click("#btn-card")
            path = dl.value.path()
            head = open(path, "rb").read(8)
            check(head == b"\x89PNG\r\n\x1a\n", "card downloads as a real PNG")
            import shutil
            shutil.copy(path, os.path.join(SHOTS, "web-card-download.png"))

            print("battles")
            friend_snap = friend("gaearon")
            friend_code = BT.encode(friend_snap)
            baby_code = BT.encode(friend("ghost-baby", 1, (90, 10, 10, 10, 10), "Mini"))
            page.click("#btn-battle")
            page.wait_for_selector("#battle-view:not([hidden])")
            my_code = page.input_value("#bt-mycode")
            my_snap = BT.decode(my_code)
            check(my_code.startswith("GM1-") and my_snap["u"] == "razakworkemail" and my_snap["s"] == 3, "the battle screen shows my battle code (adult)")
            check(len(page.query_selector_all("#bt-c-stats .bt-stat")) == 4 and len(page.query_selector_all("#bt-c-moves .chip")) in (2, 3), "stats and 2-3 moves are shown")
            check(pixels_in(page, "bt-card-sprite") > 150, "my fighter is drawn on the battle card")
            check("not anti-cheat" in page.inner_text("#bt-setup"), "the setup screen says codes are for fun, not anti-cheat")
            page.screenshot(path=os.path.join(SHOTS, "web-battle-setup.png"), full_page=True)
            for bad, want in (("hello", "does not look like"), ("GM1-abc-deadbeef", "damaged"), (friend_code[:-1] + ("0" if friend_code[-1] != "0" else "1"), "checksum")):
                page.fill("#bt-code", bad)
                page.click("#bt-code-form button")
                check(page.is_visible("#bt-error") and want in page.inner_text("#bt-error") and not page.is_visible("#bt-arena"), f"bad code ({want}) gets a friendly error")
            page.fill("#bt-user", "   ")
            page.click("#bt-wild-form button")
            check(page.is_visible("#bt-error") and not page.is_visible("#bt-arena"), "an empty username is refused")

            print("  challenge by code: a full fight to the KO")
            page.fill("#bt-code", "Fight me! https://example.com/git-monster/?b=" + friend_code + "&x=1")
            page.click("#bt-code-form button")
            page.wait_for_selector("#bt-arena:not([hidden])")
            page.wait_for_timeout(1200)
            check(pixels_in(page, "bt-ca") > 150 and pixels_in(page, "bt-cb") > 150, "both monsters are drawn in the arena")
            check(page.evaluate("getComputedStyle(document.getElementById('bt-cb')).transform") != "none", "the opponent is mirrored to face my monster")
            check(page.inner_text("#bt-name-b") == "Zed", "the friend's name is shown")
            page.screenshot(path=os.path.join(SHOTS, "web-battle-start.png"), full_page=True)
            page.wait_for_timeout(3600)
            check(page.locator("#bt-log li").count() >= 3, "the log fills in while the fight plays")
            hp_a, hp_b = page.inner_text("#bt-hpt-a"), page.inner_text("#bt-hpt-b")
            check(hp_a.split(" / ")[0] != hp_a.split(" / ")[1] or hp_b.split(" / ")[0] != hp_b.split(" / ")[1], f"HP bars moved mid-fight ({hp_a} | {hp_b})")
            page.screenshot(path=os.path.join(SHOTS, "web-battle-mid.png"), full_page=True)
            page.locator("#bt-rematch").wait_for(state="visible", timeout=60000)
            page.wait_for_timeout(1300)
            expect = BT.battle(my_snap, friend_snap, 0)
            check(banner_result(page) == ("win" if expect["winner"] == "a" else "lose"), f"the web fight has the same winner as the Python fight ({expect['winner']})")
            check(f"in {expect['rounds']} rounds" in page.inner_text("#bt-winner"), f"same number of rounds as Python ({expect['rounds']})")
            check(page.locator("#bt-fa.ko, #bt-fb.ko").count() == 1, "the loser plays the KO animation")
            check(page.is_visible("#bt-winner"), "the winner banner is shown")
            page.screenshot(path=os.path.join(SHOTS, "web-battle-ko.png"), full_page=True)
            st = saved_state(page)
            check(st["battles"]["wins"] + st["battles"]["losses"] == 1, "the win/loss record is saved in localStorage")
            check(any("Battle vs" in e["text"] for e in st["log"]), "a summary line went into the pet's own log")
            check("Record:" in page.inner_text("#bt-record"), "the record is shown: " + page.inner_text("#bt-record")[:50])

            print("  rematch + wild username")
            page.click("#bt-rematch")
            page.wait_for_timeout(600)
            page.click("#bt-skip")
            page.locator("#bt-rematch").wait_for(state="visible", timeout=20000)
            e1 = BT.battle(my_snap, friend_snap, 1)
            check(banner_result(page) == ("win" if e1["winner"] == "a" else "lose") and f"in {e1['rounds']} rounds" in page.inner_text("#bt-winner"), "rematch is a different, deterministic fight (nonce 1) and matches Python")
            check(st["battles"]["wins"] + st["battles"]["losses"] == 1 and saved_state(page)["battles"]["wins"] + saved_state(page)["battles"]["losses"] == 2, "the rematch was recorded too")
            page.click("#bt-new")
            page.fill("#bt-user", "@Torvalds")
            page.click("#bt-wild-form button")
            page.wait_for_selector("#bt-arena:not([hidden])")
            page.click("#bt-skip")
            page.locator("#bt-rematch").wait_for(state="visible", timeout=20000)
            wild = BT.battle(my_snap, BT.wild_snapshot("torvalds", 3), 0)
            check(banner_result(page) == ("win" if wild["winner"] == "a" else "lose"), "a wild @torvalds fight matches Python")
            check("wild" in page.inner_text("#bt-sub-b") and wild["b"]["name"] in page.inner_text("#bt-name-b"), "the wild opponent is labelled")
            page.click("#bt-share")
            check("?b=GM1-" in page.input_value("#bt-shareurl") and page.is_visible("#bt-sharebox"), "Share result gives text with my challenge link")

            print("  the daily reward cap (an adult always beats a neglected baby)")
            page.click("#bt-new")
            wins0 = saved_state(page)["battles"]["wins"]
            page.fill("#bt-code", baby_code)
            page.click("#bt-code-form button")
            page.wait_for_selector("#bt-arena:not([hidden])")
            rewarded = []
            for i in range(6):
                page.click("#bt-skip")
                page.locator("#bt-rematch").wait_for(state="visible", timeout=20000)
                check(banner_result(page) == "win", f"adult beats the neglected baby (fight {i + 1})") if i in (0, 5) else None
                rewarded.append("proud" in page.inner_text("#bt-say"))
                if i < 5:
                    page.click("#bt-rematch")
                    page.wait_for_timeout(250)
            stc = saved_state(page)
            check(stc["day"]["battle_wins"] == 3 and stc["battles"]["wins"] == wins0 + 6, f"rewarded wins stop at 3 a day, all wins still count ({stc['day']['battle_wins']}, {stc['battles']['wins']} wins)")
            check(sum(rewarded) <= 3 and rewarded[-1] is False and "Bonus limit" in page.inner_text("#bt-say"), f"the 4th+ win says the bonus limit is reached ({rewarded})")
            check("0 of 3" in page.inner_text("#bt-record"), "the screen shows no bonus wins left today")

            print("  back to the pet, reload, challenge links")
            page.click("#bt-back")
            page.wait_for_selector("#play-view:not([hidden])")
            check(page.is_visible("#btn-battle") and not page.is_visible("#battle-view"), "Back returns to the pet")
            saved = saved_state(page)
            page.reload()
            page.wait_for_selector("#play-view:not([hidden])")
            page.click("#btn-battle")
            page.wait_for_selector("#battle-view:not([hidden])")
            rec = saved["battles"]
            check(f"Record: {rec['wins']} wins" in page.inner_text("#bt-record"), "the record survives a reload")
            page.click("#bt-back")
            page.wait_for_selector("#play-view:not([hidden])")
            page.goto(BASE + "?b=" + friend_code)
            page.wait_for_selector("#battle-view:not([hidden])")
            check("Zed" in page.inner_text("#bt-challenge") and page.input_value("#bt-code") == friend_code, "a ?b= challenge link opens the arena with the code filled in")
            page.goto(BASE)
            page.wait_for_selector("#play-view:not([hidden])")
            ctx5 = browser.new_context(viewport={"width": 1100, "height": 900})
            pg5 = ctx5.new_page()
            watch(pg5)
            pg5.goto(BASE + "?b=" + friend_code)
            pg5.wait_for_selector("#hatch-view:not([hidden])")
            check("challenged" in pg5.inner_text("#hatch-note"), "a challenge link before hatching explains what to do")
            pg5.fill("#in-user", "challenger1")
            pg5.click("#hatch-form button[type=submit]")
            pg5.wait_for_selector("#battle-view:not([hidden])", timeout=25000)
            check(pg5.input_value("#bt-code") == friend_code and "Zed" in pg5.inner_text("#bt-challenge"), "after hatching, the challenge is waiting in the arena")
            pg5.click("#bt-code-form button")
            pg5.wait_for_selector("#bt-arena:not([hidden])")
            pg5.click("#bt-skip")
            pg5.locator("#bt-rematch").wait_for(state="visible", timeout=20000)
            st5 = saved_state(pg5, "challenger1")
            check(st5["battles"]["wins"] + st5["battles"]["losses"] == 1, "a baby can take the challenge (and is a heavy underdog vs an adult)")
            check(banner_result(pg5) == "lose", "baby vs adult friend: the baby loses")
            ctx5.close()

            print("moods")
            st = json.loads(page.evaluate("localStorage.getItem('git-monster:v1:razakworkemail')"))
            for tag, stats in (("happy", (15, 95, 95)), ("hungry", (90, 60, 55)), ("dirty", (30, 10, 50)), ("sad", (60, 40, 15))):
                st2 = json.loads(json.dumps(st))
                st2["stats"] = {"hunger": stats[0], "cleanliness": stats[1], "happiness": stats[2]}
                page.evaluate("([k, v]) => localStorage.setItem(k, v)", ["git-monster:v1:razakworkemail", json.dumps({**st2, "last_tick": iso(datetime.now(timezone.utc) + timedelta(days=400))})])
                page.reload()
                page.wait_for_selector("#play-view:not([hidden])")
                page.wait_for_timeout(700)
                page.locator("#screen").screenshot(path=f"/tmp/web-mood-{tag}.png")
            browser_errors = list(errors)

            print("preview from a shared link (fresh browser, no saved monster)")
            ctx2 = browser.new_context(viewport={"width": 1100, "height": 900})
            pg2 = ctx2.new_page()
            watch(pg2)
            pg2.goto(url)
            pg2.wait_for_selector("#preview-view:not([hidden])")
            check(pg2.inner_text("#pname") == name1, "preview shows the shared name")
            pg2.click("#ptabs button:nth-child(2)")
            pg2.wait_for_timeout(500)
            pg2.click("#ptabs button:nth-child(4)")
            pg2.wait_for_timeout(700)
            check("Adult" in pg2.inner_text("#ptitle"), "preview tabs switch stage")
            pg2.screenshot(path=os.path.join(SHOTS, "web-share-preview.png"))
            pg2.click("#btn-adopt")
            pg2.wait_for_selector("#play-view:not([hidden])")
            wait_text(pg2, "#banner", "hatched", 15000)
            check(pg2.inner_text("#mon-name") == name1, "adopting the shared monster keeps its name")
            ctx2.close()

            print("github errors are friendly")
            ctx3 = browser.new_context(viewport={"width": 1100, "height": 900})
            pg3 = ctx3.new_page()
            watch(pg3, allow=("status of 403", "status of 404"))
            fake_github(pg3, "limit")
            pg3.goto(BASE + "?u=octocat")
            pg3.wait_for_selector("#preview-view:not([hidden])")
            pg3.click("#btn-adopt")
            wait_text(pg3, "#banner", "hatched", 15000)
            pg3.wait_for_timeout(2500)
            pg3.click("#btn-commits")
            wait_text(pg3, "#msg", "limit")
            check("60 requests" in pg3.inner_text("#msg"), "rate limit message: " + pg3.inner_text("#msg")[:100])
            pg3.unroute("https://api.github.com/**")
            fake_github(pg3, "404")
            pg3.evaluate("window.__x = 1")
            pg3.wait_for_timeout(100)
            ctx3.close()

            print("mobile")
            ctx4 = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            pg4 = ctx4.new_page()
            watch(pg4)
            fake_github(pg4)
            pg4.goto(BASE)
            pg4.wait_for_selector("#hatch-form")
            pg4.screenshot(path=os.path.join(SHOTS, "web-mobile-hatch.png"))
            pg4.fill("#in-user", "torvalds")
            pg4.fill("#in-name", "Pingu")
            pg4.tap("#hatch-form button[type=submit]")
            wait_text(pg4, "#banner", "hatched", 15000)
            pg4.wait_for_timeout(3500)
            pg4.screenshot(path=os.path.join(SHOTS, "web-mobile-play.png"), full_page=True)
            overflow = pg4.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
            check(not overflow, "no horizontal scroll on a 390px phone")
            check(pg4.inner_text("#mon-name") == "Pingu", "custom monster name is used")
            print("  mobile battle")
            pg4.tap("#btn-battle")
            pg4.wait_for_selector("#battle-view:not([hidden])")
            pg4.screenshot(path=os.path.join(SHOTS, "web-battle-mobile-setup.png"), full_page=True)
            pg4.fill("#bt-user", "octocat")
            pg4.tap("#bt-wild-form button")
            pg4.wait_for_selector("#bt-arena:not([hidden])")
            pg4.wait_for_timeout(3400)
            pg4.screenshot(path=os.path.join(SHOTS, "web-battle-mobile.png"), full_page=True)
            pg4.tap("#bt-skip")
            pg4.locator("#bt-rematch").wait_for(state="visible", timeout=20000)
            pg4.wait_for_timeout(1300)
            pg4.screenshot(path=os.path.join(SHOTS, "web-battle-mobile-ko.png"), full_page=True)
            overflow = pg4.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
            check(not overflow, "no horizontal scroll in the battle arena on a 390px phone")
            check(pixels_in(pg4, "bt-ca") > 100 and pixels_in(pg4, "bt-cb") > 100, "both monsters are drawn on the phone arena")
            ctx4.close()
            browser.close()
    finally:
        srv.terminate()
    stitch()
    print()
    if errors:
        print("CONSOLE / PAGE ERRORS:")
        for e in errors:
            print("  ", e)
    print("FAILED: " + ", ".join(problems) if problems else "all browser checks passed")
    return 1 if (problems or errors) else 0


if __name__ == "__main__":
    sys.exit(main())
