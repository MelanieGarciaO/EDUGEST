"""
Comprobación de respuestas de ejercicios de cálculo generados con IA.

La IA puede equivocarse en las cuentas. Para los ejercicios de Matemática se le pide la
operación en un formato simple («3/4 + 1/6») y se calcula aquí con fracciones exactas
(sin errores de redondeo). Solo se admiten números, + - × ÷ * / y paréntesis: la expresión
se analiza con `ast` y nunca se ejecuta como código.
"""

import ast
import operator
import re
from fractions import Fraction

MAX_LARGO = 80
MAX_VALOR = 10**9

_OPERADORES = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_NUMERO_RESPUESTA = re.compile(r"-?\d+(?:\s+\d+\s*/\s*\d+|\s*/\s*\d+|[.,]\d+)?")


class NoCalculable(ValueError):
    """La expresión no es una operación aritmética simple."""


_FRACCION = re.compile(r"(?<![\d.)])(\d+)\s*/\s*(\d+)(?![\d.(])")
_MIXTO_EN_OPERACION = re.compile(r"(?<![\d/.])(\d+)\s+\((\d+)/(\d+)\)")


def _normalizar(expr):
    """
    Lleva la notación escolar a una expresión de Python. Cada fracción escrita con barra
    («5/6») se agrupa entre paréntesis ANTES de convertir ÷ y : en división, para que
    «5/6 ÷ 5/3» sea (5/6) / (5/3) y no ((5/6)/5)/3.
    """
    expr = str(expr or "").strip().replace("−", "-")
    expr = re.sub(r"(?<=\d),(?=\d)", ".", expr)  # coma decimal
    expr = _FRACCION.sub(r"(\1/\2)", expr)
    expr = _MIXTO_EN_OPERACION.sub(r"(\1+\2/\3)", expr)  # «1 1/2» -> (1+1/2)
    return expr.replace("×", "*").replace("÷", "/").replace(":", "/")


def _evaluar_nodo(nodo):
    if isinstance(nodo, ast.Expression):
        return _evaluar_nodo(nodo.body)
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, (int, float)) and not isinstance(nodo.value, bool):
        valor = Fraction(str(nodo.value))
    elif isinstance(nodo, ast.BinOp) and type(nodo.op) in _OPERADORES:
        izquierda, derecha = _evaluar_nodo(nodo.left), _evaluar_nodo(nodo.right)
        if isinstance(nodo.op, ast.Div) and derecha == 0:
            raise NoCalculable("división para cero")
        valor = _OPERADORES[type(nodo.op)](izquierda, derecha)
    elif isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, (ast.USub, ast.UAdd)):
        valor = _evaluar_nodo(nodo.operand)
        valor = -valor if isinstance(nodo.op, ast.USub) else valor
    else:
        raise NoCalculable("expresión no admitida")
    if abs(valor) > MAX_VALOR:
        raise NoCalculable("número demasiado grande")
    return valor


def calcular(expr):
    """Valor exacto (Fraction) de una operación como «3/4 + 1/6» o «1 1/2 - 3/4»."""
    expr = _normalizar(expr)
    if not expr or len(expr) > MAX_LARGO or not re.fullmatch(r"[\d\s.+\-*/()]+", expr):
        raise NoCalculable("caracteres no admitidos")
    try:
        arbol = ast.parse(expr, mode="eval")
    except SyntaxError:
        raise NoCalculable("expresión inválida") from None
    return _evaluar_nodo(arbol)


def valor_respuesta(respuesta):
    """Valor de la respuesta («5/6», «x = 1 1/2», «0,75», «12 manzanas»), o None si no tiene número."""
    texto = str(respuesta or "").replace("−", "-").split("=")[-1]
    m = _NUMERO_RESPUESTA.search(texto)
    if not m:
        return None, False
    try:
        return calcular(m.group(0)), bool(re.search(r"[.,]", m.group(0)))
    except NoCalculable:
        return None, False


def comprobar(operacion, respuesta):
    """
    True si la respuesta es el resultado de la operación; False si no lo es;
    None si no se puede comprobar (no hay operación o no es aritmética simple).
    Acepta resultados equivalentes (10/12 = 5/6) y decimales redondeados a centésimas.
    """
    if not str(operacion or "").strip():
        return None
    try:
        esperado = calcular(operacion)
    except NoCalculable:
        return None
    obtenido, es_decimal = valor_respuesta(respuesta)
    if obtenido is None:
        return None
    if es_decimal:
        return abs(float(esperado) - float(obtenido)) < 0.006
    return esperado == obtenido
