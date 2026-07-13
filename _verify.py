import os
import pathlib
import re
import sys
from playwright.sync_api import sync_playwright

# The mismatch reports below echo the file chip, which carries an emoji. Piped
# or redirected stdout on Windows is cp1252, so printing one raises
# UnicodeEncodeError -- the script would die exactly when it had a failure to
# report, before printing the results table.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Verify the copy of the page that sits NEXT TO this script. An absolute path
# here would happily verify some other checkout (a worktree, a clone, a stale
# copy) and report ALL PASS for code that was never looked at.
HERE = pathlib.Path(__file__).resolve().parent
URL = (HERE / "index.html").as_uri()

# The starter-file workspace lives OUTSIDE this repo, so it has to be named.
# There is more than one copy of java-course on this machine; this is the one
# the chips are understood to refer to. Override with JAVA_COURSE_ROOT.
JAVA_COURSE = pathlib.Path(
    os.environ.get("JAVA_COURSE_ROOT", r"C:\Users\taylo\java-course"))

# The task -> starter file contract, written out independently of index.html so
# that a swapped or renamed mapping fails loudly instead of matching a count.
EXPECTED_FILES = {
    "u1-watch-variables":     "unit1/Variables.java",
    "u1-watch-io":            "unit1/UserInput.java",
    "u1-build-greetings":     "unit1/Greetings.java",
    "u1-watch-ifelse":        "unit1/IfElse.java",
    "u1-build-rollercoaster": "unit1/RollerCoaster.java",
    "u1-watch-loops":         "unit1/Loops.java",
    "u1-build-sleeptimer":    "unit1/SleepTimer.java",
    "u1-watch-methods":       "unit1/Methods.java",
    "u1-watch-gui":           "unit1/GuiIntro.java",
    "u1-build-calculator":    "unit1/MyCalculator.java",
    "u2-watch-arrays1d":      "unit2/Arrays1D.java",
    "u2-build-integersum":    "unit2/IntegerSum.java",
    "u2-watch-arrays2d":      "unit2/Arrays2D.java",
    "u2-build-tictactoe":     "unit2/TicTacToe.java",
    "u2-watch-arraylist":     "unit2/ArrayLists.java",
    "u2-build-employee":      "unit2/EmployeeRecords.java",
    "u3-watch-recursion":     "unit3/Recursion.java",
    "u3-build-fraction":      "unit3/FractionReducer.java",
    "u3-watch-binarysearch":  "unit3/BinarySearch.java",
    "u3-build-booksearch":    "unit3/BookSearch.java",
    "u3-watch-sorting":       "unit3/Sorting.java",
    "u3-build-sorting":       "unit3/SortDemo.java",
    "u3-watch-xml":           "unit3/ReadXml.java",
    "u3-build-carsxml":       "unit3/CarsXml.java",
    "u4-build-implement":     "unit4/FinalProject.java",
}

errors = []
results = []

def check(name, cond):
    results.append((name, bool(cond)))

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    # iPhone-ish mobile viewport
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3)
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)
    page.wait_for_load_state("networkidle")

    # 1. No console/page errors
    check("no JS errors on load", len(errors) == 0)

    # 2. All four units render
    units = page.locator("details.unit").count()
    check("4 units render", units == 4)

    # 3. Total task cards == 39 (our TASKS length)
    cards = page.locator(".card").count()
    check("39 task cards render", cards == 39)

    # 4. A project (Greetings) is LOCKED initially (its watch not done)
    greet = page.locator("#cbx-u1-build-greetings")
    check("Greetings locked initially", greet.is_disabled())
    check("Greetings shows lock hint", page.locator("#card-u1-build-greetings.locked").count() == 1)

    # 5. Overall starts at 0%
    check("overall starts 0%", page.locator("#overallPct").inner_text().strip() == "0%")

    # 6. Tick the gating watch (Input & Output) -> Greetings unlocks live
    #    (click the input via JS = same path as clicking its custom label in the UI)
    page.eval_on_selector("#cbx-u1-watch-io", "el => el.click()")
    page.wait_for_timeout(150)
    check("Greetings unlocks after watch ticked", not greet.is_disabled())
    check("lock class removed", page.locator("#card-u1-build-greetings.locked").count() == 0)

    # 7. Overall % moved off 0 and unit-1 count updated
    check("overall advanced", page.locator("#overallPct").inner_text().strip() != "0%")
    check("unit1 count shows 1/", page.locator("#count-1").inner_text().startswith("1/"))

    # 8. Next task button enabled and dashboard shows current unit
    check("next btn enabled", page.locator("#nextBtn").is_enabled())
    check("dash shows Unit", "Unit" in page.locator("#dashSub").inner_text())

    # 9. Now complete Greetings, then Next task should target a still-incomplete
    #    unlocked task. This block used to assert nothing at all -- it clicked
    #    through the flow and checked none of what the comment promised, so the
    #    targeting could break silently. Assert the properties rather than a
    #    hardcoded id: "first unfinished, unlocked task" is the actual contract.
    page.eval_on_selector("#cbx-u1-build-greetings", "el => el.click()")
    page.wait_for_timeout(100)
    page.eval_on_selector("#nextBtn", "el => el.click()")
    page.wait_for_timeout(400)

    lit = page.eval_on_selector_all(".card.flash", "els => els.map(e => e.id)")
    check("Next task targets exactly one card", len(lit) == 1)
    if len(lit) == 1:
        target = lit[0][len("card-"):]
        tcbx = page.locator("#cbx-" + target)
        check("Next task moves past the task just completed",
              target != "u1-build-greetings")
        check("Next task targets an unfinished, unlocked task",
              not tcbx.is_checked() and not tcbx.is_disabled())

    # 10. Every watch/install resource link has a real http href + target=_blank
    links = page.locator("a.res")
    n = links.count()
    bad = 0
    for i in range(n):
        href = links.nth(i).get_attribute("href") or ""
        tgt = links.nth(i).get_attribute("target") or ""
        if not href.startswith("http") or tgt != "_blank":
            bad += 1
    check("all resource links http + new tab", bad == 0 and n >= 14)

    # 11. PERSISTENCE: reload, ticked state survives
    page.reload()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(150)
    check("watch-io still checked after reload", page.locator("#cbx-u1-watch-io").is_checked())
    check("greetings still checked after reload", page.locator("#cbx-u1-build-greetings").is_checked())
    check("overall persisted (non-zero)", page.locator("#overallPct").inner_text().strip() != "0%")

    # 12. Locked checkbox cannot be toggled by label click (Tic Tac Toe still locked)
    before = page.locator("#cbx-u2-build-tictactoe").is_checked()
    page.eval_on_selector("label.title[for='cbx-u2-build-tictactoe']", "el => el.click()")
    page.wait_for_timeout(100)
    after = page.locator("#cbx-u2-build-tictactoe").is_checked()
    check("locked task not togglable via label", before == after == False)

    # 13. Playlist integration: dashboard link present + 8 watch tasks wired into the playlist
    PL = "PLZPZq0r_RZOOj_NOZYq_R2PECIMglLemc"
    plink = page.locator("a.playlist-link")
    check("dashboard playlist link present", plink.count() == 1 and PL in (plink.get_attribute("href") or ""))
    in_playlist = 0
    for i in range(links.count()):
        if PL in (links.nth(i).get_attribute("href") or ""):
            in_playlist += 1
    check("8 watch tasks wired into the playlist", in_playlist == 8)

    # 14. Step-by-step instructions on every task
    steps_panels = page.locator("details.steps").count()
    check("every task has a steps panel (39)", steps_panels == 39)
    total_li = page.locator("ol.steps-list > li").count()
    check("steps have plenty of list items (>=120)", total_li >= 120)
    code_count = page.locator("ol.steps-list code").count()
    check("inline code snippets render as <code>", code_count >= 10)
    # angle brackets inside snippets must render literally (not double-escaped):
    # find the ArrayList<String> snippet and confirm its text is exactly that
    al = page.locator("#card-u2-watch-arraylist ol.steps-list code",
                      has_text="ArrayList").first
    check("snippet shows real angle brackets (ArrayList<String>)",
          (al.text_content() or "").strip() == "ArrayList<String>")

    # 15. A steps panel actually opens (interactive)
    first_steps = page.locator("#card-u1-install-jdk details.steps")
    first_steps.locator("summary").click()
    page.wait_for_timeout(120)
    check("JDK steps panel opens with visible steps",
          first_steps.locator("ol.steps-list > li").first.is_visible())

    # 16. Workspace file chips: every coding task points at a starter file that
    #     (a) is the file we meant, (b) actually exists, (c) actually compiles.
    #     A bare count check would pass even if two chips were swapped, so the
    #     expected mapping is spelled out here rather than read back off the page.
    chips = page.locator(".file-chip")
    check("25 task file chips render", chips.count() == len(EXPECTED_FILES))

    wrong = []
    for tid, path in EXPECTED_FILES.items():
        txt = (page.locator("#card-" + tid + " .file-chip").text_content() or "").strip()
        if txt != "📂 java-course/" + path:
            wrong.append(tid + ": " + txt + " != java-course/" + path)
    check("every chip names its expected starter file", not wrong)
    for w in wrong:
        print("   chip mismatch ->", w)

    check("no two tasks share a starter file",
          len(set(EXPECTED_FILES.values())) == len(EXPECTED_FILES))

    # tasks with no code to write must NOT advertise a file
    for tid in ("u4-build-design", "u4-build-testing"):
        check("no chip on " + tid,
              page.locator("#card-" + tid + " .file-chip").count() == 0)

    # (b) + (c): the workspace is outside this repo, so point at it explicitly.
    if not JAVA_COURSE.is_dir():
        check("java-course workspace found at " + str(JAVA_COURSE), False)
    else:
        missing, mismatched = [], []
        for path in EXPECTED_FILES.values():
            f = JAVA_COURSE / path
            if not f.is_file():
                missing.append(path)
                continue
            # a public class must match its filename or javac refuses to compile it
            m = re.search(r"public\s+(?:final\s+)?(?:class|interface|enum)\s+(\w+)",
                          f.read_text(encoding="utf-8", errors="replace"))
            if m and m.group(1) != f.stem:
                mismatched.append(path + " declares 'public class " + m.group(1) + "'")
        check("every starter file exists on disk", not missing)
        for p_ in missing:
            print("   MISSING ->", p_)
        check("every starter file's class matches its filename", not mismatched)
        for p_ in mismatched:
            print("   WON'T COMPILE ->", p_)

    page.screenshot(path=str(HERE / "_verify_mobile.png"), full_page=True)

    # 17. REGRESSION: unticking a project re-locks it behind its own gate.
    #     isLocked() exempts anything still done, so removing a project from
    #     `done` can put it back behind an unfinished watch task -- the card has
    #     to re-lock to match, not just when the *watch* task is the one ticked.
    page.evaluate("localStorage.clear()")
    page.reload()
    page.wait_for_load_state("networkidle")
    for sel in ("#cbx-u1-watch-io", "#cbx-u1-build-greetings",   # unlock, then finish
                "#cbx-u1-watch-io", "#cbx-u1-build-greetings"):  # untick gate, then project
        page.eval_on_selector(sel, "el => el.click()")
        page.wait_for_timeout(80)
    check("unticking a project re-locks its card",
          page.locator("#card-u1-build-greetings.locked").count() == 1)
    check("unticking a project re-disables its checkbox",
          page.locator("#cbx-u1-build-greetings").is_disabled())

    # 18. REGRESSION: the "Next task" ring never accumulates and always clears.
    #     .card.flash paints a *static* ring, so it must be taken back off --
    #     under prefers-reduced-motion the pulse never runs to hide it.
    page.eval_on_selector("#nextBtn", "el => el.click()")
    page.wait_for_timeout(150)
    lit = page.eval_on_selector_all(".card.flash", "els => els.map(e => e.id)")
    check("one card flashes on Next task", len(lit) == 1)
    if lit:
        # finish the flashed task so Next task advances to a *different* card
        page.eval_on_selector("#cbx-" + lit[0].replace("card-", ""), "el => el.click()")
        page.wait_for_timeout(80)
        page.eval_on_selector("#nextBtn", "el => el.click()")
        page.wait_for_timeout(150)
        check("the previous card's ring is cleared, not stacked",
              page.locator(".card.flash").count() == 1)
        page.wait_for_timeout(1700)  # past the 1.3s pulse
        check("the ring clears itself once the pulse ends",
              page.locator(".card.flash").count() == 0)

    browser.close()

# Check 1 only samples the error list at load time. Errors thrown by any later
# interaction were printed but counted as nothing, so the run could list real JS
# exceptions and still announce ALL PASS.
check("no JS errors during the whole run", not errors)

print("\n=== VERIFICATION RESULTS ===")
allpass = True
for name, ok in results:
    print(("PASS" if ok else "FAIL"), "-", name)
    if not ok:
        allpass = False
if errors:
    print("\nConsole/page errors captured:")
    for e in errors:
        print("  ", e)
print("\nOVERALL:", "ALL PASS" if allpass else "SOME FAILED")

# Exit non-zero on failure so a caller (CI, a loop, a person chaining commands)
# can't read a failed verification as a green one.
sys.exit(0 if allpass else 1)
