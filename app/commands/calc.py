import ast
import operator
import re
from decimal import Decimal, localcontext

from .base import BaseCommand, CommandContext, CommandError


OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}


def calculate(expression: str) -> str:
    expression = expression.replace('−', '-').replace('×', '*').replace('÷', '/')
    if len(expression) > 200 or not re.fullmatch(r'[0-9.,+*/%()^\s-]+', expression):
        raise ValueError
    expression = expression.replace(',', '.').replace('^', '**')

    def evaluate(node: ast.expr) -> Decimal:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Decimal(ast.get_source_segment(expression, node))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = evaluate(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATIONS:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 100 or right != int(right)):
                raise ValueError
            return OPERATIONS[type(node.op)](left, right)
        raise ValueError

    with localcontext() as context:
        context.prec = 28
        context.Emax = 200
        context.Emin = -200
        value = evaluate(ast.parse(expression, mode='eval').body)
        return format(value.normalize(), 'f') if value else '0'


class CalcCommand(BaseCommand):
    name = 'calc'
    usage = 'calc 2 + 2'
    description = 'cmd-calc-desc'
    args_required = True

    async def execute(self, ctx: CommandContext) -> str:
        try:
            return calculate(ctx.args)
        except (ArithmeticError, SyntaxError, ValueError):
            raise CommandError('cmd-calc-error') from None
