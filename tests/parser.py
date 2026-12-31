#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
#  tests/parser.py
#
#  Redistribution and use in source and binary forms, with or without
#  modification, are permitted provided that the following conditions are
#  met:
#
#  * Redistributions of source code must retain the above copyright
#    notice, this list of conditions and the following disclaimer.
#  * Redistributions in binary form must reproduce the above
#    copyright notice, this list of conditions and the following disclaimer
#    in the documentation and/or other materials provided with the
#    distribution.
#  * Neither the name of the project nor the names of its
#    contributors may be used to endorse or promote products derived from
#    this software without specific prior written permission.
#
#  THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
#  "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
#  LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
#  A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
#  OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
#  SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
#  LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
#  DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
#  THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
#  (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
#  OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#

import datetime
import decimal
import itertools
import math
import random
import string
import unittest
import warnings

import rule_engine.ast as ast
import rule_engine.engine as engine
import rule_engine.errors as errors
import rule_engine.parser as parser
import rule_engine.types as types

import dateutil.tz

__all__ = ('ParserLeftOperatorRightTests', 'ParserLiteralTests', 'ParserTests')

class ParserTestsBase(unittest.TestCase):
    _parser = parser.Parser()
    context = engine.Context()
    def _parse(self, string, context):
        return self._parser.parse(string, context)

    def assertStatementType(self, string, ast_expression):
        statement = self._parse(string, self.context)
        self.assertIsInstance(statement, ast.Statement, msg='the parser did not return a statement')
        expression = statement.expression
        self.assertIsInstance(expression, ast_expression, msg='the statement expression is not the correct expression type')
        return statement

class ParserTests(ParserTestsBase):
    def test_parser_comment_expressions(self):
        expression = self.assertStatementType('null', ast.NullExpression)
        self.assertIsNone(expression.comment)

        comment = ''.join(random.choice(string.ascii_letters) for _ in range(10))
        expression = self.assertStatementType('null # ' + comment, ast.NullExpression)
        self.assertIsInstance(expression.comment, ast.Comment)
        self.assertEqual(expression.comment.value, comment)

    def test_parser_comprehension_expressions(self):
        expressions = []
        # conditional
        expression = self.assertStatementType(
                '[member for member in iterable if member]',
                ast.ComprehensionExpression
        ).expression
        self.assertIsNotNone(expression.condition)
        expressions.append(expression)

        # unconditional
        expression = self.assertStatementType(
                '[member for member in iterable]',
                ast.ComprehensionExpression
        ).expression
        self.assertIsNone(expression.condition)
        expressions.append(expression)

        for expression in expressions:
            self.assertIsInstance(expression.iterable, ast.SymbolExpression)
            self.assertEqual(expression.iterable.name, 'iterable')
            self.assertIsInstance(expression.result, ast.SymbolExpression)
            self.assertEqual(expression.result.name, 'member')

    def test_parser_comprehension_expressions_errors(self):
        # test non-iterables raise an exception
        with self.assertRaises(errors.EvaluationError):
            self._parse('[null for something in null]', self.context)

        # test invalid assignments raise an exception
        with self.assertRaises(errors.SyntaxError):
            self._parse('[null for null in something]', self.context)

        # test that data types are propagated...
        typed_context = engine.Context(type_resolver=engine.type_resolver_from_dict({
                'words': types.DataType.ARRAY(types.DataType.STRING)
        }))
        # ... the result expression
        self._parse('[word =~ ".*" for word in words]', typed_context)
        with self.assertRaises(errors.EvaluationError):
            self._parse('[word % 2 for word in words]', typed_context)
        # ... and the condition expression
        self._parse('[null for word in words if word =~ ".*"]', typed_context)
        with self.assertRaises(errors.EvaluationError):
            self._parse('[null for word in words if word % 2]', typed_context)

    def test_parser_contains_expressions(self):
        expressions = []
        expression = self.assertStatementType('member in container', ast.ContainsExpression).expression
        expressions.append(expression)
        expression = self.assertStatementType('member not in container', ast.UnaryExpression).expression
        self.assertIsInstance(expression.right, ast.ContainsExpression)
        expressions.append(expression.right)
        for expression in expressions:
            self.assertIsInstance(expression.member, ast.SymbolExpression)
            self.assertEqual(expression.member.name, 'member')
            self.assertIsInstance(expression.container, ast.SymbolExpression)
            self.assertEqual(expression.container.name, 'container')

    def test_parser_function_call_expressions(self):
        expression = self.assertStatementType(
                'function()',
                ast.FunctionCallExpression
        ).expression
        self.assertIsInstance(expression.function, ast.SymbolExpression)
        self.assertEqual(expression.function.name, 'function')
        self.assertEqual(len(expression.arguments), 0)

        expression = self.assertStatementType(
                'function(arg1)',
                ast.FunctionCallExpression
        ).expression
        self.assertEqual(len(expression.arguments), 1)
        self.assertIsInstance(expression.arguments[0], ast.SymbolExpression)
        self.assertEqual(expression.arguments[0].name, 'arg1')

    def test_parser_order_of_operations(self):
        cases = (
                '100 * ( 2 + 12 ) / 14',
                '50 + 50 * 2 - 50',
                '19 + 9 ** 2',
                '(4 * 5) ** 2 / 4'
        )
        for case in cases:
            statement = self._parse(case, self.context)
            self.assertIsInstance(statement.expression, ast.FloatExpression)
            self.assertEqual(statement.evaluate(None), decimal.Decimal('100'))

    def test_parser_raises_syntax_error(self):
        with self.assertRaises(errors.RuleSyntaxError):
            self._parse('test[', self.context)

    def test_parser_reserved_keywords(self):
        keywords = ('elif', 'else', 'while')
        for keyword in keywords:
            with self.assertRaises(errors.RuleSyntaxError):
                self.assertStatementType(keyword, ast.SymbolExpression)

    def test_parser_returns_statement(self):
        expression = self._parse('true', self.context)
        self.assertIsInstance(expression, ast.Statement)

    def test_parser_symbol_expressions(self):
        symbols = ('a', 'b')
        for text in symbols:
            expression = self.assertStatementType(text, ast.SymbolExpression).expression
            self.assertEqual(expression.name, text)
            self.assertIsNone(expression.scope)

            expression = self.assertStatementType('$' + text, ast.SymbolExpression).expression
            self.assertEqual(expression.name, text)
            self.assertEqual(expression.scope, 'built-in')

    def test_parser_ternary_expressions(self):
        statement = self.assertStatementType('condition ? case_true : case_false', ast.TernaryExpression)
        self.assertIsInstance(statement.expression.condition, ast.SymbolExpression)
        self.assertEqual(statement.expression.condition.name, 'condition')
        self.assertIsInstance(statement.expression.case_true, ast.SymbolExpression)
        self.assertEqual(statement.expression.case_true.name, 'case_true')
        self.assertIsInstance(statement.expression.case_false, ast.SymbolExpression)
        self.assertEqual(statement.expression.case_false.name, 'case_false')

    def test_parser_unary_expressions(self):
        expressions = ('-right', 'not right')
        for expression in expressions:
            statement = self.assertStatementType(expression, ast.UnaryExpression)
            self.assertIsInstance(statement.expression.right, ast.SymbolExpression)
            self.assertEqual(statement.expression.right.name, 'right')

class ParserLeftOperatorRightTests(ParserTestsBase):
    def assertStatementType(self, string, ast_expression):
        statement = super(ParserLeftOperatorRightTests, self).assertStatementType(string, ast_expression)
        expression = statement.expression
        self.assertIsInstance(expression.left, ast.SymbolExpression)
        self.assertEqual(expression.left.name, 'left')
        self.assertIsInstance(expression.right, ast.SymbolExpression)
        self.assertEqual(expression.right.name, 'right')
        return statement

    def test_parser_arithmetic_expressions(self):
        expressions = (
                'left / right',
                'left // right',
                'left % right',
                'left * right',
                'left ** right'
        )
        for expression in expressions:
            self.assertStatementType(expression, ast.ArithmeticExpression)

    def test_parser_add_expressions(self):
        expressions = (
                'left + right',
        )
        for expression in expressions:
            self.assertStatementType(expression, ast.AddExpression)

    def test_parser_subtract_expressions(self):
        expressions = (
                'left - right',
        )
        for expression in expressions:
            self.assertStatementType(expression, ast.SubtractExpression)

    def test_parser_bitwise_expressions(self):
        expressions = (
                'left & right',
                'left | right',
                'left ^ right',
                'left << right',
                'left >> right'
        )
        for expression in expressions:
            self.assertStatementType(expression, ast.BitwiseExpression)

    def test_parser_logical_expressions(self):
        expressions = ('left and right', 'left or right')
        for expression in expressions:
            self.assertStatementType(expression, ast.LogicExpression)

    def test_parser_comparison_expressions(self):
        expressions = ('left == right', 'left != right')
        for expression in expressions:
            self.assertStatementType(expression, ast.ComparisonExpression)

    def test_parser_comparison_arithmetic_expressions(self):
        expressions = (
                'left > right',
                'left >= right',
                'left < right',
                'left <= right'
        )
        for expression in expressions:
            self.assertStatementType(expression, ast.ComparisonExpression)

    def test_parser_comparison_fuzzy_expressions(self):
        expressions = ('left =~ right', 'left =~~ right', 'left !~ right', 'left !~~ right')
        for expression in expressions:
            self.assertStatementType(expression, ast.FuzzyComparisonExpression)

class ParserLiteralTests(ParserTestsBase):
    def assertLiteralStatementEvalEqual(self, string, python_value, msg=None):
        statement = self._parse(string, self.context)
        self.assertIsInstance(statement, ast.Statement, msg='the parser did not return a statement')
        self.assertIsInstance(statement.expression, ast.LiteralExpressionBase, msg='the statement expression is not the correct type')
        self.assertTrue(statement.expression.is_reduced)
        value = statement.evaluate(None)
        self.assertEqual(value, python_value, msg=msg or "{0!r} does not evaluate to {1!r}".format(string, python_value))

    def assertLiteralStatementEqual(self, string, ast_expression, python_value, msg=None):
        statement = self._parse(string, self.context)
        self.assertIsInstance(statement, ast.Statement, msg='the parser did not return a statement')
        self.assertIsInstance(statement.expression, ast_expression, msg='the statement expression is not the correct literal type')
        self.assertEqual(python_value, statement.expression.value, msg=msg or "{0!r} does not evaluate to {1!r}".format(string, python_value))

    def assertStringLiteralEqual(self, string, python_value):
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter('always')
            self.assertLiteralStatementEqual(string, ast.StringExpression, python_value)
        self.assertEqual([str(warning.message) for warning in captured], [], msg="{0!r} raised a warning".format(string))

    def test_parse_array(self):
        self.assertLiteralStatementEvalEqual('[ ]', tuple())
        self.assertLiteralStatementEvalEqual('[1, 2]', tuple((decimal.Decimal('1.0'), decimal.Decimal('2.0'))))
        self.assertLiteralStatementEvalEqual('[1, 2,]', tuple((decimal.Decimal('1.0'), decimal.Decimal('2.0'))))

    def test_parse_array_getitem(self):
        cases = (
                ('["t", "e", "s", "t", "i", "n", "g"]', '"testing"'),
                (('[0]', 't'), ('[1]', 'e'), ('[-1]', 'g'))
        )
        for (container, (getitem, answer)) in itertools.product(*cases):
            self.assertLiteralStatementEvalEqual(container + getitem, answer)

    def test_parse_array_getslice(self):
        self.assertLiteralStatementEvalEqual('"testing"[:]', 'testing')
        self.assertLiteralStatementEvalEqual('"testing"[4:]', 'ing')
        self.assertLiteralStatementEvalEqual('"testing"[:4]', 'test')
        self.assertLiteralStatementEvalEqual('"testing"[1:-1]', 'estin')
        self.assertLiteralStatementEvalEqual('"testing"[1:6]', 'estin')
        self.assertLiteralStatementEvalEqual('["t", "e", "s", "t", "i", "n", "g"][:]', tuple('testing'))
        self.assertLiteralStatementEvalEqual('["t", "e", "s", "t", "i", "n", "g"][1:-1]', tuple('estin'))
        self.assertLiteralStatementEvalEqual('["t", "e", "s", "t", "i", "n", "g"][1:6]', tuple('estin'))

    def test_parse_boolean(self):
        self.assertLiteralStatementEqual('true', ast.BooleanExpression, True)
        self.assertLiteralStatementEqual('false', ast.BooleanExpression, False)

    def test_parse_bytes(self):
        self.assertLiteralStatementEqual('b""', ast.BytesExpression, b'')

    def test_parse_bytes_escape(self):
        self.assertLiteralStatementEqual('b""', ast.BytesExpression, b'')
        self.assertLiteralStatementEqual(r'b"foo\tbar"', ast.BytesExpression, b'foo\x09bar')
        self.assertLiteralStatementEqual(r'b"foo\nbar"', ast.BytesExpression, b'foo\x0abar')
        self.assertLiteralStatementEqual(r'b"foo\rbar"', ast.BytesExpression, b'foo\x0dbar')
        self.assertLiteralStatementEqual(r'b"foo\"bar"', ast.BytesExpression, b'foo\x22bar')
        self.assertLiteralStatementEqual(r'b"foo\'bar"', ast.BytesExpression, b'foo\x27bar')
        self.assertLiteralStatementEqual(r'b"foo\\bar"', ast.BytesExpression, b'foo\x5cbar')
        with self.assertRaises(errors.BytesSyntaxError):
            self._parse(r'b"\u0123"', self.context)

    def test_parse_bytes_escape_hexl(self):
        self.assertLiteralStatementEqual(r'b"dead\x13\x37"', ast.BytesExpression, b'dead\x13\x37')
        self.assertLiteralStatementEqual(r'b"\xde\xad"', ast.BytesExpression, b'\xde\xad')
        self.assertLiteralStatementEqual(r'b"\xDE\xAD"', ast.BytesExpression, b'\xde\xad')
        with self.assertRaises(errors.BytesSyntaxError):
            self._parse(r'b"\xyz"', self.context)

    def test_parse_datetime(self):
        self.assertLiteralStatementEqual('d"2016-10-15"', ast.DatetimeExpression, datetime.datetime(2016, 10, 15, tzinfo=dateutil.tz.tzlocal()))
        self.assertLiteralStatementEqual('d"2016-10-15 12:30"', ast.DatetimeExpression, datetime.datetime(2016, 10, 15, 12, 30, tzinfo=dateutil.tz.tzlocal()))

    def test_parse_datetime_attributes(self):
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".date', datetime.datetime(2019, 9, 11, tzinfo=dateutil.tz.UTC))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".day', decimal.Decimal('11'))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".hour', decimal.Decimal('20'))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".microsecond', decimal.Decimal('506406'))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".millisecond', decimal.Decimal('506.406'))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".minute', decimal.Decimal('46'))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".month', decimal.Decimal('9'))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".second', decimal.Decimal('57'))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".weekday', 'Wednesday')
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".year', decimal.Decimal('2019'))
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+00:00".zone_name', 'UTC')
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406+02:00".zone_name', 'UTC+02:00')
        self.assertLiteralStatementEvalEqual('d"2019-09-11T20:46:57.506406-03:30".zone_name', 'UTC-03:30')

    def test_parse_datetime_syntax_errors(self):
        try:
            self._parse('d"this is wrong"', self.context)
        except errors.DatetimeSyntaxError as error:
            self.assertEqual(error.value, 'this is wrong')
        else:
            self.fail('DatetimeSyntaxError was not raised')

    def test_parse_timedelta(self):
        self.assertLiteralStatementEqual('t"P1W"', ast.TimedeltaExpression, datetime.timedelta(weeks=1))
        self.assertLiteralStatementEqual('t"P7W6DT5H4M3S"', ast.TimedeltaExpression, datetime.timedelta(weeks=7, days=6, hours=5, minutes=4, seconds=3))
        self.assertLiteralStatementEqual('t"PT3H2S"', ast.TimedeltaExpression, datetime.timedelta(hours=3, seconds=2))
        self.assertLiteralStatementEqual('t"PT"', ast.TimedeltaExpression, datetime.timedelta())
        with self.assertRaises(errors.TimedeltaSyntaxError):
            self._parse('t""', self.context)
        with self.assertRaises(errors.TimedeltaSyntaxError):
            self._parse('t"P"', self.context)

    def test_parse_timedelta_attributes(self):
        self.assertLiteralStatementEvalEqual('t"P7W6DT5H4M3S".days', decimal.Decimal('55'))
        self.assertLiteralStatementEvalEqual('t"P7W6DT5H4M3S".seconds', decimal.Decimal('18243'))
        self.assertLiteralStatementEvalEqual('t"P7W6DT5H4M3S".microseconds', decimal.Decimal('0'))
        self.assertLiteralStatementEvalEqual('t"P7W6DT5H4M3S".total_seconds', decimal.Decimal('4770243'))

    def test_parse_float(self):
        self.assertLiteralStatementEqual('3.14', ast.FloatExpression, decimal.Decimal('3.14'))
        self.assertLiteralStatementEqual('3.140', ast.FloatExpression, decimal.Decimal('3.140'))
        self.assertLiteralStatementEqual('.314', ast.FloatExpression, decimal.Decimal('0.314'))
        self.assertLiteralStatementEqual('0.314', ast.FloatExpression, decimal.Decimal('0.314'))

    def test_parse_float_exponent(self):
        self.assertLiteralStatementEqual('3.14e5', ast.FloatExpression, decimal.Decimal('314000.0'))
        self.assertLiteralStatementEqual('3.14e+3', ast.FloatExpression, decimal.Decimal('3140.0'))
        self.assertLiteralStatementEqual('3.14e-3', ast.FloatExpression, decimal.Decimal('0.00314'))
        self.assertLiteralStatementEqual('3.14E5', ast.FloatExpression, decimal.Decimal('314000.0'))
        self.assertLiteralStatementEqual('3.14E+3', ast.FloatExpression, decimal.Decimal('3140.0'))
        self.assertLiteralStatementEqual('3.14E-3', ast.FloatExpression, decimal.Decimal('0.00314'))

    def test_parse_float_base_2(self):
        self.assertLiteralStatementEqual('0b00', ast.FloatExpression, decimal.Decimal('0'))
        self.assertLiteralStatementEqual('0b11', ast.FloatExpression, decimal.Decimal('3'))

    def test_parse_float_base_8(self):
        self.assertLiteralStatementEqual('0o00', ast.FloatExpression, decimal.Decimal('0'))
        self.assertLiteralStatementEqual('0o77', ast.FloatExpression, decimal.Decimal('63'))

    def test_parse_float_base_10(self):
        self.assertLiteralStatementEqual('0', ast.FloatExpression, decimal.Decimal('0'))
        self.assertLiteralStatementEqual('99', ast.FloatExpression, decimal.Decimal('99'))
        with self.assertRaises(errors.FloatSyntaxError):
            self._parse('00', self.context)

    def test_parse_float_base_16(self):
        self.assertLiteralStatementEqual('0x00', ast.FloatExpression, decimal.Decimal('0'))
        self.assertLiteralStatementEqual('0xdeadbeef', ast.FloatExpression, decimal.Decimal('3735928559'))
        self.assertLiteralStatementEqual('0xdeADbeEF', ast.FloatExpression, decimal.Decimal('3735928559'))

    def test_parse_float_base_int_max_digits(self):
        parse_float = parser.utilities.parse_float
        limit = 10 ** 20
        for to_literal in (bin, oct, hex):
            with self.subTest(base=to_literal.__name__):
                self.assertEqual(parse_float(to_literal(limit - 1), int_max_digits=20), decimal.Decimal(limit - 1))
                with self.assertRaisesRegex(errors.ArithmeticError, r'\(20 digits\)'):
                    parse_float(to_literal(limit), int_max_digits=20)
                self.assertEqual(parse_float(to_literal(limit), int_max_digits=0), decimal.Decimal(limit))
        # decimal literals aren't converted from an integer so the limit doesn't apply
        self.assertEqual(parse_float('1e25', int_max_digits=20), decimal.Decimal('1e25'))
        self.assertEqual(parse_float('1' * 25, int_max_digits=20), decimal.Decimal('1' * 25))

    def test_parse_float_base_invalid(self):
        for string in ('0x1+1j', '0b1, 2'):
            with self.subTest(string=string), self.assertRaises(errors.FloatSyntaxError):
                parser.utilities.parse_float(string)

    def test_parse_float_base_invalid_no_warnings(self):
        # text after the value must not be parsed as Python source code which can warn about things like invalid escapes
        for string in ("0x1, '\\.'", "0b1, b'\\.'", '0o1or 1', '0x1in[1]'):
            with self.subTest(string=string), warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                with self.assertRaises(errors.FloatSyntaxError):
                    parser.utilities.parse_float(string)
                self.assertEqual(caught, [])

    def test_parse_float_base_trailing_whitespace(self):
        # trailing whitespace has always been accepted, except for a last line that ends with a space or tab
        strings = (
                '0x10 ', '0x10\t', '0x10\n', '0x10\r\n', '0x10\r', '0x10\f', '0x1_0 \n', '0x10\n\n', '0x10 \n \n',
                '0x10\n \f', '0x10\t\f\r\n'
        )
        for string in strings:
            with self.subTest(string=string):
                self.assertEqual(parser.utilities.parse_float(string), decimal.Decimal(16))
        for string in ('0x10\n ', '0x10 \r\n\t', '0x10\v', '0x10\xa0', '0x10 '):
            with self.subTest(string=string), self.assertRaises(errors.FloatSyntaxError):
                parser.utilities.parse_float(string)

    def test_parse_float_base_digits(self):
        for string, value in (('0x0010', 16), ('0xAbC', 0xabc), ('0x_1_0', 16), ('0b0_1', 1), ('0o1_7', 15)):
            with self.subTest(string=string):
                self.assertEqual(parser.utilities.parse_float(string), decimal.Decimal(value))
        # int() accepts all of these, they must still be rejected
        for string in ('0X10', '0B1', '0O1', '-0x10', '+0x10', ' 0x10', '0x1__0', '0x10_', '0x١٠', '0b１', '0x１'):
            with self.subTest(string=string), self.assertRaises(errors.FloatSyntaxError):
                parser.utilities.parse_float(string)

    def test_parse_float_base_comments_and_continuations(self):
        # these were accepted when the value was parsed as Python source code, comments and line continuations are not
        # part of a numeric literal
        strings = ('0x10 # c', '0x10#c\n', '0x10\n# c', '0x10 \\\n ', '0x10\\\r\n ', "0x10 # '\\.'")
        for string in strings:
            with self.subTest(string=string), warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always')
                with self.assertRaises(errors.FloatSyntaxError):
                    parser.utilities.parse_float(string)
                self.assertEqual(caught, [])

    def test_parse_float_inf(self):
        self.assertLiteralStatementEqual('inf', ast.FloatExpression, decimal.Decimal('inf'))

    def test_parse_float_nan(self):
        statement = self._parse('nan', self.context)
        self.assertIsInstance(statement, ast.Statement, msg='the parser did not return a statement')
        self.assertIsInstance(statement.expression, ast.FloatExpression, msg='the statement expression is not the correct literal type')
        self.assertTrue(math.isnan(statement.expression.value), msg='the statement expression is not nan')

    def test_parse_mapping(self):
        self.assertLiteralStatementEvalEqual('{}', {})
        self.assertLiteralStatementEvalEqual('{"one": 1}', {'one': decimal.Decimal('1')})
        self.assertLiteralStatementEvalEqual('{"one": 1,}', {'one': decimal.Decimal('1')})
        self.assertLiteralStatementEvalEqual('{"one": 1, "two": 2, "one": 1.11}', {'two': decimal.Decimal('2'), 'one': decimal.Decimal('1.11')})
        with self.assertRaises(errors.EngineError):
            self._parse('{ {1: asdfsadfasd}: "compound key" }', self.context)

    def test_parse_null(self):
        self.assertLiteralStatementEqual('null', ast.NullExpression, None)

    def test_parse_set(self):
        self.assertLiteralStatementEvalEqual("{1}", set([decimal.Decimal('1')]))
        self.assertLiteralStatementEvalEqual("{'Alice', 'Bob'}", set(['Alice', 'Bob']))

    def test_parse_string(self):
        self.assertLiteralStatementEqual("'Alice'", ast.StringExpression, 'Alice')
        self.assertLiteralStatementEqual('"Alice"', ast.StringExpression, 'Alice')

        self.assertLiteralStatementEqual("s'Alice'", ast.StringExpression, 'Alice')
        self.assertLiteralStatementEqual('s"Alice"', ast.StringExpression, 'Alice')

    def test_parse_string_attributes(self):
        self.assertLiteralStatementEvalEqual('s"".is_empty', True)
        self.assertLiteralStatementEvalEqual('s"Alice".length', decimal.Decimal('5'))

    def test_parse_string_escapes(self):
        self.assertLiteralStatementEqual("'Alice\\\'s'", ast.StringExpression, 'Alice\'s')
        self.assertLiteralStatementEqual('"Alice\'s"', ast.StringExpression, 'Alice\'s')
        with self.assertRaises(errors.StringSyntaxError):
            self._parse('"\\xyz"', self.context)

    def test_parse_string_escapes_unknown(self):
        # unknown escapes keep their backslash, like in python but without the warning
        self.assertStringLiteralEqual(r'"\."', '\\.')
        self.assertStringLiteralEqual(r'"^joe\.blogs$"', '^joe\\.blogs$')
        self.assertStringLiteralEqual(r"'\q\8\9\ \{\}'", '\\q\\8\\9\\ \\{\\}')
        self.assertStringLiteralEqual(r's"\d+\s*\w"', '\\d+\\s*\\w')
        self.assertStringLiteralEqual(r'"\\."', '\\.')
        self.assertStringLiteralEqual(r'"\\\."', '\\\\.')
        self.assertStringLiteralEqual(r'"\.\t\x41\u00e9\N{LATIN SMALL LETTER A}\."', '\\.\tA\u00e9a\\.')
        # known escapes still decode
        self.assertStringLiteralEqual(
                r'"\a\b\f\n\r\t\v\\\'\"\x41\u0041\U00000041\N{LATIN CAPITAL LETTER A}\101"',
                '\a\b\f\n\r\t\v\\\'"AAAAA'
        )
        # a backslash before a non-ascii or control character is kept along with the escape for that character
        self.assertStringLiteralEqual('"\\\u00e9"', '\\xe9')
        self.assertStringLiteralEqual('"\\\t"', '\\t')
        # an unknown escape doesn't make an invalid escape valid
        for string in (r'"\x4\."', r'"\u12\."', r'"\N{\.}"', r'"\N{LATIN SMALL LETTER A\}"', r'"\N\."'):
            with self.subTest(string=string), self.assertRaises(errors.StringSyntaxError):
                self._parse(string, self.context)

    def test_parse_string_escapes_octal(self):
        self.assertStringLiteralEqual(r'"\0\7\101\377"', '\x00\x07A\xff')
        # escapes above \377 are the characters up to U+01FF, like in python but without the warning
        self.assertStringLiteralEqual(r'"\400"', '\u0100')
        self.assertStringLiteralEqual(r'"\777"', '\u01ff')
        self.assertStringLiteralEqual(r'"\400\.\8"', '\u0100\\.\\8')
        # an octal escape has at most three digits
        self.assertStringLiteralEqual(r'"\4001\1234\18"', '\u0100' + '1' + 'S4' + '\x01' + '8')
        self.assertStringLiteralEqual(r'"\\400\\\400"', '\\400\\\u0100')

    def test_parse_string_raw(self):
        self.assertLiteralStatementEqual("r'Alice'", ast.StringExpression, 'Alice')
        self.assertLiteralStatementEqual('r"Alice"', ast.StringExpression, 'Alice')
        # backslashes are literal in raw strings
        self.assertLiteralStatementEqual("r'\\w'", ast.StringExpression, '\\w')
        self.assertLiteralStatementEqual("r'\\n'", ast.StringExpression, '\\n')
        self.assertLiteralStatementEqual("r'C:\\path\\to\\file'", ast.StringExpression, 'C:\\path\\to\\file')

    def test_parse_xxx_edge_cases(self):
        # test the safe getattr parsing for weird edge cases
        self.assertLiteralStatementEqual('null&.doesnotexist', ast.NullExpression, None)
        self.assertLiteralStatementEqual('2&.0', ast.FloatExpression, decimal.Decimal('0'))
        self.assertLiteralStatementEqual('1 & .0', ast.FloatExpression, decimal.Decimal('0'))
        self.assertLiteralStatementEqual('"test"&.length', ast.FloatExpression, decimal.Decimal('4'))
        self.assertLiteralStatementEqual('("test").length', ast.FloatExpression, decimal.Decimal('4'))
        with self.assertRaises(errors.RuleSyntaxError):
            self.assertLiteralStatementEqual('"test"(.length)', ast.FloatExpression, decimal.Decimal('4'))
        with self.assertRaises(errors.RuleSyntaxError):
            self.assertLiteralStatementEqual('"test".(length)', ast.FloatExpression, decimal.Decimal('4'))

if __name__ == '__main__':
    unittest.main()
