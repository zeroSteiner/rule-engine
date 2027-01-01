#!/usr/bin/env python3
# -*- coding: utf-8 -*-
#
#  tests/ast/expression/miscellaneous.py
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

import collections
import datetime
import decimal
import itertools
import random
import string
import unittest
import warnings

from .literal import context, trueish, falseish
import rule_engine.ast as ast
import rule_engine.engine as engine
import rule_engine.errors as errors
import rule_engine.types as types

import dateutil.tz

__all__ = (
        'CommentExpressionTests',
        'ComprehensionExpressionTests',
        'ContainsExpressionTests',
        'GetItemExpressionTests',
        'GetSliceExpressionTests',
        'NullablePropagationTests',
        'SymbolExpressionTests',
        'SymbolExpressionConversionTests',
        'TernaryExpressionTests',
        'UnaryExpressionTests'
)

class CommentExpressionTests(unittest.TestCase):
    def test_ast_expression_comment(self):
        value = ''.join(random.choice(string.ascii_letters) for _ in range(10))
        comment = ast.Comment(value)
        self.assertIn(value, repr(comment))

class ComprehensionExpressionTests(unittest.TestCase):
    def test_ast_conditional_comprehension(self):
        iterable = (None,)
        iterable_expression = ast.LiteralExpressionBase.from_value(context, iterable)
        comprehension = ast.ComprehensionExpression(
                context,
                ast.NullExpression(context),
                'test',
                iterable_expression,
                condition=ast.SymbolExpression(context, 'test')
        )
        self.assertEqual(comprehension.evaluate(None), ())

    def test_ast_conditional_comprehension_error(self):
        iterable_expression = ast.SymbolExpression(context, 'iterable')
        comprehension = ast.ComprehensionExpression(
                context,
                ast.NullExpression(context),
                'member',
                iterable_expression
        )
        with self.assertRaises(errors.EvaluationError):
            comprehension.evaluate({'iterable': None})

    def test_ast_unconditional_comprehension(self):
        iterable = (None,)
        iterable_expression = ast.LiteralExpressionBase.from_value(context, iterable)
        comprehension = ast.ComprehensionExpression(context, ast.NullExpression(context), 'test', iterable_expression)
        self.assertEqual(comprehension.evaluate(None), iterable)

    def test_ast_comprehension_result_type(self):
        iterable = (None,)
        iterable_expression = ast.LiteralExpressionBase.from_value(context, iterable)

        comprehension = ast.ComprehensionExpression(context, ast.NullExpression(context), 'test', iterable_expression)
        self.assertEqual(comprehension.result_type, types.DataType.ARRAY(types.DataType.NULL))

        comprehension = ast.ComprehensionExpression(context, ast.FloatExpression(context, 1), 'test', iterable_expression)
        self.assertEqual(comprehension.result_type, types.DataType.ARRAY(types.DataType.FLOAT))

class ContainsExpressionTests(unittest.TestCase):
    def test_ast_expression_contains(self):
        container = ast.LiteralExpressionBase.from_value(context, range(3))

        member = ast.FloatExpression(context, 1.0)
        contains = ast.ContainsExpression(context, container, member)
        self.assertTrue(contains.evaluate(None))
        self.assertIsInstance(contains.reduce(), ast.BooleanExpression)

        member = ast.FloatExpression(context, -1.0)
        contains = ast.ContainsExpression(context, container, member)
        self.assertFalse(contains.evaluate(None))
        self.assertIsInstance(contains.reduce(), ast.BooleanExpression)

        container = ast.StringExpression(context, 'Rule Engine')

        member = ast.StringExpression(context, ' ')
        self.assertTrue(ast.ContainsExpression(context, container, member).evaluate(None))

        member = ast.StringExpression(context, 'x')
        self.assertFalse(ast.ContainsExpression(context, container, member).evaluate(None))

    def test_ast_expression_contains_member_types(self):
        # the in operator agrees with ==, a BOOLEAN value is not equal to 1 or 0
        thing = {'ints': {0, 1}, 'bools': {True}, 'tuples': {(1, 2), (True,)}}
        for text in (
            'true in [1]',
            'false in [0]',
            '1 in [true]',
            'true in {1}',
            '0 in {false}',
            'true in {1: "a"}',
            '[true] in [[1]]',
            '[true] in {[1]}',
            '[[1], true] in [[[1], 1]]',
            '{true} in [{1}]',
            '{"a": true} in [{"a": 1}]',
            'null in [0]',
            'true in ints',
            'false in ints',
            '1 in bools',
            '[1] in tuples',
            '[true, 2] in tuples'
        ):
            with self.subTest(text=text):
                self.assertFalse(engine.Rule(text).evaluate(thing))
                self.assertTrue(engine.Rule(text.replace(' in ', ' not in ', 1)).evaluate(thing))
        for text in (
            'true in [1, true]',
            '1 in [true, 1]',
            'true in {true}',
            'true in {true: "a"}',
            '[true] in [[true]]',
            '[1] in {[1]}',
            '{1} in [{1}]',
            '{"a": true} in [{"a": true}]',
            '1 in ints',
            '0 in ints',
            'true in bools',
            '[1, 2] in tuples',
            '[true] in tuples'
        ):
            with self.subTest(text=text):
                self.assertTrue(engine.Rule(text).evaluate(thing))
                self.assertFalse(engine.Rule(text.replace(' in ', ' not in ', 1)).evaluate(thing))

    def test_ast_expression_contains_set_types(self):
        # a set and a frozenset with the same members are both SET values and are equal
        for thing in (
            {'m': {True}, 'c': {frozenset({True})}},
            {'m': {1}, 'c': [frozenset({1})]},
            {'m': frozenset({1}), 'c': [{1}]},
            {'m': {(1, 2)}, 'c': [frozenset({(1, 2)})]}
        ):
            with self.subTest(thing=thing):
                self.assertTrue(engine.Rule('m in c').evaluate(thing))
                self.assertFalse(engine.Rule('m not in c').evaluate(thing))
                self.assertTrue(engine.Rule('m == c[0]').evaluate(dict(thing, c=list(thing['c']))))
        for thing in (
            {'m': {True}, 'c': {frozenset({1})}},
            {'m': {1}, 'c': [frozenset({True})]}
        ):
            with self.subTest(thing=thing):
                self.assertFalse(engine.Rule('m in c').evaluate(thing))
                self.assertTrue(engine.Rule('m not in c').evaluate(thing))

    def test_ast_expression_contains_error(self):
        container = ast.StringExpression(context, 'Rule Engine')
        member = ast.FloatExpression(context, 1.0)
        with self.assertRaises(errors.EvaluationError):
            ast.ContainsExpression(context, container, member).evaluate(None)

        container = ast.FloatExpression(context, 1.0)
        with self.assertRaises(errors.EvaluationError):
            ast.ContainsExpression(context, container, member).evaluate(None)

class GetItemExpressionTests(unittest.TestCase):
    containers = {
            types.DataType.ARRAY:   ast.LiteralExpressionBase.from_value(context, ['one', 'two']),  # ARRAY
            types.DataType.BYTES:   ast.LiteralExpressionBase.from_value(context, b'Rule Engine!'), # BYTES
            types.DataType.MAPPING: ast.LiteralExpressionBase.from_value(context, {'foo': 'bar'}),  # MAPPING
            types.DataType.STRING:  ast.LiteralExpressionBase.from_value(context, 'Rule Engine!')   # STRING
    }
    def test_ast_expression_getitem(self):
        container = self.containers[types.DataType.ARRAY]
        item_0 = ast.FloatExpression(context, 0.0)
        get_item = ast.GetItemExpression(context, container, item_0)
        self.assertEqual(get_item.evaluate(None), 'one')
        self.assertIsInstance(get_item.reduce(), ast.StringExpression)

        item_n1 = ast.FloatExpression(context, -1.0)
        get_item = ast.GetItemExpression(context, container, item_n1)
        self.assertEqual(get_item.evaluate(None), 'two')
        self.assertIsInstance(get_item.reduce(), ast.StringExpression)

        container = self.containers[types.DataType.STRING]
        get_item = ast.GetItemExpression(context, container, item_0)
        self.assertEqual(get_item.evaluate(None), 'R')
        self.assertIsInstance(get_item.reduce(), ast.StringExpression)

        get_item = ast.GetItemExpression(context, container, item_n1)
        self.assertEqual(get_item.evaluate(None), '!')
        self.assertIsInstance(get_item.reduce(), ast.StringExpression)

    def test_ast_expression_getitem_mapping(self):
        container = self.containers[types.DataType.MAPPING]
        item = ast.StringExpression(context, 'foo')
        get_item = ast.GetItemExpression(context, container, item)
        self.assertEqual(get_item.evaluate(None), 'bar')
        self.assertIsInstance(get_item.reduce(), ast.StringExpression)

    def test_ast_expression_getitem_error(self):
        for container in self.containers.values():
            member = ast.FloatExpression(context, 100.0)
            with self.assertRaises(errors.LookupError):
                ast.GetItemExpression(context, container, member).evaluate(None)
            member = ast.FloatExpression(context, 1.1)
            with self.assertRaises(errors.EvaluationError):
                ast.GetItemExpression(context, container, member).evaluate(None)
            member = ast.NullExpression(context)
            with self.assertRaises(errors.EvaluationError):
                ast.GetItemExpression(context, container, member)

    def test_ast_expression_getitem_safe(self):
        sym_name = ''.join(random.choice(string.ascii_letters) for _ in range(10))
        container = ast.SymbolExpression(context, sym_name)
        member = ast.FloatExpression(context, 0)
        get_item = ast.GetItemExpression(context, container, member)
        with self.assertRaises(errors.EvaluationError):
            get_item.evaluate({sym_name: None})
        get_item = ast.GetItemExpression(context, container, member, safe=True)
        self.assertIsNone(get_item.evaluate({sym_name: None}))

        get_item = ast.GetItemExpression(context, container, member, safe=True)
        self.assertIsNone(get_item.evaluate({sym_name: ''}))

    def test_ast_expression_getitem_reduces(self):
        container = ast.MappingExpression(context, (('one', 1), ('two', 2)))
        member = ast.FloatExpression(context, 0)
        with self.assertRaises(errors.LookupError):
            get_item = ast.GetItemExpression(context, container, member)
        get_item = ast.GetItemExpression(context, container, member, safe=True)
        self.assertIsInstance(get_item.reduce(), ast.NullExpression)

class GetSliceExpressionTests(unittest.TestCase):
    def test_ast_expression_getslice(self):
        ary_value = tuple(random.choice(string.ascii_letters) for _ in range(12))
        str_value = ''.join(ary_value)
        byt_value = str_value.encode()
        cases = (
                (ary_value, byt_value, str_value),
                (None,  0,  2),
                (None, -1, -3),
        )
        for container, start, end in itertools.product(*cases):
            get_slice = ast.GetSliceExpression(
                    context,
                    ast.LiteralExpressionBase.from_value(context, container),
                    start=(None if start is None else ast.LiteralExpressionBase.from_value(context, start)),
                    stop=(None if end is None else ast.LiteralExpressionBase.from_value(context, end))
            )
            self.assertEqual(get_slice.evaluate({}), container[start:end])

    def test_ast_expression_getslice_error(self):
        with self.assertRaises(errors.EvaluationError):
            ast.GetSliceExpression(context, ast.LiteralExpressionBase.from_value(context, 1.0))
        with self.assertRaises(errors.EvaluationError):
            ast.GetSliceExpression(context, ast.LiteralExpressionBase.from_value(context, None))
        with self.assertRaises(errors.EvaluationError):
            ast.GetSliceExpression(context, ast.LiteralExpressionBase.from_value(context, True))

    def test_ast_expression_getslice_safe(self):
        sym_name = ''.join(random.choice(string.ascii_letters) for _ in range(10))
        container = ast.SymbolExpression(context, sym_name)
        start = ast.FloatExpression(context, 0)
        stop = ast.FloatExpression(context, -1)
        get_slice = ast.GetSliceExpression(context, container, start, stop)
        with self.assertRaises(errors.EvaluationError):
            get_slice.evaluate({sym_name: None})
        get_slice = ast.GetSliceExpression(context, container, start, stop, safe=True)
        self.assertIsNone(get_slice.evaluate({sym_name: None}))

class SymbolExpressionTests(unittest.TestCase):
    def setUp(self):
        self.sym_aryname = ''.join(random.choice(string.ascii_letters) for _ in range(12))
        self.sym_aryvalue = [1.0, 2.0]
        self.sym_aryname_nontyped = ''.join(random.choice(string.ascii_letters) for _ in range(12))
        self.sym_aryvalue_nontyped = self.sym_aryvalue
        self.sym_aryname_nullable = ''.join(random.choice(string.ascii_letters) for _ in range(12))
        self.sym_aryvalue_nullable = [1.0, 2.0, None]
        self.sym_strname = ''.join(random.choice(string.ascii_letters) for _ in range(10))
        self.sym_strvalue = ''.join(random.choice(string.ascii_letters) for _ in range(10))

    def _type_resolver(self, name):
        if name == self.sym_aryname:
            return types.DataType.ARRAY(types.DataType.FLOAT)
        elif name == self.sym_aryname_nontyped:
            return types.DataType.ARRAY
        elif name == self.sym_aryname_nullable:
            return types.DataType.ARRAY(types.DataType.NULLABLE(types.DataType.FLOAT))
        elif name == self.sym_strname:
            return types.DataType.STRING
        return types.DataType.UNDEFINED

    def test_ast_expression_symbol(self):
        symbol = ast.SymbolExpression(engine.Context(), self.sym_strname)
        self.assertIs(symbol.result_type, types.DataType.UNDEFINED)
        self.assertEqual(symbol.name, self.sym_strname)
        self.assertEqual(symbol.evaluate({self.sym_strname: self.sym_strvalue}), self.sym_strvalue)

    def test_ast_expression_symbol_scope(self):
        symbol = ast.SymbolExpression(context, 'test', scope='built-in')
        expression = ast.GetAttributeExpression(context, symbol, 'one')
        value = expression.evaluate(None)
        self.assertIsInstance(value, decimal.Decimal)
        self.assertEqual(value, 1.0)

    def test_ast_expression_symbol_scope_error(self):
        symbol = ast.SymbolExpression(context, 'fake-name', scope='fake-scope')
        try:
            symbol.evaluate(None)
        except errors.SymbolResolutionError as error:
            self.assertEqual(error.symbol_name, 'fake-name')
            self.assertEqual(error.symbol_scope, 'fake-scope')
        else:
            self.fail('SymbolResolutionError was not raised')

    def test_ast_expression_symbol_type(self):
        context = engine.Context(type_resolver=self._type_resolver)
        symbol = ast.SymbolExpression(context, self.sym_strname)
        self.assertIs(symbol.result_type, types.DataType.STRING)
        self.assertEqual(symbol.name, self.sym_strname)
        self.assertEqual(symbol.evaluate({self.sym_strname: self.sym_strvalue}), self.sym_strvalue)

    def test_ast_expression_symbol_type_errors(self):
        context = engine.Context(type_resolver=self._type_resolver)
        symbol = ast.SymbolExpression(context, self.sym_strname)
        self.assertIs(symbol.result_type, types.DataType.STRING)
        self.assertEqual(symbol.name, self.sym_strname)
        with self.assertRaises(errors.SymbolTypeError):
            self.assertEqual(symbol.evaluate({self.sym_strname: not self.sym_strvalue}), self.sym_strvalue)
        self.assertIsNone(symbol.evaluate({self.sym_strname: None}))

        symbol = ast.SymbolExpression(context, self.sym_aryname)
        with self.assertRaises(errors.SymbolTypeError):
            symbol.evaluate({self.sym_aryname: self.sym_aryvalue_nullable})
        try:
            symbol.evaluate({self.sym_aryname: self.sym_aryvalue})
        except errors.SymbolTypeError:
            self.fail('raises SymbolTypeError when it should not')

        symbol = ast.SymbolExpression(context, self.sym_aryname_nontyped)
        try:
            symbol.evaluate({self.sym_aryname_nontyped: self.sym_aryvalue})
            symbol.evaluate({self.sym_aryname_nontyped: self.sym_aryvalue_nontyped})
            symbol.evaluate({self.sym_aryname_nontyped: self.sym_aryvalue_nullable})
        except errors.SymbolTypeError:
            self.fail('raises SymbolTypeError when it should not')

        symbol = ast.SymbolExpression(context, self.sym_aryname_nullable)
        try:
            symbol.evaluate({self.sym_aryname_nullable: self.sym_aryvalue})
            symbol.evaluate({self.sym_aryname_nullable: self.sym_aryvalue_nullable})
        except errors.SymbolTypeError:
            self.fail('raises SymbolTypeError when it should not')

    def test_ast_expression_symbol_type_mapping_null_keys(self):
        DataType = types.DataType
        def evaluate(data_type, value):
            context = engine.Context(type_resolver={'thing': data_type})
            return ast.SymbolExpression(context, 'thing').evaluate({'thing': value})

        # a None key is valid when the key type allows it
        for data_type, value in (
                (DataType.MAPPING(DataType.UNDEFINED, DataType.STRING), {None: 'b'}),
                (DataType.MAPPING(DataType.UNDEFINED, DataType.STRING), {None: 'b', 'a': 'c'}),
                (DataType.MAPPING(DataType.NULL, DataType.STRING), {None: 'b'}),
        ):
            self.assertEqual(evaluate(data_type, value), value)

        # but not when it doesn't, and not alongside a None value
        for data_type, value in (
                (DataType.MAPPING(DataType.STRING, DataType.STRING), {None: 'b'}),
                (DataType.MAPPING(DataType.FLOAT, DataType.STRING), {None: 'b'}),
                (DataType.MAPPING(DataType.UNDEFINED, DataType.STRING), {None: None, 'a': 'b'}),
        ):
            with self.assertRaises(errors.SymbolTypeError):
                evaluate(data_type, value)

    def _evaluate_recording_warnings(self, rule, thing):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            result = rule.evaluate(thing)
        return result, [warning for warning in caught if issubclass(warning.category, DeprecationWarning)]

    def test_ast_expression_symbol_type_null_member_deprecation(self):
        DataType = types.DataType
        S = DataType.STRING
        cases = (
                # (data type, value, kind of member, its type)
                (DataType.MAPPING(S, S), {'a': None}, 'value', 'STRING'),
                (DataType.MAPPING(S, S), {'a': None, 'b': 'c'}, 'value', 'STRING'),
                (DataType.MAPPING(S, DataType.NULLABLE(S)), {None: 'b'}, 'key', 'STRING'),
                (DataType.MAPPING(S), {None: 'b'}, 'key', 'STRING'),
                (DataType.MAPPING(DataType.FLOAT, S), {1: None}, 'value', 'STRING'),
                (DataType.NULLABLE(DataType.MAPPING(S, S)), {'a': None}, 'value', 'STRING'),
                (DataType.ARRAY(S), (None,), 'member', 'STRING'),
                (DataType.ARRAY(S), ('a', 1, None), 'member', 'STRING'),
                (DataType.SET(S), {None}, 'member', 'STRING'),
                (DataType.MAPPING(S, DataType.ARRAY(S)), {'a': None}, 'value', 'ARRAY'),
                (DataType.MAPPING(S, DataType.ARRAY(S)), {'a': ('x', None)}, 'member', 'STRING'),
                (DataType.MAPPING(S, DataType.MAPPING(S, S)), {'a': {None: 'c'}}, 'key', 'STRING'),
                (DataType.MAPPING(DataType.ARRAY(S), S), {('a', None): 'b'}, 'member', 'STRING'),
                (DataType.ARRAY(DataType.ARRAY(S)), ((None,),), 'member', 'STRING'),
                (DataType.ARRAY(DataType.NULLABLE(DataType.ARRAY(S))), (('x', None),), 'member', 'STRING'),
                (DataType.ARRAY(DataType.MAPPING(S, S)), ({'a': None, 'b': 'c'},), 'value', 'STRING'),
                (DataType.SET(DataType.ARRAY(S)), {('x', None)}, 'member', 'STRING'),
                # sequences that aren't coerced to tuples
                (DataType.ARRAY(S), collections.deque([None]), 'member', 'STRING'),
                (DataType.ARRAY(S), collections.UserList([None, None]), 'member', 'STRING'),
                (DataType.MAPPING(S, DataType.ARRAY(S)), {'a': collections.deque(['x', None])}, 'member', 'STRING'),
        )
        for data_type, value, kind, member_type_name in cases:
            with self.subTest(data_type=data_type, value=value):
                context = engine.Context(type_resolver={'thing': data_type})
                result, caught = self._evaluate_recording_warnings(engine.Rule('thing', context=context), {'thing': value})
                self.assertEqual(result, value)
                self.assertEqual(len(caught), 1)
                message = str(caught[0].message)
                self.assertIn("symbol 'thing' resolved to a value with a null {0} where the {0} type ({1})".format(kind, member_type_name), message)
                self.assertIn('will raise SymbolTypeError in v6.0', message)
                self.assertIn('UNDEFINED' if kind == 'key' else 'DataType.NULLABLE(...)', message)
                # the warning points at the code that evaluated the rule
                self.assertEqual(caught[0].filename, __file__)

    def test_ast_expression_symbol_type_null_member_deprecation_once(self):
        DataType = types.DataType
        type_resolver = {'one': DataType.ARRAY(DataType.STRING), 'two': DataType.ARRAY(DataType.STRING)}
        context = engine.Context(type_resolver=type_resolver)
        rule = engine.Rule('one', context=context)
        self.assertEqual(len(self._evaluate_recording_warnings(rule, {'one': (None,)})[1]), 1)
        self.assertEqual(len(self._evaluate_recording_warnings(rule, {'one': (None,)})[1]), 0)
        self.assertEqual(len(self._evaluate_recording_warnings(engine.Rule('one == one', context=context), {'one': (None,)})[1]), 0)
        # another symbol and another context are warned about separately
        self.assertEqual(len(self._evaluate_recording_warnings(engine.Rule('two', context=context), {'two': (None,)})[1]), 1)
        context = engine.Context(type_resolver=type_resolver)
        self.assertEqual(len(self._evaluate_recording_warnings(engine.Rule('one', context=context), {'one': (None,)})[1]), 1)
        # the context checks again under its lock, for symbols evaluated in more than one thread at once
        context = engine.Context()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            context._warn_null_member('one', None, 'member', DataType.STRING)
            context._warn_null_member('one', None, 'member', DataType.STRING)
        self.assertEqual(len(caught), 1)

    def test_ast_expression_symbol_type_null_member_deprecation_as_error(self):
        # when the warning is turned into an error, every evaluation raises it, like the standard library's warnings
        context = engine.Context(type_resolver={'thing': types.DataType.ARRAY(types.DataType.STRING)})
        rule = engine.Rule('thing', context=context)
        with warnings.catch_warnings():
            warnings.simplefilter('error', DeprecationWarning)
            for _ in range(2):
                with self.assertRaises(DeprecationWarning):
                    rule.evaluate({'thing': (None,)})
        self.assertEqual(context._null_member_warned, set())

    def test_ast_expression_symbol_type_null_member_deprecation_assignments(self):
        # variables assigned by a comprehension aren't walked again, so only the symbol the value came from warns
        DataType = types.DataType
        type_resolver = {'thing': DataType.ARRAY(DataType.ARRAY(DataType.STRING)), 'v': DataType.ARRAY(DataType.STRING)}
        context = engine.Context(type_resolver=type_resolver)
        rule = engine.Rule('[v for v in thing]', context=context)
        result, caught = self._evaluate_recording_warnings(rule, {'thing': ((None,),)})
        self.assertEqual(result, ((None,),))
        self.assertEqual(len(caught), 1)
        self.assertIn("symbol 'thing'", str(caught[0].message))
        # and a top-level symbol of the same name is still warned about
        result, caught = self._evaluate_recording_warnings(engine.Rule('v', context=context), {'v': (None,)})
        self.assertEqual(len(caught), 1)
        self.assertIn("symbol 'v'", str(caught[0].message))

    def test_ast_expression_symbol_type_null_member_no_deprecation(self):
        DataType = types.DataType
        S = DataType.STRING
        cases = (
                (DataType.MAPPING(S, S), {'a': 'b'}),
                (DataType.MAPPING(S, S), {}),
                (DataType.MAPPING(S, DataType.NULLABLE(S)), {'a': None}),
                (DataType.MAPPING(DataType.UNDEFINED, S), {None: 'b'}),
                (DataType.MAPPING(S), {'a': None}),
                (DataType.MAPPING, {None: None}),
                (DataType.ARRAY(S), ('a', 1)),
                (DataType.ARRAY(DataType.NULLABLE(S)), ('a', None)),
                (DataType.ARRAY(DataType.NULL), (None,)),
                (DataType.ARRAY(DataType.ARRAY(DataType.NULLABLE(S))), (('a', None),)),
                (DataType.ARRAY(DataType.NULLABLE(DataType.ARRAY(S))), (None,)),
                (DataType.ARRAY, (None,)),
                (DataType.ARRAY(S), None),
        )
        for data_type, value in cases:
            with self.subTest(data_type=data_type, value=value):
                context = engine.Context(type_resolver={'thing': data_type})
                result, caught = self._evaluate_recording_warnings(engine.Rule('thing', context=context), {'thing': value})
                self.assertEqual(result, value)
                self.assertEqual(caught, [])
        # untyped symbols
        result, caught = self._evaluate_recording_warnings(engine.Rule('thing'), {'thing': {'a': None, None: 'b'}})
        self.assertEqual(caught, [])
        # values that are rejected raise instead
        context = engine.Context(type_resolver={'thing': DataType.ARRAY(S)})
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            with self.assertRaises(errors.SymbolTypeError):
                engine.Rule('thing', context=context).evaluate({'thing': ('a', None)})
        # $re_groups is exempt, including when every group is None
        rule = engine.Rule(r'word =~ "(c)?b" and $re_groups[0] == null')
        result, caught = self._evaluate_recording_warnings(rule, {'word': 'b'})
        self.assertTrue(result)
        self.assertEqual(caught, [])

class SymbolExpressionConversionTests(unittest.TestCase):
    def setUp(self):
        self.sym_name = ''.join(random.choice(string.ascii_letters) for _ in range(10))
        self.symbol = ast.SymbolExpression(context, self.sym_name)
        self.assertEqual(self.symbol.name, self.sym_name)

    def test_ast_expression_symbol_type_converts_date(self):
        result = self.symbol.evaluate({self.sym_name: datetime.date(2016, 10, 15)})
        self.assertIsInstance(result, datetime.datetime)
        self.assertEqual(result, datetime.datetime(2016, 10, 15, tzinfo=dateutil.tz.tzlocal()))

    def test_ast_expression_symbol_type_converts_int(self):
        result = self.symbol.evaluate({self.sym_name: 1})
        self.assertIsInstance(result, decimal.Decimal)
        self.assertEqual(result, 1.0)

    def test_ast_expression_symbol_type_converts_range(self):
        result = self.symbol.evaluate({self.sym_name: range(3)})
        self.assertIsInstance(result, tuple)
        self.assertEqual(result, (0, 1, 2))

class TernaryExpressionTests(unittest.TestCase):
    left_value = ast.StringExpression(context, 'left')
    right_value = ast.StringExpression(context, 'right')
    def test_ast_expression_ternary(self):
        for value in trueish:
            ternary = ast.TernaryExpression(context, value, case_true=self.left_value, case_false=self.right_value)
            self.assertEqual(ternary.evaluate(None), self.left_value.value)
        for value in falseish:
            ternary = ast.TernaryExpression(context, value, case_true=self.left_value, case_false=self.right_value)
            self.assertEqual(ternary.evaluate(None), self.right_value.value)

class UnaryExpressionTests(unittest.TestCase):
    def test_ast_expression_unary(self):
        with self.assertRaises(ValueError):
            ast.UnaryExpression(context, 'type', ast.NullExpression(context))

    def test_ast_expression_unary_not(self):
        for value in trueish:
            unary = ast.UnaryExpression(context, 'not', value)
            self.assertFalse(unary.evaluate(None))
        for value in falseish:
            unary = ast.UnaryExpression(context, 'not', value)
            self.assertTrue(unary.evaluate(None))

    def test_ast_expression_unary_uminus(self):
        for value in trueish:
            if not isinstance(value, (ast.FloatExpression, ast.TimedeltaExpression)):
                continue
            unary = ast.UnaryExpression(context, 'uminus', value)
            result = unary.evaluate(None)
            self.assertTrue(result)
            self.assertNotEqual(result, value.value)
        for value in falseish:
            if not isinstance(value, (ast.FloatExpression, ast.TimedeltaExpression)):
                continue
            unary = ast.UnaryExpression(context, 'uminus', value)
            result = unary.evaluate(None)
            self.assertFalse(result)
            self.assertEqual(result, value.value)

    def test_ast_expresison_unary_minus_type_errors(self):
        for value in trueish + falseish:
            if isinstance(value, (ast.FloatExpression, ast.TimedeltaExpression)):
                continue
            unary = ast.UnaryExpression(context, 'uminus', value)
            with self.assertRaises(errors.EvaluationError):
                unary.evaluate(None)

class NullablePropagationTests(unittest.TestCase):
    """Exercise parse-time rejection of NULLABLE(T) operands across AST operators."""
    def setUp(self):
        self.sym_nullable_float = 'n'
        self.sym_float = 'f'
        self.sym_nullable_str = 's'
        self.sym_nullable_ary = 'a'

        def type_resolver(name):
            if name == self.sym_nullable_float:
                return types.DataType.NULLABLE(types.DataType.FLOAT)
            if name == self.sym_float:
                return types.DataType.FLOAT
            if name == self.sym_nullable_str:
                return types.DataType.NULLABLE(types.DataType.STRING)
            if name == self.sym_nullable_ary:
                return types.DataType.NULLABLE(types.DataType.ARRAY(types.DataType.STRING))
            return types.DataType.UNDEFINED
        self.context = engine.Context(type_resolver=type_resolver)

    def _sym(self, name):
        return ast.SymbolExpression(self.context, name)

    def test_arithmetic_rejects_nullable_at_parse_time(self):
        with self.assertRaisesRegex(errors.EvaluationError, r'nullable'):
            ast.AddExpression(self.context, 'add', self._sym(self.sym_nullable_float), self._sym(self.sym_float))

    def test_arithmetic_non_nullable_stays_plain(self):
        expr = ast.AddExpression(self.context, 'add', self._sym(self.sym_float), self._sym(self.sym_float))
        self.assertEqual(expr.result_type, types.DataType.FLOAT)

    def test_arithmetic_comparison_rejects_nullable_at_parse_time(self):
        with self.assertRaisesRegex(errors.EvaluationError, r'nullable'):
            ast.ArithmeticComparisonExpression(self.context, 'lt', self._sym(self.sym_nullable_float), self._sym(self.sym_float))

    def test_equality_comparison_returns_plain_boolean(self):
        expr = ast.ComparisonExpression(self.context, 'eq', self._sym(self.sym_nullable_float), self._sym(self.sym_float))
        self.assertEqual(expr.result_type, types.DataType.BOOLEAN)

    def test_logic_expression_returns_plain_boolean(self):
        expr = ast.LogicExpression(self.context, 'and', self._sym(self.sym_nullable_float), self._sym(self.sym_nullable_float))
        self.assertEqual(expr.result_type, types.DataType.BOOLEAN)

    def test_ternary_propagates_nullable_from_either_branch(self):
        cond = self._sym(self.sym_float)
        expr = ast.TernaryExpression(self.context, cond, self._sym(self.sym_nullable_float), self._sym(self.sym_float))
        self.assertEqual(expr.result_type, types.DataType.NULLABLE(types.DataType.FLOAT))

    def test_getitem_on_nullable_array_rejects_at_parse_time(self):
        item = ast.LiteralExpressionBase.from_value(self.context, 0)
        with self.assertRaisesRegex(errors.EvaluationError, r'nullable'):
            ast.GetItemExpression(self.context, self._sym(self.sym_nullable_ary), item)

    def test_safe_getitem_on_nullable_array_returns_nullable(self):
        item = ast.LiteralExpressionBase.from_value(self.context, 0)
        expr = ast.GetItemExpression(self.context, self._sym(self.sym_nullable_ary), item, safe=True)
        self.assertEqual(expr.result_type, types.DataType.NULLABLE(types.DataType.STRING))

    def test_getslice_on_nullable_array_rejects_at_parse_time(self):
        with self.assertRaisesRegex(errors.EvaluationError, r'nullable'):
            ast.GetSliceExpression(self.context, self._sym(self.sym_nullable_ary))

    def test_safe_getslice_on_nullable_array_returns_nullable(self):
        expr = ast.GetSliceExpression(self.context, self._sym(self.sym_nullable_ary), safe=True)
        self.assertEqual(expr.result_type, types.DataType.NULLABLE(types.DataType.ARRAY(types.DataType.STRING)))

    def test_function_call_rejects_nullable_argument_at_parse_time(self):
        fn_type = types.DataType.FUNCTION(
                'upper',
                return_type=types.DataType.STRING,
                argument_types=(types.DataType.STRING,),
                minimum_arguments=1
        )
        fake_fn_literal = ast.LiteralExpressionBase.from_value(self.context, lambda s: s.upper())
        fake_fn_literal.result_type = fn_type
        with self.assertRaisesRegex(errors.FunctionCallError, r'nullable'):
            ast.FunctionCallExpression(self.context, fake_fn_literal, (self._sym(self.sym_nullable_str),))

    def test_get_attribute_on_nullable_object_rejects_at_parse_time(self):
        nested_schema = types.DataType.OBJECT('Inner', attributes={'name': types.DataType.STRING})
        outer_schema = types.DataType.OBJECT('Outer', attributes={
                'inner': types.DataType.NULLABLE(nested_schema),
        })
        ctx = engine.Context(
                type_resolver=lambda name: outer_schema if name == 'outer' else types.DataType.UNDEFINED,
        )
        outer_sym = ast.SymbolExpression(ctx, 'outer')
        inner_attr = ast.GetAttributeExpression(ctx, outer_sym, 'inner')
        self.assertEqual(inner_attr.result_type, types.DataType.NULLABLE(nested_schema))
        with self.assertRaisesRegex(errors.EvaluationError, r'nullable'):
            ast.GetAttributeExpression(ctx, inner_attr, 'name')
        safe_name_attr = ast.GetAttributeExpression(ctx, inner_attr, 'name', safe=True)
        self.assertEqual(safe_name_attr.result_type, types.DataType.NULLABLE(types.DataType.STRING))

    def test_unary_minus_rejects_nullable_at_parse_time(self):
        with self.assertRaisesRegex(errors.EvaluationError, r'nullable'):
            ast.UnaryExpression(self.context, 'uminus', self._sym(self.sym_nullable_float))

    def test_regex_ops_reject_nullable_at_parse_time(self):
        ctx = engine.Context(type_resolver=lambda name: types.DataType.NULLABLE(types.DataType.STRING) if name == 'name' else types.DataType.UNDEFINED)
        for op in ('=~', '!~', '=~~', '!~~'):
            with self.subTest(op=op), self.assertRaisesRegex(errors.EvaluationError, r'nullable'):
                engine.Rule(f"name {op} 'foo'", context=ctx)

    def test_containment_nullable_member_is_allowed(self):
        ctx = engine.Context(type_resolver=lambda name: {
            'name': types.DataType.NULLABLE(types.DataType.STRING),
            'names': types.DataType.ARRAY(types.DataType.STRING),
        }.get(name, types.DataType.UNDEFINED))
        r = engine.Rule('name in names', context=ctx)
        self.assertIsInstance(r.statement.expression, ast.ContainsExpression)
        self.assertFalse(r.evaluate({'name': None, 'names': ['a', 'b']}))
        self.assertTrue(r.evaluate({'name': 'a', 'names': ['a', 'b']}))

    def test_unary_not_nullable_boolean_is_allowed(self):
        ctx = engine.Context(type_resolver=lambda name: types.DataType.NULLABLE(types.DataType.BOOLEAN) if name == 'flag' else types.DataType.UNDEFINED)
        r = engine.Rule('not flag', context=ctx)
        self.assertEqual(r.statement.expression.result_type, types.DataType.BOOLEAN)
        self.assertTrue(r.evaluate({'flag': None}))
        self.assertFalse(r.evaluate({'flag': True}))

    def test_ternary_nullable_condition_is_allowed(self):
        ctx = engine.Context(type_resolver=lambda name: types.DataType.NULLABLE(types.DataType.BOOLEAN) if name == 'flag' else types.DataType.UNDEFINED)
        r = engine.Rule("flag ? 'yes' : 'no'", context=ctx)
        self.assertEqual(r.evaluate({'flag': None}), 'no')
        self.assertEqual(r.evaluate({'flag': True}), 'yes')

    def test_coalesce_non_nullable_with_null_literal_gives_nullable_result(self):
        ctx = engine.Context(type_resolver=lambda name: types.DataType.STRING if name == 'name' else types.DataType.UNDEFINED)
        r = engine.Rule('name ?? null', context=ctx)
        self.assertIsInstance(r.statement.expression.result_type, types._NullableDataTypeDef)

if __name__ == '__main__':
    unittest.main()
