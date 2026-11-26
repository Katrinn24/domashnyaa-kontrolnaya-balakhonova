"""Разбор и вычисление конфигурации."""

from operator import add, pow
from pathlib import Path

import yaml
from lark import Lark, Token
from lark.exceptions import UnexpectedInput, UnexpectedToken
from lark.visitors import Interpreter

GRAMMAR_PATH = Path(__file__).with_name("config.lark")
PARSER = Lark.open(
    GRAMMAR_PATH,
    parser="lalr",
    propagate_positions=True,
    maybe_placeholders=False,
)
OPERATIONS = {"add": add, "power": pow, "minimum": min}


class TranslationError(ValueError):
    """Ошибка входной конфигурации с координатами."""


def located_error(node, message):
    position = getattr(node, "meta", node)
    return TranslationError(f"{position.line}:{position.column}: {message}")


class Evaluator(Interpreter):
    """Вычисляет разобранные значения и хранит объявленные константы."""

    def __init__(self):
        self.constants = {}

    def start(self, tree):
        declarations = tree.children[:-1]
        for declaration in declarations:
            self.visit(declaration)
        return self.visit(tree.children[-1])

    def declaration(self, tree):
        value, name = tree.children
        if name in self.constants:
            raise located_error(name, f"константа {name!r} уже объявлена")
        self.constants[name] = self.visit(value)

    def integer(self, tree):
        token, = tree.children
        try:
            return int(token)
        except ValueError as error:
            message = "слишком длинная запись числа"
            raise located_error(token, message) from error

    def array(self, tree):
        return self.visit_children(tree)

    def dictionary(self, tree):
        result = {}
        for entry in tree.children:
            name, value = entry.children
            if name in result:
                raise located_error(name, f"ключ {name!r} повторяется")
            result[str(name)] = self.visit(value)
        return result

    def expression(self, tree):
        stack = []
        for item in tree.children:
            if isinstance(item, Token):
                stack.append(self.resolve_constant(item))
            elif item.data == "integer":
                stack.append(self.visit(item))
            else:
                self.apply_operation(stack, item)
        if len(stack) != 1:
            raise located_error(tree, "должно остаться одно значение")
        return stack.pop()

    def resolve_constant(self, name):
        try:
            return self.constants[name]
        except KeyError as error:
            message = f"константа {name!r} не объявлена"
            raise located_error(name, message) from error

    def apply_operation(self, stack, item):
        if len(stack) < 2:
            raise located_error(item, "операции нужны два операнда")
        right = stack.pop()
        left = stack.pop()
        if not isinstance(left, int) or not isinstance(right, int):
            raise located_error(item, "операция принимает только числа")
        if item.data == "power" and right < 0:
            raise located_error(item, "нужна неотрицательная степень")
        stack.append(OPERATIONS[item.data](left, right))


def translate(source):
    """Преобразует учебную конфигурацию в текст YAML."""
    try:
        tree = PARSER.parse(source)
    except UnexpectedInput as error:
        raise syntax_error(source, error) from error
    data = Evaluator().visit(tree)
    try:
        return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    except ValueError as error:
        raise TranslationError("слишком большое число в результате") from error


def syntax_error(source, error):
    if isinstance(error, UnexpectedToken) and error.token.type == "$END":
        line = source.count("\n") + 1
        column = len(source.rsplit("\n", 1)[-1]) + 1
        return TranslationError(f"{line}:{column}: неожиданный конец файла")
    context = error.get_context(source).rstrip()
    message = f"{error.line}:{error.column}: синтаксическая ошибка"
    return TranslationError(f"{message}\n{context}")
