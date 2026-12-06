"""The model as data that JSON carries, and back (REQ-001-PRS-F009).

The conversion follows the type annotations of the model's fields, so that a field added to the
model, of a type its fields have now, is converted without a change here.
"""

import base64
import dataclasses
import decimal
import re
import types
import typing
from datetime import date
from decimal import Decimal
from functools import cache
from typing import Literal

from haflinger._errors import InvoiceReadError, InvoiceWriteError
from haflinger._model import Invoice

type _Kind = Literal["text", "number", "date", "content", "choice", "group", "groups"]

# The form `invoice_to_data` writes a date in, its `isoformat()`.
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)
# `str()` of a `Decimal` writes its exponent as the thread's context says, `E` or `e`.
_CAPITALS = decimal.Context(capitals=1)
_SCALARS: dict[object, _Kind] = {str: "text", Decimal: "number", date: "date", bytes: "content"}


@dataclasses.dataclass(frozen=True)
class _Field:
    """A field of the model, with what its annotation says it holds: a scalar, one of the
    values of a `Literal`, or a group or a tuple of groups of the class `group`."""

    name: str
    kind: _Kind
    group: type = object
    choices: tuple[str, ...] = ()


@cache
def _fields(cls: type) -> tuple[_Field, ...]:
    hints = typing.get_type_hints(cls)
    return tuple(_field(field.name, hints[field.name]) for field in dataclasses.fields(cls))


def _field(name: str, hint: object) -> _Field:
    if typing.get_origin(hint) is tuple:
        group = typing.get_args(hint)[0]
        if isinstance(group, type) and dataclasses.is_dataclass(group):
            return _Field(name, "groups", group)
    elif isinstance(hint, types.UnionType):
        inner = [arg for arg in typing.get_args(hint) if arg is not types.NoneType]
        if len(inner) == 1:
            (one,) = inner
            if isinstance(one, typing.TypeAliasType):
                one = one.__value__
            if typing.get_origin(one) is Literal:
                return _Field(name, "choice", choices=typing.get_args(one))
            if one in _SCALARS:
                return _Field(name, _SCALARS[one])
            if isinstance(one, type) and dataclasses.is_dataclass(one):
                return _Field(name, "group", one)
    raise TypeError(f"{name}: no data form for {hint!r}")


def _text(number: Decimal) -> str:
    with decimal.localcontext(_CAPITALS):
        return str(number)


def _join(path: str, name: str) -> str:
    return f"{path}.{name}" if path else name


def invoice_to_data(
    invoice: Invoice, *, contents: Literal["base64", "omit"] = "base64"
) -> dict[str, object]:
    """The invoice as a `dict` that `json.dumps` takes as it is: each group an object of its
    present terms by the model's field names, repeated groups lists, a `Decimal` as its `str()`,
    a date as `YYYY-MM-DD`, an attachment's content as Base64, or left out with
    `contents="omit"`. A term that is `None`, an empty tuple or a group without a present term is
    left out. Raises `InvoiceWriteError` naming the path for a value its field doesn't take
    (REQ-001-PRS-F009)."""
    if contents not in ("base64", "omit"):
        raise InvoiceWriteError(f"contents: {contents!r} is neither 'base64' nor 'omit'")
    if type(invoice) is not Invoice:
        raise InvoiceWriteError(f"the invoice: {type(invoice).__name__}, not Invoice")
    return _group_to_data(invoice, "", contents)


def _group_to_data(group: object, path: str, contents: str) -> dict[str, object]:
    data: dict[str, object] = {}
    for field in _fields(type(group)):
        value: object = getattr(group, field.name)
        if value is not None:
            written = _to_data(value, field, _join(path, field.name), contents)
            if written is not None:
                data[field.name] = written
    return data


def _to_data(value: object, field: _Field, path: str, contents: str) -> object:
    """The value as data, or `None` to leave it out."""
    match field.kind:
        case "text" if type(value) is str:
            return value
        case "number" if type(value) is Decimal and value.is_finite():
            return _text(value)
        case "date" if type(value) is date:
            return value.isoformat()
        case "content" if type(value) is bytes:
            return None if contents == "omit" else base64.b64encode(value).decode("ascii")
        case "choice" if type(value) is str and value in field.choices:
            return value
        case "group" if type(value) is field.group:
            return _group_to_data(value, path, contents) or None
        case "groups" if type(value) is tuple:
            elements = typing.cast(tuple[object, ...], value)
            return [
                _element_to_data(element, field.group, f"{path}[{position}]", contents)
                for position, element in enumerate(elements)
            ] or None
        case _:
            pass
    expected = {
        "text": "str",
        "number": "a finite Decimal",
        "date": "a date without a time",
        "content": "bytes",
        "choice": " or ".join(map(repr, field.choices)),
        "group": field.group.__name__,
        "groups": f"a tuple of {field.group.__name__}",
    }[field.kind]
    raise InvoiceWriteError(f"{path}: {type(value).__name__}, not {expected}")


def _element_to_data(element: object, cls: type, path: str, contents: str) -> dict[str, object]:
    if type(element) is not cls:
        raise InvoiceWriteError(f"{path}: {type(element).__name__}, not {cls.__name__}")
    return _group_to_data(element, path, contents)


def invoice_from_data(data: object) -> Invoice:
    """The `Invoice` that data `invoice_to_data` writes holds. Raises `InvoiceReadError` naming
    the path, such as `lines[1].net_amount`, for a key that is no field of its group and for a
    value of another form than `invoice_to_data` writes for its field, `null` included
    (REQ-001-PRS-F009)."""
    return typing.cast(Invoice, _group_from_data(data, Invoice, ""))


def _group_from_data(data: object, cls: type, path: str) -> object:
    if not isinstance(data, dict):
        raise InvoiceReadError(f"{path or 'the data'}: not an object of {cls.__name__}'s terms")
    fields = {field.name: field for field in _fields(cls)}
    values: dict[str, object] = {}
    for key, value in typing.cast(dict[object, object], data).items():
        if not isinstance(key, str) or key not in fields:
            raise InvoiceReadError(f"{_join(path, str(key))}: no term of {cls.__name__}")
        values[key] = _from_data(value, fields[key], _join(path, key))
    return cls(**values)


def _from_data(value: object, field: _Field, path: str) -> object:
    match field.kind:
        case "text" if type(value) is str:
            return value
        case "number" if type(value) is str:
            # Only the form `invoice_to_data` writes, a finite `Decimal`'s `str()`; with the
            # context's trap off, an exponent beyond what `Decimal` holds gives NaN.
            try:
                number = Decimal(value)
            except ArithmeticError:
                pass
            else:
                if number.is_finite() and _text(number) == value:
                    return number
        case "date" if type(value) is str and _DATE.fullmatch(value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
        case "content" if type(value) is str:
            # Only the form `invoice_to_data` writes: other padding bits give the same bytes.
            try:
                content = base64.b64decode(value, validate=True)
            except ValueError:  # `binascii.Error` and a character other than ASCII
                pass
            else:
                if base64.b64encode(content).decode("ascii") == value:
                    return content
        case "choice" if type(value) is str and value in field.choices:
            return value
        case "group" if value != {}:
            return _group_from_data(value, field.group, path)
        case "groups" if isinstance(value, list) and value:
            elements = typing.cast(list[object], value)
            return tuple(
                _group_from_data(element, field.group, f"{path}[{position}]")
                for position, element in enumerate(elements)
            )
        case _:
            pass
    expected = {
        "text": "a string",
        "number": "a finite Decimal's str(), such as '-1.50'",
        "date": "a date as YYYY-MM-DD",
        "content": "Base64",
        "choice": " or ".join(map(repr, field.choices)),
        "group": f"an object of {field.group.__name__}'s terms, not an empty one",
        "groups": f"a list of objects of {field.group.__name__}'s terms, not an empty one",
    }[field.kind]
    raise InvoiceReadError(f"{path}: not {expected}")
