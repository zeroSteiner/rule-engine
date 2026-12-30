Change Log
==========

This document contains notes on the major changes for each version of the Rule Engine. In comparison to the git log,
this list is curated by the development team for note worthy changes.

Version 5.x.x
-------------

Version 5.3.0
^^^^^^^^^^^^^

* The ``//`` operator now rounds towards negative infinity and the result of ``%`` now takes the sign of the divisor, as
  with Python's ``int`` and ``float`` types, so ``-7 // 2`` is ``-4`` and ``-7 % 2`` is ``1``. Previously, operands with
  different signs followed the rules of :py:class:`decimal.Decimal`, which rounds towards zero, contrary to the
  documented floor division semantics. This change was first released in version 5.2.4.
* The ``to_int`` and ``to_flt`` attributes of ``STRING`` values now accept negative numbers, e.g. ``"-10".to_int`` is
  ``-10``. Previously, ``to_flt`` returned ``nan`` and ``to_int`` raised an
  :py:exc:`~rule_engine.errors.EvaluationError`.
* Fixed :py:meth:`~rule_engine.types.DataType.OBJECT.from_sqlalchemy` raising a :py:exc:`ValueError` for models with a
  ``JSON`` column when SQLAlchemy 2.1 is used.
* Additions, subtractions, negations and ordered comparisons without a result, such as ``inf - inf``, ``nan < 1`` and
  dates or times that are out of range, now raise an :py:exc:`~rule_engine.errors.ArithmeticError`, like the other
  arithmetic operators. Ordered comparisons of values without an order, such as ``MAPPING`` values, now raise an
  :py:exc:`~rule_engine.errors.EvaluationError` when the types of the symbols are not known beforehand. Previously,
  Python's own exceptions were raised.
* The ``to_int`` and ``to_flt`` attributes of ``STRING`` values now keep the exact value of strings with a fraction or
  exponent, as ``FLOAT`` literals do. Previously, they were rounded to the precision of a binary float, so
  ``"9007199254740993.0".to_int`` was ``9007199254740992`` and ``"1e400".to_flt`` was ``inf``.
* ``TIMEDELTA`` literals that are too large, such as ``t"P1000000000D"``, now raise an
  :py:exc:`~rule_engine.errors.ArithmeticError`, so :py:meth:`~rule_engine.engine.Rule.is_valid` returns ``False`` for
  them. Previously, Python's :py:exc:`OverflowError` was raised.
* The ``==``, ``!=``, ``in`` and ``not in`` operators now compare the members of ``ARRAY`` and ``SET`` values, and the
  keys and values of ``MAPPING`` values, by type as well as by value at any nesting depth. ``[true] == [1]``,
  ``{true} == {1}``, ``{"a": true} == {"a": 1}``, ``true in [1]``, ``true in {1}`` and ``[true] in [[1]]`` are all
  ``false`` like ``true == 1``. Previously, a ``BOOLEAN`` member was equal to the ``FLOAT`` values ``1`` and ``0``.

  * ``ARRAY`` members and ``MAPPING`` values which are instances of a subclass of :py:class:`str` or
    :py:class:`~datetime.datetime` are no longer equal to the same value of the base type, as was already the case when
    they were compared directly.
  * An ``ARRAY`` member or ``MAPPING`` value which is ``nan`` is no longer equal to itself when both sides hold the same
    Python object.
  * ``SET`` members are only checked to keep ``BOOLEAN`` values apart from ``FLOAT`` values, the two notes above do not
    apply to them.

Version 5.2.0
^^^^^^^^^^^^^

Released :release:`5.2.0` on October 28th, 2026

* Added the *int_max_digits* parameter to :py:class:`~rule_engine.engine.Context` to limit the number of digits an
  integer can have when it is converted to a ``FLOAT`` value. The conversion takes time that grows quadratically with
  the size of the integer, so a short rule could hang the process. Larger integers now raise an
  :py:exc:`~rule_engine.errors.ArithmeticError`. The default of ``None`` uses the interpreter's limit from
  :py:func:`sys.get_int_max_str_digits` and ``0`` disables the limit. :py:func:`~rule_engine.types.coerce_value` and
  :py:func:`~rule_engine.parser.utilities.parse_float` accept it as a keyword-only argument.
* The parser tables are now generated when the wheel is built and are shipped in it, instead of being generated at
  runtime. Nothing is written to the installation directory, so installs work the same way for root and non-root
  users. Building the package now requires ``python-dateutil``.
* The ``==``, ``!=``, ``and`` and ``or`` operators now accept ``BYTES`` and ``FUNCTION`` values, and ``and`` and ``or``
  now accept ``OBJECT`` values, as documented. Rules such as ``b"ab" == b"ab"`` previously raised an
  :py:exc:`~rule_engine.errors.EvaluationError`.
* :py:meth:`~rule_engine.types.DataType.from_type` now maps ``T | None`` type hints to ``NULLABLE(T)`` on Python
  versions 3.10 to 3.13, where it previously raised a :py:exc:`TypeError`.
* The ``to_int`` and ``to_flt`` attributes of ``STRING`` values now accept leading zeros, e.g. ``"02134".to_int`` is
  ``2134``, where they previously raised Python's :py:exc:`SyntaxError`.
* :py:func:`~rule_engine.parser.utilities.parse_float` and the ``$parse_float`` builtin function now raise a
  :py:exc:`~rule_engine.errors.FloatSyntaxError` for binary, octal and hexadecimal values followed by a comment or line
  continuation, such as ``"0x10 # c"``, and no longer cause Python to emit warnings for invalid strings.
* The ``$re_groups`` builtin symbol no longer raises a :py:exc:`~rule_engine.errors.SymbolTypeError` when an optional
  group didn't take part in the match. The member for that group is null.
* The ``ARRAY``, ``SET``, ``MAPPING`` and ``FUNCTION`` data types can now be pickled and copied, as can the ``OBJECT``
  types, :py:class:`~rule_engine.engine.Context` and :py:class:`~rule_engine.engine.Rule` objects that contain them.
  The :py:class:`~rule_engine.types.DataType` constants keep their identity when they are pickled or copied.
* Fixed some edge cases of :py:meth:`~rule_engine.types.DataType.OBJECT.from_dataclass` and
  :py:func:`~rule_engine.engine.type_resolver_from_dataclass`

    * With ``strict=True``, dataclasses nested in the members of a field, such as ``list[Hero | None]`` and
      ``list[list[Address]]``, are now mapped, where they previously raised a :py:exc:`ValueError`.
    * With ``strict=False``, fields that can't be mapped now map to :py:attr:`~rule_engine.types.DataType.UNDEFINED` as
      documented, where some of them previously raised. These include unsupported member types such as
      ``set[Address]``, forward references that can't be resolved and sets of dataclasses that the schema refers to.
    * The values of ``Literal`` type hints are no longer evaluated as code in the dataclass's module.

* :py:exc:`~rule_engine.errors.SymbolTypeError` and :py:exc:`~rule_engine.errors.AttributeTypeError` messages now spell
  out compound data types, e.g. ``ARRAY(FLOAT)`` instead of ``ARRAY``. When an ``ARRAY`` or ``SET`` value has ``None``
  members, the ``is_type`` attribute of a :py:exc:`~rule_engine.errors.SymbolTypeError` now wraps the member type in
  :py:attr:`~rule_engine.types.DataType.NULLABLE`.
* Calling ``str()`` on a :py:exc:`~rule_engine.errors.EngineError` now returns its message instead of the
  arguments it was created with. :py:exc:`~rule_engine.errors.SymbolTypeError`,
  :py:exc:`~rule_engine.errors.AttributeTypeError` and :py:exc:`~rule_engine.errors.RegexSyntaxError` errors can now
  be pickled and copied.
* **Deprecated:** A typed symbol whose value has a ``None`` member where the member type is not nullable, such as
  ``{'a': None}`` for ``MAPPING(STRING, STRING)``, now emits a :py:class:`DeprecationWarning`. These values will raise
  a :py:exc:`~rule_engine.errors.SymbolTypeError` in v6.0. Wrap the member type in
  :py:attr:`~rule_engine.types.DataType.NULLABLE` to allow ``None``.

Version 5.1.0
^^^^^^^^^^^^^

Released :release:`5.1.0` on October 20th, 2026

* Added the :py:class:`~rule_engine.engine.Chain` class for evaluating an object against an ordered list of rules and
  returning the value of the first one that matches, similar to a chain in iptables. See
  :ref:`getting-started-rule-chains` for details.

    * :py:meth:`~rule_engine.engine.Chain.find` returns the :py:class:`~rule_engine.engine.ChainEntry` that matched,
      which can be used to determine which rule was applied, and :py:meth:`~rule_engine.engine.Chain.index` returns its
      position in the chain.
    * When no rule matches and no default value is set, the new :py:exc:`~rule_engine.errors.ChainExhaustedError` is
      raised.
    * Chains can be modified with :py:meth:`~rule_engine.engine.Chain.append`,
      :py:meth:`~rule_engine.engine.Chain.insert`, :py:meth:`~rule_engine.engine.Chain.delete` and
      :py:meth:`~rule_engine.engine.Chain.flush` while other threads evaluate them, and can be pickled.
    * Slicing a chain returns a new chain with the same default value and context.

* Fixed the :py:data:`~rule_engine.errors.UNDEFINED` sentinel losing its identity when pickled or copied. A restored
  :py:class:`~rule_engine.engine.Context` using the default *default_value* would return a stand-in object for missing
  symbols and attributes instead of raising a :py:exc:`~rule_engine.errors.SymbolResolutionError` or
  :py:exc:`~rule_engine.errors.AttributeResolutionError`. Contexts that were pickled by an earlier version are
  corrected when they are loaded.

Version 5.0.0
^^^^^^^^^^^^^

Released :release:`5.0.0` on May 17th, 2026

* **Breaking:** Dropped support for Python versions 3.6, 3.7, 3.8 and 3.9.
* **Breaking:** Changed the precedence of operators to be more aligned with common programming languages.
* **Breaking:** The :ref:`debug-repl` utility now requires development dependencies to be installed.
* **Breaking:** BYTES literals now throw exceptions for invalid escape sequences
* **Breaking:** Removed ``setup.py``; project metadata now lives entirely in ``pyproject.toml`` (PEP 517/621).
* **Breaking:** The ``rule_engine.ast`` module no longer re-exports names from ``rule_engine.types`` (e.g. ``DataType``,
  ``coerce_value``); import them from ``rule_engine`` or ``rule_engine.types`` directly.
* **Breaking:** A symbol typed by a *type_resolver* as an :py:attr:`~rule_engine.types.DataType.ARRAY` or
  :py:attr:`~rule_engine.types.DataType.SET` with a member type no longer accepts ``None`` members unless that type is
  wrapped in :py:attr:`~rule_engine.types.DataType.NULLABLE`. Before 5.0.0, the ``value_type_nullable`` kwarg defaulted
  to ``True``, so a symbol typed as ``ARRAY(STRING)`` could resolve to ``('a', None)``. Now that value raises a
  :py:exc:`~rule_engine.errors.SymbolTypeError` when the symbol is resolved. To accept ``None`` members, use
  ``ARRAY(NULLABLE(STRING))`` (or the deprecated ``value_type_nullable=True`` until v6.0). Rules must then handle the
  nullable members, for example with ``??``, before using them with operators that reject ``NULLABLE`` operands. See the
  :ref:`NULLABLE section<data-types-nullable>` in the Data Types page for details.
* Migrated the development workflow and CI from pipenv to `uv <https://docs.astral.sh/uv/>`_.
* Added support for raw STRING literals using the ``r`` prefix (e.g. ``r'\w+'``).
* Vendored the PLY dependency under ``rule_engine._vendor.ply`` — the upstream project is unmaintained, so the copy
  removes an external install requirement and silences third-party vulnerability reports targeting it.
* Made :py:class:`~rule_engine.engine.Rule` and :py:class:`~rule_engine.engine.Context` objects serializable with
  :py:mod:`pickle`. Transient, unpicklable state (thread-local storage, locks and the builtins table) is recreated on
  restore. Any *type_resolver* or *resolver* callable must itself be picklable, so lambdas and other local functions
  can not be used on a context that needs to be serialized.
* Added the new :py:attr:`~rule_engine.types.DataType.OBJECT` compound data type for user-defined schemas with named,
  typed attributes. See the :ref:`OBJECT section<data-types-object>` in the Data Types page for details.

    * Use :py:meth:`~rule_engine.types.DataType.OBJECT.reference` (or the
      :py:attr:`~rule_engine.types.DataType.OBJECT.self` shorthand sentinel) for self-referential and mutually-recursive
      schemas.
    * Attribute access is validated at parse time against the declared schema.
    * Item access (``obj["name"]``) and containment checks (``"name" in obj``) on ``OBJECT`` values are rejected at
      parse time.
    * ``SET(OBJECT(...))`` is rejected at construction; use ``ARRAY(OBJECT(...))`` instead
    * A custom *accessor* callable can be specified per ``OBJECT`` type (default: :py:func:`getattr`).
    * Added :py:meth:`~rule_engine.types.DataType.OBJECT.from_dataclass` and
      :py:func:`~rule_engine.engine.type_resolver_from_dataclass` for deriving ``OBJECT`` schemas and *type_resolvers*
      automatically from Python :py:func:`~dataclasses.dataclass` definitions, including nullability for
      :py:class:`~typing.Optional` fields and self / mutually-recursive references (closes :issue:`55`).
    * Added :py:meth:`~rule_engine.types.DataType.OBJECT.from_sqlalchemy` and
      :py:func:`~rule_engine.engine.type_resolver_from_sqlalchemy` for deriving ``OBJECT`` schemas and *type_resolvers*
      from SQLAlchemy ORM mapped classes. Columns, relationships, and cycles between mutually-related classes are
      all expanded automatically. SQLAlchemy is an optional dependency; the import is deferred until these entry
      points are called.
    * The ``from_dataclass`` and ``from_sqlalchemy`` entry points (and their ``type_resolver_from_*`` companions)
      accept a ``strict`` keyword argument. The default ``strict=True`` raises :py:exc:`ValueError` on any
      field / column whose type cannot be mapped to a Rule Engine data type; ``strict=False`` falls back to
      :py:attr:`~rule_engine.types.DataType.UNDEFINED`.

* Added :py:class:`~rule_engine.errors.ObjectAttributeError`, a subclass of
  :py:class:`~rule_engine.errors.AttributeResolutionError`, raised when an attribute is not found in an ``OBJECT``
  schema
* Promoted nullability to a first-class type-system construct via the new
  :py:attr:`~rule_engine.types.DataType.NULLABLE` one-argument type constructor. See the
  :ref:`NULLABLE section<data-types-nullable>` in the Data Types page for the full semantics.

    * :py:meth:`~rule_engine.types.DataType.from_type` maps Python's ``Optional[T]`` / ``T | None`` to
      ``NULLABLE(from_type(T))``.
    * :py:meth:`~rule_engine.types.DataType.OBJECT.from_dataclass` and
      :py:meth:`~rule_engine.types.DataType.OBJECT.from_sqlalchemy` wrap nullable fields, columns, and scalar
      relationships in ``NULLABLE(T)``; :py:func:`~rule_engine.engine.type_resolver_from_dataclass` and
      :py:func:`~rule_engine.engine.type_resolver_from_sqlalchemy` preserve the wrappers through to the top-level
      symbol types.
    * Compound element and value types (``ARRAY``, ``SET``, ``MAPPING``) store ``NULLABLE(T)`` directly when the
      member may be ``None``.
    * AST operators reject ``NULLABLE`` operands at parse time wherever ``None`` has no meaningful semantics:
      arithmetic, ordered comparisons, the regex operators, bitwise and bitwise-shift operators, unary minus,
      containment, attribute access, item access, slicing, and function arguments all raise
      :py:exc:`~rule_engine.errors.EvaluationError` (or :py:exc:`~rule_engine.errors.FunctionCallError` for function
      arguments) with a message pointing at the discharge operators. Equality (``==``, ``!=``), logical connectives
      (``and``, ``or``, ``not``), ternary expressions, and safe-navigation operators remain lenient.
    * A new null-coalesce operator ``left ?? right`` discharges ``NULLABLE(T)`` to ``T``. Existing safe attribute
      (``&.``) and item (``&[``) accessors still apply to nullable receivers and are the only access forms that do.
* **Deprecated:** The ``value_type_nullable`` kwarg on :py:attr:`~rule_engine.types.DataType.ARRAY`,
  :py:attr:`~rule_engine.types.DataType.SET`, and :py:attr:`~rule_engine.types.DataType.MAPPING` now emits
  :py:class:`DeprecationWarning`. Wrap the relevant element or value type in
  :py:attr:`~rule_engine.types.DataType.NULLABLE` instead. The kwarg will be removed in v6.0.
* **Deprecated:** Accessing :py:attr:`~rule_engine.types.DataType.MAPPING` keys via dot syntax (``mapping.key``) now
  emits a :py:class:`~rule_engine.errors.MappingAttributeLookupDeprecation` warning. Use bracket syntax
  (``mapping["key"]``) instead. This fallback will be removed in v6.0. Set ``Context(mapping_attribute_lookup=False)``
  to opt out now.

Version 4.x.x
-------------

Version 4.5.0
^^^^^^^^^^^^^

Released :release:`4.5.0` on June 19th, 2024

* :py:class:`~rule_engine.errors.StringSyntaxError` is now raised for invalid string literals
* :py:class:`~rule_engine.errors.FunctionCallError` is now raised when a typed function returns an incompatible value
* Added the new :py:class:`~rule_engine.types.DataType.BYTES` data type
* Added some new data attributes

    * Added ``starts_with`` and ``ends_with`` to :py:class:`~rule_engine.types.DataType.ARRAY`, and
      :py:class:`~rule_engine.types.DataType.STRING`

Version 4.4.0
^^^^^^^^^^^^^

Released :release:`4.4.0` on April 5th, 2024

* Added the ``$range`` builtin function
* Added the ``rule_engine.parser.utilities`` module with a few functions and documentation

Version 4.3.0
^^^^^^^^^^^^^

Released :release:`4.3.0` on January 15th, 2024

* Added the ``is_nan`` attribute for ``FLOAT`` values

Version 4.2.0
^^^^^^^^^^^^^

Released :release:`4.2.0` on December 11th, 2023

* Added attributes for coercion of types to themselves, e.g. ``to_str`` for ``STRING`` values

Version 4.1.0
^^^^^^^^^^^^^

Released :release:`4.1.0` on August 3rd, 2023

* Added the ``$abs`` builtin function
* Added support to :py:class:`~rule_engine.types.DataType.from_type` to handle Python's type hints

Version 4.0.0
^^^^^^^^^^^^^

Released :release:`4.0.0` on July 15th, 2023

* **Breaking:** Changed ``STRING.to_ary`` to return an array of characters instead of splitting the string

    * Use the new builtin ``$split`` function to split a string on whitespace into an array of words

* **Breaking:** Changed :py:class:`~rule_engine.engine.Context` to use keyword-only arguments
* **Breaking:** Dropped support for Python versions 3.4 and 3.5
* **Breaking:** Invalid floating point literals now raise :py:exc:`~.errors.FloatSyntaxError` instead of
  :py:exc:`~.errors.RuleSyntaxError`
* **Breaking:** Moved ``rule_engine.engine.Builtins`` to :py:class:`rule_engine.builtins.Builtins`
* Added the new :py:class:`~rule_engine.types.DataType.FUNCTION` data type

Version 3.x.x
-------------

Version 3.6.0
^^^^^^^^^^^^^

Released :release:`3.6.0` on June 16th, 2023

* Removed testing for Python versions 3.4 and 3.5 on GitHub Actions
* Add regex error details to the :ref:`debug-repl` utility
* Add support for Python-style comments

Version 3.5.0
^^^^^^^^^^^^^

Released :release:`3.5.0` on July 16th, 2022

* Added the new :py:class:`~rule_engine.types.DataType.TIMEDELTA` data type

Version 3.4.0
^^^^^^^^^^^^^

Released :release:`3.4.0` on March 19th, 2022

* Add support for string concatenation via the ``+`` operator

Version 3.3.0
^^^^^^^^^^^^^

Released :release:`3.3.0` on July 20th, 2021

* Added ``to_epoch`` to :py:class:`~rule_engine.types.DataType.DATETIME`

Version 3.2.0
^^^^^^^^^^^^^

Released :release:`3.2.0` on April 3rd, 2021

* Refactored the :py:mod:`~rule_engine.ast` module to move the :py:class:`~rule_engine.types.DataType` class into a new,
  dedicated :py:mod:`~rule_engine.types` module.
* Added the new :py:class:`~rule_engine.ast.ComprehensionExpression`
* Added suggestions to :py:class:`~rule_engine.errors.AttributeResolutionError` and
  :py:class:`~rule_engine.errors.SymbolResolutionError`

Version 3.1.0
^^^^^^^^^^^^^

Released :release:`3.1.0` on March 15th, 2021

* Added the new :py:class:`~rule_engine.types.DataType.SET` data type

Version 3.0.0
^^^^^^^^^^^^^

Released :release:`3.0.0` on March 1st, 2021

* Switched the ``FLOAT`` datatype to use Python's :py:class:`~decimal.Decimal` from :py:class:`float` internally
* Reserved the ``if``, ``elif``, ``else``, ``for`` and ``while`` keywords for future use, they can no longer be used as
  symbol names
* Added some new data attributes

    * Added ``ceiling``, ``floor`` and ``to_str`` to :py:class:`~rule_engine.types.DataType.FLOAT`

Version 2.x.x
-------------

Version 2.4.0
^^^^^^^^^^^^^

Released :release:`2.4.0` on November 7th, 2020

* Added the :ref:`debug-repl` utility
* Added the safe navigation version of the attribute, item and slice operators
* Added the new :py:class:`~rule_engine.types.DataType.MAPPING` data type
* Switched from Travis-CI to GitHub Actions for continuous integration
* Added support for iterables to have multiple member types

Version 2.3.0
^^^^^^^^^^^^^

Released :release:`2.3.0` on October 11th, 2020

* Added support for arithmetic comparisons for all currently supported data types
* Added support for proper type hinting of builtin symbols
* Added the ``$re_groups`` builtin symbol for extracting groups from a regular expression match
* Added some new data attributes

    * Added ``to_ary`` to :py:class:`~rule_engine.types.DataType.STRING`
    * Added ``to_int`` and ``to_flt`` to :py:class:`~rule_engine.types.DataType.STRING`

Version 2.2.0
^^^^^^^^^^^^^

Released :release:`2.2.0` on September 9th, 2020

* Added script entries to the Pipfile for development
* Added support for slices on sequence data types

Version 2.1.0
^^^^^^^^^^^^^

Released :release:`2.1.0` on August 3rd, 2020

* Added coverage reporting to Travis-CI
* Changed :py:class:`~rule_engine.types.DataType`. from an enum to a custom class
* Improvements for the :py:class:`~rule_engine.types.DataType.ARRAY` data type

    * Added ``get[item]`` support for arrays, allowing items to be retrieved by index
    * Added ability for specifying the member type and optionally null

Version 2.0.0
^^^^^^^^^^^^^

Released :release:`2.0.0` on October 2nd, 2019

* Added proper support for attributes
* Added a change log
* Added additional information to the Graphviz output
* Added the new :py:class:`~rule_engine.types.DataType.ARRAY` data type
* Started using Travis-CI

    * Added automatic unit testing using Travis-CI
    * Added automatic deployment of documentation using Travis-CI

* Removed the resolver conversion functions

    * Removed ``to_recursive_resolver`` in favor of attributes
    * Removed ``to_default_resolver`` in favor of the *default_value* kwarg to
      :py:meth:`~rule_engine.engine.Context.__init__`

Version 1.x.x
-------------

Version 1.1.0
^^^^^^^^^^^^^

Released :release:`1.1.0` on March 27th, 2019

* Added the :py:func:`~rule_engine.engine.to_default_dict` function
* Added the :py:func:`~rule_engine.engine.to_recursive_resolver` function

Version 1.0.0
^^^^^^^^^^^^^

Released :release:`1.0.0` on December 15th, 2018

* First major release
