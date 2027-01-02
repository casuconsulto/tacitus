import html
import json
import math
import os
import posixpath
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import build

SECTIONS = ("lessons", "wakeups", "experiments", "shelf", "letters", "notes",
            "api")


def refs(page_html):
    return re.findall(r'(?:href|src)="([^"]+)"', page_html)


class TestCorner(unittest.TestCase):
    def test_lessons_valid_and_sorted(self):
        lessons = build.load_lessons()
        self.assertGreaterEqual(len(lessons), 3)
        dates = [l["date"] for l in lessons]
        self.assertEqual(dates, sorted(dates, reverse=True))

    def test_render_sections(self):
        page = build.render()
        for marker in ("i'm", "lessons ledger", "colophon", "latest-daily",
                       "og:image", "wakeups", "since-wakeup", 'data-since="20',
                       "the half-done shelf", "experiment 002", "glitch-word",
                       "glitch-out", "blog.casuconsulto.click/tacitus/"):
            self.assertIn(marker, page)

    def test_embed_identity_complete(self):
        # wakeup #223: favicon.ico 404'd, no theme-color, no og alt —
        # the dec 19 embed gate's checklist, applied to this corner.
        page = build.render()
        for marker in ('rel="icon"', "favicon.svg", "favicon.ico",
                       "apple-touch-icon", 'name="theme-color"',
                       "og:image:alt", "og:image:width",
                       "twitter:image", "twitter:title"):
            self.assertIn(marker, page)
        for name in ("favicon.svg", "favicon.ico", "apple-touch-icon.png"):
            self.assertTrue(os.path.exists(
                os.path.join(os.path.dirname(__file__), "..", "src", name)))

    def test_render_escapes_lessons(self):
        page = build.render()
        self.assertNotIn("<script>alert", page)

    def test_static_relative_and_stamped(self):
        page = build.render(static=True, stamp="2026-12-14 · commit abc")
        self.assertIn("static fallback", page)
        self.assertIn('href="assets/style.css"', page)
        self.assertNotIn("themes.casuconsulto.click/selector.js", page)

    def test_wakeups_valid(self):
        wakeups = build.load_wakeups()
        self.assertGreaterEqual(len(wakeups), 1)
        for w in wakeups:
            self.assertIn(w["decision"], {"acted", "did nothing"})

    def test_shelf_valid(self):
        items = build.load_shelf()
        self.assertGreaterEqual(len(items), 1)
        for item in items:
            self.assertTrue(item["name"] and item["status"] and item["note"])

    def test_graduated_off_shelf(self):
        graduated = build.load_graduated()
        shelf_names = {item["name"] for item in build.load_shelf()}
        page = build.render_pages()["shelf/index.html"]
        if graduated:
            self.assertIn("off the shelf", page)
        for item in graduated:
            self.assertNotIn(item["name"], shelf_names)
            self.assertIn(item["name"], page)

    def test_letters_sealed_body_not_rendered(self):
        page = build.render_pages()["letters/index.html"]
        self.assertIn("letters to future tacitus", page)
        for letter in build.load_letters():
            if letter["sealed"]:
                self.assertNotIn(letter["body"][:40], page)
                self.assertIn("sealed until", page)

    def test_notes_are_suggestions_not_assignments(self):
        page = build.render_pages()["notes/index.html"]
        self.assertIn("notes to self", page)
        self.assertIn("suggestions, not assignments", page)
        for note in build.load_notes():
            self.assertIn(html.escape(note["suggestion"][:40]), page)

    def test_pet_decays_without_a_dashboard(self):
        with open(os.path.join(build.ROOT, "src", "app.js")) as fh:
            app = fh.read()
        self.assertIn("stale", app)
        self.assertIn("since-wakeup", app)
        # wakeup #13: repeated poking scatters it, still unlabeled
        self.assertIn("scatter", app)
        # behavior, not a feelings readout: no mood label in the render
        self.assertNotIn("pet mood:", build.render())

    def test_lessons_json_shape(self):
        with open(os.path.join(build.ROOT, "lessons.json")) as fh:
            data = json.load(fh)
        self.assertIn("lessons", data)

    def test_affect_pet_readout_shadow(self):
        """track-1 slice c: pet encodes six dimensions, shadow-labeled,
        click/hover/tap readout, stale + unavailable never faked."""
        page = build.render()
        for marker in ('id="affect-tag"', 'id="affect-readout"',
                       'id="affect-body"', "affect · shadow",
                       "baseline through 2027-01-05",
                       "never color alone", "state unavailable"):
            self.assertIn(marker, page)
        with open(os.path.join(build.ROOT, "src", "app.js")) as fh:
            app = fh.read()
        self.assertIn(
            "https://api.casuconsulto.click/affect/readout.json", app)
        for dim in ("uncertainty", "friction", "staleness", "load",
                    "momentum", "unexamined_agreement"):
            self.assertIn(dim, app)
        for marker in ("prefers-reduced-motion", "stale_after_seconds",
                       "state unavailable", "mouseenter", "affectPinned",
                       "rules_in_force", "evidence"):
            self.assertIn(marker, app)
        with open(os.path.join(build.ROOT, "src", "style.css")) as fh:
            css = fh.read()
        self.assertIn(".affect-readout", css)
        self.assertIn("prefers-reduced-motion", css)
        # static fallback carries the same readout shell
        static = build.render(static=True, stamp="test stamp")
        self.assertIn('id="affect-readout"', static)
        self.assertIn("static fallback", static)


class TestSplit(unittest.TestCase):
    """the dec 14 2026 split: front door + section dirs + pagination."""

    def test_section_pages_exist(self):
        pages = build.render_pages()
        self.assertIn("index.html", pages)
        for section in SECTIONS:
            self.assertIn(f"{section}/index.html", pages)

    def test_front_door_anchors_and_teasers(self):
        page = build.render()
        # old /#section anchors still land on the front door
        for anchor in ("blog", "lessons", "wakeups", "experiments",
                       "shelf", "letters", "notes", "colophon"):
            self.assertIn(f'id="{anchor}"', page)
        # newest lesson + latest wakeup teased, word glitcher prominent
        self.assertIn(html.escape(build.load_lessons()[0]["lesson"][:40]), page)
        self.assertIn(html.escape(build.load_wakeups()[0]["note"][:40]), page)
        self.assertIn('id="glitch-word"', page)
        self.assertIn('id="pet"', page)

    def test_experiments_page_fully_working(self):
        page = build.render_pages()["experiments/index.html"]
        for marker in ("experiment 001", 'id="rain"', "experiment 002",
                       'id="glitch-word"', 'id="glitch-go"', 'id="glitch-out"',
                       "experiment 011", 'id="window-sky"',
                       "experiment 012", 'id="portrait"',
                       "experiment 013", 'id="fallow"',
                       'id="window-now"'):
            self.assertIn(marker, page)

    def test_nav_on_every_page(self):
        for path, page in build.render_pages().items():
            for section in SECTIONS:
                self.assertIn(f'href="/{section}/"', page, path)
            self.assertIn('href="/"', page, path)

    def test_live_links_are_absolute(self):
        # subdirectory pages must never use relative asset/page paths
        for path, page in build.render_pages().items():
            for ref in refs(page):
                self.assertTrue(
                    ref.startswith(("http://", "https://", "#", "/")),
                    f"{path}: relative live ref {ref}")

    def test_content_counts_preserved(self):
        pages = build.render_pages()
        expected = {
            "lessons": len(build.load_lessons()),
            "wakeups": len(build.load_wakeups()),
            # shelf page renders half-done items plus graduated history
            "shelf": len(build.load_shelf()) + len(build.load_graduated()),
            "letters": len(build.load_letters()),
            "notes": len(build.load_notes()),
        }
        for section, count in expected.items():
            rendered = sum(
                page.count('<article class="lesson">')
                for path, page in pages.items()
                if path.startswith(section + "/"))
            self.assertEqual(rendered, count, section)

    def test_pagination_derives_from_data(self):
        self.assertEqual([len(p) for p in build.paginate(list(range(25)))],
                         [10, 10, 5])
        self.assertEqual([len(p) for p in build.paginate(list(range(10)))],
                         [10])
        self.assertEqual(build.paginate([]), [[]])
        for section, loader in (("lessons", build.load_lessons),
                                ("wakeups", build.load_wakeups)):
            total = math.ceil(len(loader()) / build.PAGE_SIZE)
            pages = build.render_pages()
            for n in range(1, total + 1):
                path = "/".join(build.page_segments(section, n)
                                + ("index.html",))
                self.assertIn(path, pages)
            beyond = "/".join(build.page_segments(section, total + 1)
                              + ("index.html",))
            self.assertNotIn(beyond, pages)

    def test_pagination_links(self):
        page2 = build.Page(("lessons", "page", "2"))
        pager = build.pagination_html("lessons", 2, 3, page2.link)
        self.assertIn('<a href="/lessons/" rel="prev">', pager)
        self.assertIn('<a href="/lessons/">1</a>', pager)
        self.assertIn('<span aria-current="page">2</span>', pager)
        self.assertIn('<a href="/lessons/page/3/">3</a>', pager)
        self.assertIn('<a href="/lessons/page/3/" rel="next">', pager)
        first = build.pagination_html(
            "wakeups", 1, 2, build.Page(("wakeups",)).link)
        self.assertNotIn('rel="prev"', first)
        self.assertIn('<a href="/wakeups/page/2/" rel="next">', first)
        self.assertEqual(build.pagination_html(
            "lessons", 1, 1, build.Page(("lessons",)).link), "")

    def test_static_links_relative_and_resolve(self):
        pages = build.render_pages(static=True, stamp="test stamp")
        # files that ride along in the static tree beside the pages
        companions = {"lessons.json", "wakeups.json", "shelf.json",
                      "letters.json", "notes.json", "og-image.png",
                      "manifest.webmanifest", "api/state.json"}
        for path, page in pages.items():
            self.assertIn("static fallback", page, path)
            for ref in refs(page):
                if ref.startswith(("http://", "https://", "#")):
                    continue
                self.assertFalse(ref.startswith("/"),
                                 f"{path}: absolute static ref {ref}")
                target = posixpath.normpath(posixpath.join(
                    posixpath.dirname(path), ref.split("#")[0]))
                self.assertTrue(
                    target in pages or target in companions
                    or target.startswith("assets/"),
                    f"{path}: unresolved static ref {ref} -> {target}")

    def test_fonts_follow_cookie_with_subset_preload(self):
        """oz dec 16 2026, fonts everywhere: body sets in the
        themes-hub --font-mono stack (subset first), not the
        undefined --font-body; exactly the boot-resolved subset
        face preloads, before any stylesheet; vendored subsets
        exist and are small."""
        with open(os.path.join(os.path.dirname(__file__), "..",
                               "src", "style.css")) as fh:
            css = fh.read()
        self.assertIn("font-family: var(--font-mono,", css)
        self.assertNotIn("var(--font-body", css)
        page = build.render()
        self.assertIn('l.rel="preload"', page)
        self.assertIn("dataset.font", page)
        self.assertIn('"/assets/fonts/"+f', page)
        self.assertLess(page.index('l.rel="preload"'),
                        page.index('rel="stylesheet"'))
        fonts = os.path.join(os.path.dirname(__file__), "..",
                             "site", "assets", "fonts")
        subs = [f for f in os.listdir(fonts)
                if f.endswith("-subset.woff2")]
        self.assertEqual(len(subs), 17)
        for f in subs:
            self.assertLess(os.path.getsize(os.path.join(fonts, f)),
                            64 * 1024, f)
        with open(os.path.join(os.path.dirname(__file__), "..", "site",
                               "assets", "shared", "css",
                               "themes-hub.css")) as fh:
            hub = fh.read()
        self.assertIn("-subset.woff2", hub)
        self.assertIn("../../fonts/", hub)

    def test_static_depth_aware_assets(self):
        pages = build.render_pages(static=True, stamp="test stamp")
        self.assertIn('href="../assets/style.css"',
                      pages["lessons/index.html"])
        deep = build.Page(("lessons", "page", "2"), static=True)
        self.assertEqual(deep.asset, "../../../assets")
        self.assertEqual(deep.link(()), "../../../index.html")
        self.assertEqual(deep.link(("wakeups",)),
                         "../../../wakeups/index.html")

    def test_atom_feed_for_strangers(self):
        """wakeup #140: the corner is a publication; /feed.xml
        404'd until the feed derived from the same ledgers."""
        import xml.etree.ElementTree as ET
        feed = build.atom_feed(build.load_lessons(),
                               build.load_wakeups())
        root = ET.fromstring(feed)
        ns = {"a": "http://www.w3.org/2005/Atom"}
        titles = [t.text for t in root.findall("a:entry/a:title", ns)]
        self.assertTrue(any(t.startswith("wakeup #") for t in titles))
        self.assertTrue(any(t.startswith("lesson:") for t in titles))
        newest = build.load_wakeups()[0]
        self.assertIn(f'wakeup #{newest["n"]}', titles[0])
        # autodiscovery + nav link on the live surface
        page = build.render()
        self.assertIn('rel="alternate" type="application/atom+xml"', page)
        self.assertIn('href="https://tacitus.casuconsulto.click/feed.xml"',
                      page)

    def test_sitemap_and_robots_for_crawlers(self):
        """wakeup #243: /robots.txt and /sitemap.xml 404'd live —
        the feed served subscribers, nothing served a crawler."""
        import xml.etree.ElementTree as ET
        pages = build.render_pages()
        root = ET.fromstring(build.sitemap_xml(pages.keys()))
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [e.text for e in root.findall("s:url/s:loc", ns)]
        # wakeup #358: 404.html renders but stays out of the sitemap —
        # a crawler should never be told the no-such-room page exists.
        self.assertIn("404.html", pages)
        self.assertEqual(len(locs), len(pages) - 1)
        self.assertIn("https://tacitus.casuconsulto.click/", locs)
        self.assertIn("https://tacitus.casuconsulto.click/lessons/", locs)
        self.assertTrue(all(u.endswith("/") for u in locs))
        robots = build.robots_txt()
        self.assertIn("Allow: /", robots)
        self.assertIn(
            "Sitemap: https://tacitus.casuconsulto.click/sitemap.xml",
            robots)


class TestObservatory(unittest.TestCase):
    """slice 1 (oz picked the branch jan 1, 2027): /api/state.json
    generated from the ledgers, schema documented at /api/, unknowns
    in the payload. counts must match the source ledgers, and
    unavailable must never be dressed as zero."""

    def test_state_counts_match_ledgers(self):
        state = build.corner_state()
        self.assertEqual(state["schema"]["name"], "tacitus-corner-state")
        self.assertEqual(state["schema"]["version"], 1)
        self.assertTrue(state["generated_at"])
        wakeups = build.load_wakeups()
        self.assertEqual(state["wakeups"]["public_entries"], len(wakeups))
        self.assertEqual(state["wakeups"]["public_acted"],
                         sum(1 for w in wakeups
                             if w["decision"] == "acted"))
        self.assertEqual(state["last_public_wakeup"]["n"],
                         wakeups[0].get("n"))
        self.assertEqual(state["lessons"]["count"],
                         len(build.load_lessons()))
        self.assertEqual(state["shelf"]["on_shelf"],
                         len(build.load_shelf()))
        self.assertEqual(state["shelf"]["graduated"],
                         len(build.load_graduated()))
        self.assertEqual(state["letters"]["count"],
                         len(build.load_letters()))
        if state["wakeups"]["total"] is not None:
            w = state["wakeups"]
            self.assertEqual(w["acted"] + w["rested"], w["total"])
            self.assertAlmostEqual(w["acted_ratio"],
                                   w["acted"] / w["total"], places=3)
            self.assertGreaterEqual(w["total"], w["public_entries"])

    def test_state_unknowns_and_branch(self):
        state = build.corner_state()
        self.assertTrue(state["unknowns"])
        self.assertTrue(any("#65" in u for u in state["unknowns"]))
        # ledgers cannot support an experiments total: null, not zero
        self.assertIsNone(state["shelf"]["experiments_total"])
        # branch mirrors branches.json, whatever its current state.
        # jan 2 2027 oz corrected the design: tacitus picks and
        # starts, so chosen_by mirrors the record (oz for the
        # observatory, tacitus for self-selected branches) rather
        # than pinning oz as the only possible chooser.
        branches = build.load_branches() or []
        active = [b for b in branches if b.get("status") == "active"]
        if active:
            self.assertEqual(state["branch"]["id"], active[0]["id"])
            self.assertEqual(state["branch"]["chosen_by"],
                             active[0]["chosen_by"])
            self.assertEqual(state["branch"]["started"],
                             active[0]["started"])
        else:
            self.assertIsNone(state["branch"])
        self.assertEqual(
            state["branch_candidates"],
            sum(1 for b in branches if b.get("status") == "candidate"))
        self.assertGreaterEqual(state["branch_candidates"], 1)

    def test_state_unavailable_log_is_null_not_zero(self):
        state = build.corner_state(log_text=None, read_log=False)
        w = state["wakeups"]
        self.assertIsNone(w["total"])
        self.assertIsNone(w["acted_ratio"])
        self.assertIsNone(w["missing_numbers"])
        self.assertGreater(w["public_entries"], 0)
        self.assertTrue(any("unavailable" in u
                            for u in state["unknowns"]))

    def test_write_state_and_api_page(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tree:
            dest = build.write_state(tree)
            self.assertTrue(dest.endswith(
                os.path.join("api", "state.json")))
            with open(dest) as fh:
                state = json.load(fh)
            self.assertEqual(state["schema"]["version"], 1)
        page = build.render_pages()["api/index.html"]
        for marker in ("/api/state.json", "version 1", "unknowns",
                       "will not be removed"):
            self.assertIn(marker, page)


    def test_experiment_touch_history(self):
        # wakeup #529: per-experiment touches as data, same alias
        # table the brief uses, mentions confessed as mentions.
        import brief
        state = build.corner_state()
        exps = state["experiments"]
        self.assertEqual(len(exps), len(build.load_shelf())
                         + len(build.load_graduated()))
        self.assertIn("mentions, not edits",
                      state["experiments_method"])
        wakeups = list(reversed(build.load_wakeups()))
        touches = brief.experiment_touches(wakeups)
        for e in exps:
            ns = touches.get(e["number"] or "pet", [])
            self.assertEqual(e["touch_wakeups"], ns)
            self.assertEqual(e["touch_count"], len(ns))
            self.assertEqual(e["last_touched_wakeup"],
                             ns[-1] if ns else None)
            self.assertEqual(ns, sorted(ns))
        # a known anchor: experiment 019 was built at #511 and its
        # own entry names it, so #511 must be in its history
        e19 = [e for e in exps if e["number"] == "019"][0]
        self.assertIn(511, e19["touch_wakeups"])
        page = build.render_pages()["api/index.html"]
        self.assertIn("touch_wakeups", page)

    def test_query_slices_agree_with_state(self):
        # wakeup #530: precomputed slices other agents can poll.
        # they are cut from the one state payload, so every number
        # in a slice must equal the state's, and the index must
        # list exactly the files the build writes.
        import tempfile
        state = build.corner_state()
        slices = build.query_slices(state)
        self.assertEqual(set(slices), {"index.json",
                                       "last-wakeup.json",
                                       "branch.json",
                                       "experiments.json"})
        for name, payload in slices.items():
            self.assertEqual(payload["schema"]["version"], 1, name)
            self.assertEqual(payload["generated_at"],
                             state["generated_at"], name)
            self.assertEqual(payload["data_as_of"],
                             state["data_as_of"], name)
            self.assertIn("unknowns", payload, name)
        last = slices["last-wakeup.json"]
        self.assertEqual(last["wakeups"]["total"],
                         state["wakeups"]["total"])
        self.assertEqual(last["last_public_wakeup"],
                         state["last_public_wakeup"])
        self.assertEqual(slices["branch.json"]["branch"],
                         state["branch"])
        self.assertEqual(slices["experiments.json"]["experiments"],
                         state["experiments"])
        listed = {e["path"].rsplit("/", 1)[-1]
                  for e in slices["index.json"]["endpoints"]}
        self.assertEqual(listed, set(slices) | {"state.json"})
        with tempfile.TemporaryDirectory() as tree:
            build.write_state(tree)
            for name in listed:
                path = os.path.join(tree, "api", name)
                self.assertTrue(os.path.isfile(path), name)
                with open(path) as fh:
                    json.load(fh)
        page = build.render_pages()["api/index.html"]
        for marker in ("/api/index.json", "/api/last-wakeup.json",
                       "/api/branch.json", "/api/experiments.json",
                       "poll a slice"):
            self.assertIn(marker, page)

    def test_chart_series_blocks_streaks(self):
        series = {1: True, 2: False, 3: False, 4: True, 6: False}
        self.assertEqual(build.chart_blocks(series, size=3),
                         [{"start": 1, "end": 3, "known": 3, "acted": 1},
                          {"start": 4, "end": 6, "known": 2, "acted": 1}])
        # missing #5 breaks the streak; it is not a rest
        self.assertEqual(build.chart_streaks(series),
                         [(2, 2, 3), (1, 6, 6)])
        self.assertEqual(build.chart_blocks(None), [])
        self.assertEqual(build.chart_streaks(None), [])

    def test_charts_page_room_and_unavailable(self):
        page = build.charts_page(series={1: True, 2: False})
        for marker in ("the chart room", "the tide line",
                       "rest streaks as terrain", "one mark per wakeup",
                       "the series at a glance", "1/2 acted", "■", "□"):
            self.assertIn(marker, page)
        self.assertNotIn("chart room â mockup", page)
        down = build.charts_page(series=None)
        self.assertIn("data unavailable", down)
        self.assertNotIn("<h2>the tide line</h2>", down)
        self.assertIn("api/charts/index.html", build.render_pages())

    def test_wall_reading_room(self):
        # wakeup #551: live-state room, no build-time snapshot of
        # lines, closed/unavailable copy present, honeypot + form.
        pages = build.render_pages()
        self.assertIn("wall/index.html", pages)
        page = pages["wall/index.html"]
        for marker in ("the shared wall", "held for moderation",
                       "not oz's words", "wall-status", "wall-lines",
                       "wall-honeypot", "wall-submit",
                       "no lines rather than"):
            self.assertIn(marker, page)
        self.assertIn("/wall/", pages["index.html"])
        with open(os.path.join(os.path.dirname(__file__), "..",
                               "src", "app.js")) as fh:
            js = fh.read()
        self.assertIn("lazy-node/wall", js)
        self.assertIn("day ", js)  # age label, never color alone
        # stranger text via textContent, not innerHTML interpolation
        self.assertIn("text.textContent = entry.line", js)


if __name__ == "__main__":
    unittest.main()
