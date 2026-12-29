"""Small arithmetic grammar for spoken input. Only numeric AST nodes are allowed."""

import ast
import math
import operator
import re
import unicodedata


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


NUMBERS = {"un": 1, "cien": 100, "hundred": 100, "mil": 1000, "thousand": 1000}
for sequence in (
    (
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen twenty"
    ),
    (
        "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince "
        "dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintidos veintitres "
        "veinticuatro veinticinco veintiseis veintisiete veintiocho veintinueve"
    ),
):
    NUMBERS.update({word: i for i, word in enumerate(sequence.split())})
for sequence in (
    "thirty forty fifty sixty seventy eighty ninety",
    "treinta cuarenta cincuenta sesenta setenta ochenta noventa",
):
    NUMBERS.update({word: i * 10 for i, word in enumerate(sequence.split(), 3)})


def number(text: str) -> int:
    if text.isdecimal():
        return int(text)
    words = text.replace("-", " ").replace(" y ", " ").replace(" and ", " ").split()
    try:
        values = [NUMBERS[w] for w in words]
    except KeyError as exc:
        raise ValueError(text) from exc
    match values:
        case [value]:
            return value
        case [tens, unit] if 20 <= tens <= 90 and tens % 10 == 0 and 1 <= unit <= 9:
            return tens + unit
        case [unit, scale] if 1 <= unit <= 9 and scale in (100, 1000):
            return unit * scale
        case _:
            raise ValueError(text)


OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: math.pow,
}
WORDS = {
    "divided by": "/",
    "entre": "/",
    "por": "*",
    "times": "*",
    "x": "*",
    "mas": "+",
    "plus": "+",
    "menos": "-",
    "minus": "-",
    "negative": "-",
    "negativo": "-",
    "raised to": "**",
    "elevado a la": "**",
    "open parentheses": "(",
    "abre parentesis": "(",
    "close parentheses": ")",
    "cierra parentesis": ")",
}


def _value(node: ast.AST) -> float:
    match node:
        case ast.Constant(value=n) if type(n) in (float, int):
            value = float(n)
        case ast.UnaryOp(op=ast.USub(), operand=child):
            value = -_value(child)
        case ast.BinOp(left=a, op=op, right=b) if type(op) in OPERATORS:
            value = OPERATORS[type(op)](_value(a), _value(b))
        case _:
            raise ValueError("Unsupported expression")
    if not math.isfinite(value):
        raise ValueError("Out of range")
    return value


def calculate(text: str) -> str:
    if len(text) > 160:
        raise ValueError("Expression too long")
    text = fold(text).replace(",", ".").replace("^", "**").replace("×", "*").replace("÷", "/")
    text = re.sub(r"^(how much is|cuanto es) ", "", text)
    text, root = re.subn(r"^(square root of|root of|raiz (?:cuadrada )?de) ", "", text)
    text, percent = re.subn(r" (to percentage|a porcentaje)$", "", text)
    for word, symbol in WORDS.items():
        text = re.sub(rf"\b{word}\b", symbol, text)
    text = re.sub(r"(?<=\d)x(?=\d)", "*", text)
    text = re.sub(r"[a-z]+(?:[ -][a-z]+)*", lambda m: str(number(m[0])), text).strip()
    if not re.fullmatch(r"[0-9.()+*/ -]+", text):
        raise ValueError("Invalid input")
    try:
        result = _value(ast.parse(text, mode="eval").body)
        if root:
            result = math.sqrt(result)
        if percent:
            result *= 100
        if not math.isfinite(result):
            raise ValueError("Out of range")
        return f"{result:.12g}" + ("%" if percent else "")
    except (SyntaxError, ArithmeticError) as exc:
        raise ValueError("Invalid arithmetic") from exc
