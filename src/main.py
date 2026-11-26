"""Команда преобразования файла в YAML."""

import argparse
import sys
from pathlib import Path

from translator import TranslationError, translate


def main(argv=None):
    """Записывает YAML в stdout или диагностику в stderr."""
    parser = argparse.ArgumentParser(
        description="Конфигурация варианта 2 → YAML"
    )
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="входной файл"
    )
    args = parser.parse_args(argv)
    try:
        source = args.input.read_text(encoding="utf-8-sig")
        output = translate(source)
    except (OSError, UnicodeError, TranslationError) as error:
        print(f"{args.input}: {error}", file=sys.stderr)
        return 1
    print(output, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
