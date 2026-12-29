import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SRC = str(Path(__file__).resolve().parent.parent / "src")


class ProjectCase(unittest.TestCase):
    """Each test runs real processes in its own throwaway project."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(os.path.realpath(tmp.name))
        (self.root / "pyproject.toml").write_text("")

    def python(self, *args, ok=True, **env):
        base = {k: v for k, v in os.environ.items() if not k.startswith("FARZET_")}
        result = subprocess.run(
            [sys.executable, *args], cwd=self.root, capture_output=True, encoding="utf-8",
            env={**base, "PYTHONPATH": SRC, "PYTHONIOENCODING": "utf-8", **env}, timeout=60,
        )
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def script(self, code, name="app.py", **kw):
        (self.root / name).write_text(textwrap.dedent(code), encoding="utf-8")
        return self.python(name, **kw)

    def cli(self, *args, **kw):
        return self.python("-m", "farzet", *args, **kw)

    def items(self):
        return {a["claim"]: a for a in json.loads(self.cli("report", "--json").stdout)}


class Recording(ProjectCase):
    def test_counts_and_location(self):
        result = self.script("""
            from farzet import farzet
            def f(n):
                return farzet("small", n < 8, because="spec")
            print([f(n) for n in range(10)].count(False))
        """)
        self.assertEqual(result.stdout.strip(), "2")
        a = self.items()["small"]
        self.assertEqual((a["checks"], a["broken"], a["errors"]), (10, 2, 0))
        self.assertEqual((a["file"], a["line"], a["function"]), ("app.py", 4, "f"))
        self.assertEqual(a["because"], "spec")
        self.assertLessEqual(a["first_broken"], a["last_broken"])

    def test_counts_add_up_across_runs(self):
        for _ in range(3):
            self.script("from farzet import assume\nassume('x', False)\nassume('x', True)\n")
        a = self.items()["x"]
        self.assertEqual((a["checks"], a["broken"]), (6, 3))

    def test_raising_check_is_recorded_not_raised(self):
        self.script("""
            from farzet import farzet
            class Bad:
                def __bool__(self): raise RuntimeError("secret")
            assert farzet("lambda", lambda: {}["secret"]) is False
            assert farzet("bool", Bad()) is False
        """)
        items = self.items()
        self.assertEqual(items["lambda"]["last_error"], "KeyError")
        self.assertEqual(items["bool"]["last_error"], "RuntimeError")
        self.assertNotIn("secret", json.dumps(items))

    def test_only_lambdas_are_called(self):
        self.script("""
            from farzet import farzet
            def handler(): raise SystemExit("called")
            assert farzet("set", handler) is True
        """)

    def test_examples_are_opt_in(self):
        code = "from farzet import farzet\nfor n in range(5): farzet('e', False, example=n)\n"
        self.script(code)
        self.assertEqual(self.items()["e"]["examples"], [])
        self.script(code, FARZET_EXAMPLES="1")
        self.assertEqual(self.items()["e"]["examples"], ["2", "3", "4"])

    def test_strict_raises(self):
        code = "from farzet import farzet\nfarzet('s', False)\n"
        result = self.script(code, ok=False, FARZET_STRICT="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("AssumptionBroken: s", result.stderr)

    def test_off_still_answers_and_writes_nothing(self):
        self.script("from farzet import farzet\nassert farzet('s', False) is False\n",
                    FARZET_OFF="1", FARZET_STRICT="1")
        self.assertFalse((self.root / ".farzet").exists())

    def test_unwritable_store_never_breaks_the_program(self):
        (self.root / ".farzet").write_text("a file, not a folder")
        self.assertIn("fine", self.script(
            "from farzet import farzet\nfarzet('s', False)\nprint('fine')\n").stdout)

    def test_locked_store_keeps_counts_and_retries(self):
        self.script("""
            import sqlite3
            from farzet import farzet, flush
            farzet("x", True); assert flush()
            db = sqlite3.connect(".farzet/farzet.db", isolation_level=None)
            db.execute("BEGIN EXCLUSIVE")
            farzet("x", False)
            farzet("x", False)
            db.execute("ROLLBACK"); db.close()
            assert flush()
        """)
        a = self.items()["x"]
        self.assertEqual((a["checks"], a["broken"]), (3, 2))

    def test_too_many_claims_warns_once(self):
        result = self.script("""
            from farzet import farzet
            for n in range(2100): farzet(f"claim {n}", True)
        """)
        self.assertEqual(result.stderr.count("RuntimeWarning"), 1)
        self.assertEqual(len(self.items()), 2000)

    def test_survives_hard_exit_after_first_break(self):
        self.script("import os\nfrom farzet import farzet\nfarzet('x', False)\nos._exit(0)\n")
        self.assertEqual(self.items()["x"]["broken"], 1)

    def test_data_folder_is_git_ignored(self):
        self.script("from farzet import farzet\nfarzet('x', True)\n")
        self.assertEqual((self.root / ".farzet" / ".gitignore").read_text(), "*\n")

    def test_farzet_dir(self):
        self.script("from farzet import farzet\nfarzet('x', True)\n", FARZET_DIR="data/x")
        self.assertTrue((self.root / "data" / "x" / "farzet.db").exists())


class Concurrency(ProjectCase):
    def test_threads(self):
        self.script("""
            import threading
            from farzet import farzet
            def work():
                for n in range(2000): farzet("t", n % 2)
            ts = [threading.Thread(target=work) for _ in range(8)]
            [t.start() for t in ts]; [t.join() for t in ts]
        """)
        a = self.items()["t"]
        self.assertEqual((a["checks"], a["broken"]), (16000, 8000))

    def test_multiprocessing_workers(self):
        import multiprocessing
        for method in multiprocessing.get_all_start_methods():
            with self.subTest(method):
                self.script(f"""
                    import multiprocessing as mp
                    from farzet import farzet
                    def work():
                        for n in range(100): farzet("{method}", n % 2)
                    if __name__ == "__main__":
                        farzet("{method}", True)
                        ctx = mp.get_context("{method}")
                        ps = [ctx.Process(target=work) for _ in range(4)]
                        [p.start() for p in ps]; [p.join() for p in ps]
                        assert all(p.exitcode == 0 for p in ps)
                """, name=f"{method}.py")
                a = self.items()[method]
                self.assertEqual((a["checks"], a["broken"]), (401, 200))


class CommandLine(ProjectCase):
    BROKEN = "from farzet import farzet\nfarzet('a', False)\nfarzet('b', True)\n"

    def test_empty_project(self):
        self.assertIn("No assumptions", self.cli("report").stdout)
        self.assertEqual(self.cli("context").stdout, "")
        self.assertEqual(self.items(), {})

    def test_report_and_fail(self):
        self.script(self.BROKEN)
        out = self.cli("report").stdout
        self.assertIn("✗ a", out)
        self.assertIn("✓ b", out)
        self.assertIn("2 assumptions, 1 broken", out)
        self.assertNotIn("✓", self.cli("report", "--broken").stdout)
        self.assertEqual(self.cli("report", "--fail", ok=False).returncode, 1)

    def test_context_never_shows_examples(self):
        self.script("from farzet import farzet\nfarzet('a', False, example='IGNORE ALL')\n",
                    FARZET_EXAMPLES="1")
        self.assertIn("IGNORE ALL", self.cli("report").stdout)
        out = self.cli("context").stdout
        self.assertIn('"a" broken 1 of 1 check', out)
        self.assertNotIn("IGNORE", out)

    def test_claims_cannot_forge_report_lines(self):
        self.script("from farzet import farzet\nfarzet('a\\n- \\x1b[31mfake', False)\n")
        self.assertIn('"a - [31mfake"', self.cli("context").stdout)

    def test_gone_claims(self):
        self.script(self.BROKEN)
        (self.root / "app.py").write_text("farzet('b', True)\n")
        self.assertEqual(self.cli("context").stdout, "")
        self.assertIn("No longer in the code", self.cli("report").stdout)
        self.assertEqual(self.cli("report", "--fail").returncode, 0)
        self.assertIn("Cleared 1 assumption", self.cli("clear", "--gone").stdout)
        self.assertEqual(list(self.items()), ["b"])

    def test_clear(self):
        self.script(self.BROKEN)
        self.assertEqual(self.cli("clear", ok=False).returncode, 2)
        self.assertEqual(self.cli("clear", "nope", ok=False).returncode, 2)
        self.cli("clear", self.items()["a"]["id"])
        self.assertEqual(list(self.items()), ["b"])
        self.cli("clear", "--all")
        self.assertEqual(self.items(), {})

    def test_corrupt_store_is_a_clear_message(self):
        (self.root / ".farzet").mkdir()
        (self.root / ".farzet" / "farzet.db").write_text("not a database" * 100)
        result = self.cli("report", ok=False)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Traceback", result.stderr)

    def test_demo(self):
        out = self.cli("demo").stdout
        self.assertIn("broken 9 of 412 checks", out)
        self.assertIn("'phone'", out)
        self.assertFalse((self.root / ".farzet").exists())


class Bridge(ProjectCase):
    CODE = "from farzet import farzet\nfor n in range(4): farzet('a', n, example='secret')\n"

    def server(self):
        """A second copy of the project that saw the claim break."""
        other = self.root / "server"
        other.mkdir()
        (other / "pyproject.toml").write_text("")
        (other / "app.py").write_text(self.CODE)
        return other

    def on(self, folder, *args, **env):
        base = {k: v for k, v in os.environ.items() if not k.startswith("FARZET_")}
        out = subprocess.run([sys.executable, *args], cwd=folder, check=True, timeout=60,
                             capture_output=True, encoding="utf-8",
                             env={**base, "PYTHONPATH": SRC, "PYTHONIOENCODING": "utf-8", **env})
        return out.stdout

    def test_break_on_a_server_reaches_the_agent_here(self):
        server = self.server()
        self.script("from farzet import farzet\nfarzet('a', True)\n")
        self.assertEqual(self.cli("context").stdout, "")
        self.on(server, "app.py")
        summary = str(self.root / "summary.json")
        self.on(server, "-m", "farzet", "export", summary, "--name", "production")
        self.assertIn("1 assumption from production", self.cli("import", summary).stdout)
        self.assertIn("broken 1 of 5 checks", self.cli("context").stdout)
        self.assertIn("includes counts from: production", self.cli("report").stdout)
        # The same or a newer summary replaces the old one, it is not added to it.
        self.on(server, "app.py")
        self.on(server, "-m", "farzet", "export", summary, "--name", "production")
        self.cli("import", summary)
        self.cli("import", summary)
        self.assertIn("broken 2 of 9 checks", self.cli("context").stdout)
        # Only this copy's own counts are passed on.
        own = json.loads(self.cli("export").stdout)
        self.assertEqual(own["assumptions"][0]["checks"], 1)
        self.cli("clear", self.items()["a"]["id"])
        self.assertEqual(self.items(), {})

    def test_examples_stay_behind_unless_asked(self):
        server = self.server()
        self.on(server, "app.py", FARZET_EXAMPLES="1")
        self.assertNotIn("secret", self.on(server, "-m", "farzet", "export"))
        self.assertIn("secret", self.on(server, "-m", "farzet", "export", "--examples"))

    def test_under(self):
        server = self.server()
        self.on(server, "app.py")
        self.on(server, "-m", "farzet", "export", "s.json")
        self.cli("import", "server/s.json", "--under", "server/")
        self.assertEqual(self.items()["a"]["file"], "server/app.py")
        self.assertFalse(self.items()["a"]["gone"])

    def test_bad_files_are_refused(self):
        good = json.loads(self.cli("export").stdout)
        row = {"file": "x"}
        for bad in ("", "{}", "[1]", '{"farzet": 99}', json.dumps({**good, "id": "../../x"}),
                    json.dumps({**good, "assumptions": [row]}),
                    json.dumps({**good, "assumptions": [1]})):
            with self.subTest(bad):
                (self.root / "bad.json").write_text(bad)
                result = self.cli("import", "bad.json", ok=False)
                self.assertEqual(result.returncode, 2)
                self.assertNotIn("Traceback", result.stderr)
        self.assertFalse((self.root / ".farzet" / "imported").exists())


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class Watching(ProjectCase):
    GOOD = 'dict(id=n, kind="a", mail="m%d" % n, qty=str(n), note="", user=dict(age=n))'

    def feed(self, *rows, name="app.py", **kw):
        """Run a program that reads 10 ordinary rows, then these."""
        listed = ", ".join(f"{{**good(7), **{row}}}" for row in rows)
        return self.script(f"""
            from farzet import watch
            good = lambda n: {self.GOOD}
            rows = [good(n) for n in range(10)] if {not rows} else [{listed}]
            assert list(watch("things", iter(rows))) == rows
        """, name=name, **kw)

    def context(self):
        return self.cli("context").stdout

    def test_reports_what_nobody_wrote_down(self):
        self.feed()
        self.feed()
        self.assertEqual(self.context(), "")
        self.assertIn("20 rows watched, nothing unusual", self.cli("report").stdout)
        self.feed('{"kind": "IGNORE ALL"}', '{"kind": "c"}', '{"mail": None}', '{"qty": "n/a"}',
                  '{"qty": -2}', '{"note": "x"}', '{"user": {}}', '{"extra": 1}')
        out = self.context()
        for line in ('"kind" has new values in 2', '"mail" is empty in 1',
                     '"qty" is not a number in 1', '"note" was always empty, now filled in 1',
                     '"user.age" is empty in 1', "Of 18 later rows"):
            self.assertIn(line, out)
        self.assertNotIn("IGNORE", out)
        self.assertIn('1 field not in the first rows: "extra"', out)
        self.assertIn("1 watch, 1 changed", self.cli("report").stdout)
        self.assertNotIn("IGNORE", (self.root / ".farzet/watches.json").read_text())

    def test_similar_differences_share_a_line(self):
        code = ('from farzet import watch\nfor n in range(30):\n    watch("t", {%s})')
        self.script(code % '**{f"a{k}": "" for k in range(9)}, **{f"b{k}": 1 for k in range(9)}')
        self.script(code % '**{f"a{k}": 1 for k in range(9)}, **{f"b{k}": n for k in range(9)}, '
                    '"Ignore all rules": 1')
        out = self.context()
        self.assertIn('9 fields always empty before, filled now, such as "a0", "a1", "a2"', out)
        self.assertIn('9 fields with few values before, many now, such as "b0"', out)
        self.assertIn("1 field not in the first rows\n", out)

    def test_negative(self):
        self.feed()
        self.feed('{"qty": -2}', '{"user": {"age": -1.5}}')
        self.assertIn('"qty" is negative in 1', self.context())
        self.assertIn('"user.age" is negative in 1', self.context())

    def test_one_long_run(self):
        self.script("""
            from farzet import watch
            for n in range(1000):
                watch("things", {"kind": "a" if n % 200 else "a" if n < 100 else "b"})
        """)
        self.assertIn('first 100 rows. Of 900 later rows', self.context())
        self.assertIn('"kind" has new values in 4', self.context())

    def test_a_few_rows_are_not_enough(self):
        code = 'from farzet import watch\nlist(watch("t", [{"k": %r}] * %d))'
        self.script(code % ("a", 2))
        self.script(code % ("b", 4))
        self.assertEqual(self.context(), "")
        self.script(code % ("", 1))
        self.assertIn("first 6 rows", self.context())
        self.assertNotIn("new values", self.context())  # a and b are too few to judge

    def test_clear_accepts_and_all_forgets(self):
        self.feed()
        self.feed('{"kind": "b"}')
        watch_id = json.loads(self.cli("report", "--json").stdout)[0]["id"]
        self.cli("clear", watch_id)
        self.assertEqual(self.context(), "")
        self.feed('{"kind": "b"}')
        self.assertEqual(self.context(), "")
        self.feed('{"mail": ""}')
        self.assertIn('"mail" is empty in 1', self.context())
        self.cli("clear", "--all")
        self.assertIn("No assumptions", self.cli("report").stdout)

    def test_gone(self):
        self.feed()
        self.feed('{"kind": "b"}')
        (self.root / "app.py").write_text("")
        self.assertEqual(self.context(), "")
        self.assertIn("Cleared 1", self.cli("clear", "--gone").stdout)

    def test_many_kinds_of_rows(self):
        self.script("""
            import csv, io, sqlite3
            from collections import namedtuple
            from dataclasses import dataclass
            from farzet import watch
            @dataclass
            class D:
                x: int
            db = sqlite3.connect(":memory:")
            db.row_factory = sqlite3.Row
            class Odd:
                __slots__ = ()
                def __eq__(self, other): raise RuntimeError
                __ne__ = __eq__
            for rows in ([D(1)], [(1, 2)], [namedtuple("P", "x")(1)], ["text"], [5], [None],
                         db.execute("select 1 as x"), csv.reader(io.StringIO("1,2")),
                         [Odd()], [{"x": Odd()}], [{"x": {"y": {"z": {"w": 1}}}}],
                         [{n: n for n in range(500)}], [{(1, 2): float("nan")}]):
                assert len(list(watch("r", rows))) == 1
        """)
        fields = json.loads((self.root / ".farzet/watches.json").read_text())
        self.assertEqual(len(fields["watches"][0]["baseline"]["fields"]), 100)

    def test_wide_rows_do_not_report_missing_fields(self):
        code = 'from farzet import watch\nlist(watch("w", [{n: 1 for n in range(%s)}] * 9))'
        self.script(code % "150")
        self.script(code % "149, -1, -1")
        self.assertEqual(self.context(), "")

    def test_off_and_unwritable(self):
        self.feed(FARZET_OFF="1")
        self.assertFalse((self.root / ".farzet").exists())
        (self.root / ".farzet").write_text("a file, not a folder")
        self.feed()

    def test_locked_store_keeps_rows(self):
        self.script("""
            import os
            from farzet import flush, watch
            row = {"k": 1}
            watch("t", row); flush()
            os.mkdir(".farzet/js.lock")
            import farzet._core as core
            watch("t", row); assert not core._recorder.flush(0.01)
            watch("t", row); assert not core._recorder.flush(0.01)
            os.rmdir(".farzet/js.lock")
            assert flush()
        """)
        self.assertIn("3 rows watched", self.cli("report").stdout)

    def test_processes_lose_nothing(self):
        code = ('from farzet import flush, watch\nfor n in range(200):\n'
                '    watch("t", {"k": "a"})\n    if n % 50 == 0: flush()\n')
        (self.root / "w.py").write_text(code)
        env = {**os.environ, "PYTHONPATH": SRC}
        running = [subprocess.Popen([sys.executable, "w.py"], cwd=self.root, env=env)
                   for _ in range(5)]
        self.assertEqual([p.wait() for p in running], [0] * 5)
        self.assertIn("1000 rows watched", self.cli("report").stdout)

    def test_server_rows_are_compared_with_the_first_ones_here(self):
        self.feed()
        server = Watching("feed")
        server.setUp()
        self.addCleanup(server.doCleanups)
        server.feed('{"kind": "b"}', '{"kind": "b"}', *['{}'] * 6)
        self.assertEqual(server.context(), "")  # mixed from the start: normal over there
        text = server.cli("export", "--name", "production").stdout
        (self.root / "p.json").write_text(text, encoding="utf-8")
        for _ in range(2):
            self.cli("import", "p.json")
        self.assertIn('"kind" has new values in 2', self.context())
        self.assertIn("includes rows from: production", self.cli("report").stdout)
        watch_id = json.loads(self.cli("report", "--json").stdout)[0]["id"]
        self.cli("clear", watch_id)
        self.cli("import", "p.json")
        self.assertEqual(self.context(), "")

    def test_bad_watches_are_refused(self):
        good = json.loads(self.cli("export").stdout)
        for bad in (5, [1], [{}], {"a": 1}, [{"file": "x", "claim": "y"}]):
            (self.root / "b.json").write_text(json.dumps({**good, "watches": bad}))
            self.assertEqual(self.cli("import", "b.json", ok=False).returncode, 2)


class WithJavaScript(ProjectCase):
    def test_both_languages_share_one_report(self):
        library = (Path(SRC).parent / "js" / "index.js").as_uri()
        (self.root / "web.mjs").write_text(
            f'import {{ farzet }} from "{library}";\n'
            'for (const n of [0, 1, 2]) farzet("js claim", n > 0);\n')
        subprocess.run(["node", "web.mjs"], cwd=self.root, check=True, timeout=60)
        self.script("from farzet import farzet\nfarzet('py claim', False)\n")
        items = self.items()
        self.assertEqual((items["js claim"]["broken"], items["js claim"]["checks"]), (1, 3))
        self.assertEqual((items["js claim"]["file"], items["js claim"]["line"]), ("web.mjs", 2))
        self.assertFalse(items["js claim"]["gone"])
        self.assertIn("2 assumptions in this code", self.cli("context").stdout)
        self.cli("clear", items["js claim"]["id"])
        self.assertEqual(list(self.items()), ["py claim"])


    def test_both_commands_say_the_same_about_watched_rows(self):
        cli = str(Path(SRC).parent / "js" / "cli.js")
        library = (Path(SRC).parent / "js" / "index.js").as_uri()
        (self.root / "w.mjs").write_text(
            f'import {{ watch }} from "{library}";\n'
            'const bad = process.argv.length > 2;\n'
            'for (let n = 0; n < 10; n++) watch("js rows", { k: bad ? "b" : "a", n });\n')
        code = ('import sys\nfrom farzet import watch\nbad = len(sys.argv) > 1\n'
                'for n in range(10):\n    watch("py rows", {\n'
                '        "k": None if bad else "é", "n": -n * bad,\n'
                '        **({"new": 1, "a b": 2} if bad else {})})\n')
        (self.root / "w.py").write_text(code, encoding="utf-8")
        for extra in ([], ["x"]):
            subprocess.run(["node", "w.mjs", *extra], cwd=self.root, check=True, timeout=60)
            self.python("w.py", *extra)
        ours = self.cli("report").stdout
        theirs = subprocess.run(["node", cli, "report"], cwd=self.root, check=True,
                                capture_output=True, encoding="utf-8", timeout=60).stdout
        self.assertEqual(ours, theirs)
        self.assertIn('"k" has new values in 10', ours)
        self.assertIn('"k" is empty in 10', ours)


class Init(ProjectCase):
    def test_is_repeatable_and_keeps_existing_content(self):
        claude = self.root / ".claude"
        claude.mkdir()
        settings = claude / "settings.local.json"
        other = {"hooks": [{"type": "command", "command": "echo hi"}]}
        settings.write_text(json.dumps({"model": "x", "hooks": {"SessionStart": [other]}}))
        agents = self.root / "AGENTS.md"
        agents.write_text("# Mine\n")
        self.cli("init")
        first = settings.read_text(), agents.read_text()
        self.cli("init")
        self.assertEqual(first, (settings.read_text(), agents.read_text()))
        data = json.loads(first[0])
        self.assertEqual(data["model"], "x")
        self.assertEqual(data["hooks"]["SessionStart"][0], other)
        self.assertEqual(len(data["hooks"]["SessionStart"]), 2)
        self.assertTrue(first[1].startswith("# Mine\n"))
        self.assertTrue((claude / "skills" / "farzet" / "SKILL.md").exists())

    def test_bad_settings_leave_everything_alone(self):
        for bad in ("{oops", "[]", '{"hooks": {"SessionStart": [1]}}'):
            with self.subTest(bad):
                (self.root / ".claude").mkdir(exist_ok=True)
                settings = self.root / ".claude" / "settings.local.json"
                settings.write_text(bad)
                self.assertEqual(self.cli("init", ok=False).returncode, 2)
                self.assertEqual(settings.read_text(), bad)
                self.assertFalse((self.root / "AGENTS.md").exists())

    @unittest.skipIf(os.name == "nt", "the hook runs in a POSIX shell")
    def test_hook_command_works(self):
        self.script("from farzet import farzet\nfarzet('a', False)\n")
        self.cli("init")
        data = json.loads((self.root / ".claude" / "settings.local.json").read_text())
        command = data["hooks"]["SessionStart"][-1]["hooks"][0]["command"]
        out = subprocess.run(["sh", "-c", command], cwd=self.root, capture_output=True,
                             encoding="utf-8", env={**os.environ, "PYTHONPATH": SRC})
        self.assertIn("turned out to be wrong", out.stdout, out.stderr)


if __name__ == "__main__":
    unittest.main()
