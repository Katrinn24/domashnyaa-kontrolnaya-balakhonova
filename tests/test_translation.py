"""Проверки грамматики, вычислений и командной строки."""

import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from translator import TranslationError, translate


class TranslationTests(unittest.TestCase):
    def test_integers(self):
        self.assertEqual(yaml.safe_load(translate("#(-3 +4 0)")), [-3, 4, 0])
        self.assertEqual(yaml.safe_load(translate("-7")), -7)

    def test_empty_collections(self):
        self.assertEqual(yaml.safe_load(translate("#(#() {})")), [[], {}])

    def test_nested_collections(self):
        text = "{outer = #({first = #(1 2), second = {},} #(-3))}"
        expected = {"outer": [{"first": [1, 2], "second": {}}, [-3]]}
        self.assertEqual(yaml.safe_load(translate(text)), expected)

    def test_names_that_yaml_may_read_as_other_types(self):
        text = "{yes = 1, null = 2, _some_name = 3}"
        self.assertEqual(
            yaml.safe_load(translate(text)),
            {"yes": 1, "null": 2, "_some_name": 3},
        )

    def test_comments(self):
        text = "REM число\n#(1 /* многострочный\nкомментарий */ -2) REM конец"
        self.assertEqual(yaml.safe_load(translate(text)), [1, -2])

    def test_constant_operations(self):
        text = """
            2 -> base;
            [base 1 +] -> next;
            #([base next pow()] [9 next min()])
        """
        self.assertEqual(yaml.safe_load(translate(text)), [8, 3])

    def test_postfix_order(self):
        self.assertEqual(yaml.safe_load(translate("[2 3 2 pow() +]")), 11)
        self.assertEqual(yaml.safe_load(translate("[2 3 pow()]")), 8)

    def test_collection_constants(self):
        text = "#({x = -1}) -> sample; {output = [sample]}"
        self.assertEqual(
            yaml.safe_load(translate(text)), {"output": [{"x": -1}]}
        )

    def test_syntax_errors(self):
        bad_inputs = (
            "",
            "#(1",
            "{a = 1 b = 2}",
            "{A = 1}",
            "{a1 = 1}",
            "#(1, 2)",
            "1.5",
            "/* незакрытый комментарий",
            "2 -> item",
            "[2 3 max()]",
            "1 2",
        )
        for source in bad_inputs:
            with self.subTest(source=source):
                with self.assertRaisesRegex(TranslationError, r"^\d+:\d+:"):
                    translate(source)

    def test_expression_errors(self):
        bad_inputs = {
            "[unknown]": "не объявлена",
            "[1 +]": "два операнда",
            "[1 2]": "одно значение",
            "#() -> items; [items 2 +]": "только числа",
            "[2 -1 pow()]": "неотрицательная степень",
            "1 -> a; 2 -> a; [a]": "уже объявлена",
            "{a = 1, a = 2}": "повторяется",
        }
        for source, error_text in bad_inputs.items():
            with self.subTest(source=source):
                with self.assertRaisesRegex(TranslationError, error_text):
                    translate(source)


class CommandLineTests(unittest.TestCase):
    @staticmethod
    def invoke(*args):
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "src/main.py"), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def test_all_examples(self):
        expected = {
            "network": {
                "http": {"port": 8081, "workers": 8},
                "retry_delays": [1, 2, 4, 8],
            },
            "greenhouse": {
                "limits": {"night": 18, "day": 25, "alarm": 30},
                "sensors": [
                    {"room": 1, "offset": -2},
                    {"room": 2, "offset": 1},
                ],
            },
            "game": [{"level": 1, "reward": 10}, {"level": 2, "reward": 100}],
        }
        for example, output in expected.items():
            with self.subTest(example=example):
                result = self.invoke("--input", f"examples/{example}.cfg")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, "")
                self.assertEqual(yaml.safe_load(result.stdout), output)

    def test_missing_file_keeps_stdout_empty(self):
        result = self.invoke("-i", "tests/missing.cfg")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("missing.cfg", result.stderr)

    def test_syntax_error_keeps_stdout_empty(self):
        result = self.invoke("-i", "tests/invalid.cfg")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn(": 2:1: неожиданный конец файла", result.stderr)


if __name__ == "__main__":
    unittest.main()
