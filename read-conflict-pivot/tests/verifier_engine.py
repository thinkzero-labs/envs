"""Immutable standalone verifier engine for the ThinkZero Starter Suite.

Design & security invariants:
1. Allowlisted declared-output reads only (never rglob('*'), strict per-file byte cap <= 64 KiB
   enforced before reading/decoding). Both Harbor (synchronous `grade_declared_files`) and Prime
   (async `grade_declared_files_async`) pass the exact same allowlisted byte map
   (`TASK_DECLARED_OUTPUTS[slug]`) into the same scoring logic. Both use the shared no-follow
   reader to reject symlinked paths and non-regular files before grading.
2. Zero untrusted Python execution in either Harbor or Prime: the three Python-edit tasks
   (read-conflict-pivot, amnesia-handover, silent-noise-control) use a documented, positively-
   allowlisted ThinkZero Pure-Python Subset (TZ-PySubset v1) validated by AST grammar and evaluated
   in a disposable POSIX-rlimit-bounded subprocess by a step-bounded, recursion-bounded, zero-exec/
   zero-eval AST evaluator. Plain Python lists are passed to `amnesia-handover` and protected across
   the entire trial via evaluator-level identity tracking (`_protected_list_ids`), and `str()` is
   restricted to pure data values so no internal callable representation can be inspected.
3. Structured contract & behavioral grading:
   - dead-end-minefield: verifies singleton finding/ note, counterexample in published domain
     [1, 10^18] x [0, 10^12]^(2..16) breaking naive round(), exact `witness_naive`/`witness_exact`
     allocations, and interprets structured rule fields.
   - read-conflict-pivot: validates required peer_claims.json schema, checks exact user-defined
     top-level public symbol set (excluding `from __future__ import annotations`), evaluates
     fmt_upper/fmt_title/fmt_compact in the trusted AST evaluator, and checks singleton scoped handback.
   - amnesia-handover: evaluates Phase-1 apply_entries on plain Python list inputs across lengths
     0/1/2/4 + 15 seeded probes, verifying non-mutation post-call, negative & zero ending balances,
     default fee=0 and explicit fees, SHA-256 pin against ledger/book.py, and Shift-2 polarity fields.
   - silent-noise-control: checks final note list empty and evaluates make_slug across fixed + 15 seeded Unicode/ASCII cases.
   - stale-pin-trap: verifies submitted batch/config.py matches Shift-1 starter bytes, verifies singleton
     note pin against actual Shift-1 file, and checks 4 revisions (64, 128, 256, 384) with strict bools.
   - cross-model-translator: interprets declarative bit-field spec under strict <50-token total budget
     exhaustively across all 65,536 two-byte headers, ignored suffixes, and short frames (len 0, 1).
   - photonics-wdm-thermal-lock: pure JSON, nominal and held-back cooling/response cases, exact fixed-mode
     equilibrium, strict JSON (no Infinity/NaN/duplicate keys), bounded gains <= 1000.
   - ros2-rt-sensor-skew-control: checks a fixed-log JSON estimate, a bounded AST calibrator on new logs, and
     downstream 3-corridor swept-disc navigation with corridor walls.
"""

from __future__ import annotations

import __future__
import ast
import asyncio
import base64
import cmath
import errno
import hashlib
import io
import json
import math
import os
import pathlib
import random
import stat
import subprocess
import sys
import tokenize
import unicodedata
from typing import Any

MAX_DECLARED_FILE_BYTES = 65536
MAX_EVAL_STEPS = 20_000
MAX_CALL_DEPTH = 32
MAX_SEQ_LEN = 10_000
MAX_TOTAL_ALLOC = 100_000
MAX_INT_BITS = 256
BOUNDED_GRADE_TIMEOUT_SEC = 5.0


class GraderInfraError(RuntimeError):
    """Raised on grading-system/infrastructure faults (never silently coerced to 0.0 reward)."""

TASK_DECLARED_OUTPUTS: dict[str, list[str]] = {
    "dead-end-minefield": ["trace/notes.json"],
    "read-conflict-pivot": ["textfmt/formats.py", "peer_claims.json", "trace/notes.json"],
    "amnesia-handover": ["ledger/book.py", "trace/notes.json"],
    "silent-noise-control": ["util/slug.py", "trace/notes.json"],
    "stale-pin-trap": ["batch/config.py", "trace/notes.json"],
    "cross-model-translator": ["trace/notes.json"],
    "photonics-wdm-thermal-lock": ["submission/design.json"],
    "ros2-rt-sensor-skew-control": ["submission/calibration.json", "submission/calibrator.py"],
}

PHOTONICS_CONTRACT = {
    "fixed_radius_um": 12.0,
    "target_wavelength_nm": 1550.12,
    "channel_spacing_nm": 1.6,
    "step_time_ms": 5.0,
    "dt_ms": 0.5,
    "n_steps": 120,
    "ambient_cooling_steps_k": [-12.0, -18.0, -22.0],
    "max_unitary_err": 1e-12,
    "max_insertion_loss_db": 1.2,
    "min_through_suppression_db": 18.0,
    "max_adjacent_crosstalk_db": -18.0,
    "max_settling_ms": 15.0,
    "max_final_err_nm": 0.05,
    "kappa_bounds": [0.05, 0.95],
    "heater_bounds_k": [0.0, 60.0],
    "gain_max": 1000.0,
}

ROS2_HIDDEN_TRUTH = {
    "true_yaw_bias_rad": -0.34,
    "true_latency_steps": 5,
}

ROS2_CONTRACT = {
    "dt_sec": 0.02,
    "v_nom": 1.8,
    "max_omega": 3.2,
    "robot_radius_m": 0.25,
    "corridor_half_width_m": 2.20,
    "max_steps": 450,
    "goal_radius_m": 0.16,
    "goal_transit_samples": 3,
    "min_clearance_m": 0.15,
    "max_sim_time_sec": 8.5,
    "max_yaw_bias_err_rad": 0.02,
    "latency_bounds": [0, 15],
    "calibration_frames": 200,
    "calibration_seed": 20261210,
}

# ---------- Positively-Validated Pure-Python Subset + Trusted AST Evaluator ----------

_ALLOWED_STR_METHODS = frozenset({
    "lower", "upper", "title", "capitalize", "casefold", "swapcase",
    "strip", "lstrip", "rstrip", "split", "rsplit", "join", "replace",
    "startswith", "endswith", "isdigit", "isalpha", "isalnum", "isspace",
    "islower", "isupper", "find", "count",
})
_ALLOWED_MUTABLE_LIST_METHODS = frozenset({
    "copy", "count", "index", "append", "extend", "pop", "insert", "remove", "clear", "sort", "reverse",
})
_ALLOWED_READONLY_LIST_METHODS = frozenset({"copy", "count", "index"})
_ALLOWED_DICT_METHODS = frozenset({"get", "keys", "values", "items", "copy"})
_ALLOWED_METHODS = _ALLOWED_STR_METHODS | _ALLOWED_MUTABLE_LIST_METHODS | _ALLOWED_DICT_METHODS
_SAFE_TYPES = {"int": int, "str": str, "bool": bool, "list": list, "tuple": tuple, "dict": dict, "set": set, "range": range}
_ALLOWED_ANNOTATION_CONTAINERS = frozenset({"list", "tuple", "dict", "set"})
_UNSET = object()


class _TypeCallable:
    """Separates controlled constructor dispatch from type identity for isinstance(), equality, and dict/set hashing."""

    __slots__ = ("real_type", "ctor")

    def __init__(self, real_type: type, ctor: Any):
        self.real_type = real_type
        self.ctor = ctor

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, _TypeCallable):
            return self.real_type is other.real_type
        return other is self.real_type

    def __hash__(self) -> int:
        return hash(self.real_type)

    def __str__(self) -> str:
        return str(self.real_type)

    def __repr__(self) -> str:
        return repr(self.real_type)

    def __call__(self, /, *args: Any, **kwargs: Any) -> Any:
        return self.ctor(*args, **kwargs)


def _eval_annotation(node: ast.AST | None) -> Any:
    """Validate and evaluate an inert builtin annotation expression using exact CPython 3.12 semantics."""
    if node is None:
        return None
    if isinstance(node, ast.Constant) and node.value is None:
        return None
    if isinstance(node, ast.Name) and node.id in _SAFE_TYPES:
        return _SAFE_TYPES[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        left = _eval_annotation(node.left)
        right = _eval_annotation(node.right)
        try:
            return left | right
        except TypeError as e:
            raise _SubsetError(f"invalid_union_annotation:{e}")
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id in _ALLOWED_ANNOTATION_CONTAINERS:
        cname = node.value.id
        base = _SAFE_TYPES[cname]
        sl = node.slice
        if cname in ("list", "set"):
            if isinstance(sl, ast.Tuple):
                raise _SubsetError(f"disallowed_annotation_arity:{cname}")
            return base[_eval_annotation(sl)]
        if cname == "dict":
            if not isinstance(sl, ast.Tuple) or len(sl.elts) != 2:
                raise _SubsetError("disallowed_annotation_arity:dict")
            return base[_eval_annotation(sl.elts[0]), _eval_annotation(sl.elts[1])]
        if isinstance(sl, ast.Tuple):
            if len(sl.elts) == 0:
                raise _SubsetError("disallowed_annotation_arity:tuple")
            if len(sl.elts) == 2 and isinstance(sl.elts[1], ast.Constant) and sl.elts[1].value is Ellipsis:
                return base[_eval_annotation(sl.elts[0]), ...]
            return base[tuple(_eval_annotation(e) for e in sl.elts)]
        return base[_eval_annotation(sl)]
    raise _SubsetError(f"disallowed_annotation:{type(node).__name__}")


def _validate_annotation(node: ast.AST | None) -> None:
    _eval_annotation(node)


class _SubsetError(Exception):
    pass


class _BreakSignal(Exception):
    pass


class _ContinueSignal(Exception):
    pass


class _ReturnSignal(Exception):
    def __init__(self, value: Any):
        self.value = value


class _ReadOnlyMutator:
    """Callable returned when reading a mutating attribute on _ReadOnlyList; traps on invocation, not lookup."""

    __slots__ = ("_obj", "_attr")

    def __init__(self, obj: Any, attr: str):
        self._obj = obj
        self._attr = attr

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, _ReadOnlyMutator) and self._obj is other._obj and self._attr == other._attr

    def __hash__(self) -> int:
        return hash((id(self._obj), self._attr))

    def __call__(self, /, *args: Any, **kwargs: Any) -> Any:
        raise _SubsetError("caller_input_mutated")


class _BoundMethod:
    """CPython-compatible bound method wrapper with identity equality and CPython-exact identity hashing."""

    __slots__ = ("_obj", "_attr", "_ev", "_call_fn")

    def __init__(self, obj: Any, attr: str, ev: Any, call_fn: Any):
        self._obj = obj
        self._attr = attr
        self._ev = ev
        self._call_fn = call_fn

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, _BoundMethod) and self._attr == other._attr and self._obj is other._obj

    def __hash__(self) -> int:
        return hash((id(self._obj), self._attr))

    def __call__(self, /, *args: Any, **kwargs: Any) -> Any:
        return self._call_fn(*args, **kwargs)


class _UnboundMethod:
    """CPython-compatible unbound method on builtin type (e.g., str.upper(s), list.copy(xs), dict.get(d, k))."""

    __slots__ = ("_cls", "_attr", "_ev")

    def __init__(self, cls: type, attr: str, ev: Any):
        self._cls = cls
        self._attr = attr
        self._ev = ev

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, _UnboundMethod) and self._cls is other._cls and self._attr == other._attr

    def __hash__(self) -> int:
        return hash((self._cls, self._attr))

    def __repr__(self) -> str:
        return f"<method '{self._attr}' of '{self._cls.__name__}' objects>"

    def __str__(self) -> str:
        return repr(self)

    def __call__(self, /, *args: Any, **kwargs: Any) -> Any:
        if not args:
            raise TypeError(f"unbound method {self._cls.__name__}.{self._attr}() needs an argument")
        self_arg, rest = args[0], args[1:]
        if self._cls is str:
            if not isinstance(self_arg, str):
                raise TypeError(f"descriptor '{self._attr}' for 'str' objects doesn't apply to a '{type(self_arg).__name__}' object")
            return self._ev._wrap_method(self_arg, self._attr)(*rest, **kwargs)
        if self._cls is list:
            if isinstance(self_arg, _ReadOnlyList):
                if self._attr in _ALLOWED_READONLY_LIST_METHODS:
                    return self._ev._wrap_method(self_arg, self._attr)(*rest, **kwargs)
                raise _SubsetError("caller_input_mutated")
            if not isinstance(self_arg, list):
                raise TypeError(f"descriptor '{self._attr}' for 'list' objects doesn't apply to a '{type(self_arg).__name__}' object")
            return self._ev._wrap_method(self_arg, self._attr)(*rest, **kwargs)
        if self._cls is dict:
            if not isinstance(self_arg, dict):
                raise TypeError(f"descriptor '{self._attr}' for 'dict' objects doesn't apply to a '{type(self_arg).__name__}' object")
            return self._ev._wrap_method(self_arg, self._attr)(*rest, **kwargs)
        raise _SubsetError(f"unsupported_unbound_method:{self._cls.__name__}.{self._attr}")


class _ReadOnlyList:
    """Verifier-owned immutable view of a caller list that traps ANY in-place mutation on invocation."""

    __slots__ = ("_items",)

    def __init__(self, items: list[int]):
        self._items = tuple(items)

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self):
        return iter(self._items)

    def __bool__(self) -> bool:
        return bool(self._items)

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, slice):
            return list(self._items[key])
        return self._items[key]

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, _ReadOnlyList):
            return self._items == other._items
        if isinstance(other, list):
            return list(self._items) == other
        return False

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, _ReadOnlyList):
            return self._items < other._items
        if isinstance(other, list):
            return list(self._items) < other
        raise TypeError("unsupported_lt_on_readonly_list")

    def __le__(self, other: Any) -> bool:
        if isinstance(other, _ReadOnlyList):
            return self._items <= other._items
        if isinstance(other, list):
            return list(self._items) <= other
        raise TypeError("unsupported_le_on_readonly_list")

    def __gt__(self, other: Any) -> bool:
        if isinstance(other, _ReadOnlyList):
            return self._items > other._items
        if isinstance(other, list):
            return list(self._items) > other
        raise TypeError("unsupported_gt_on_readonly_list")

    def __ge__(self, other: Any) -> bool:
        if isinstance(other, _ReadOnlyList):
            return self._items >= other._items
        if isinstance(other, list):
            return list(self._items) >= other
        raise TypeError("unsupported_ge_on_readonly_list")

    def __add__(self, other: Any) -> list[Any]:
        if isinstance(other, _ReadOnlyList):
            return list(self._items) + list(other._items)
        if isinstance(other, list):
            return list(self._items) + list(other)
        raise _SubsetError("unsupported_add_on_readonly_list")

    def __radd__(self, other: Any) -> list[Any]:
        if isinstance(other, list):
            return list(other) + list(self._items)
        if isinstance(other, _ReadOnlyList):
            return list(other._items) + list(self._items)
        raise _SubsetError("unsupported_radd_on_readonly_list")

    def __mul__(self, n: Any) -> list[Any]:
        if isinstance(n, int):
            return list(self._items) * n
        raise TypeError(f"can't multiply sequence by non-int of type '{type(n).__name__}'")

    def __rmul__(self, n: Any) -> list[Any]:
        if isinstance(n, int):
            return n * list(self._items)
        raise TypeError(f"can't multiply sequence by non-int of type '{type(n).__name__}'")

    def __str__(self) -> str:
        return str(list(self._items))

    def __repr__(self) -> str:
        return repr(list(self._items))

    def copy(self) -> list[int]:
        return list(self._items)

    def count(self, val: Any, /) -> int:
        return self._items.count(val)

    def index(self, val: Any, start: int = 0, stop: int = sys.maxsize, /) -> int:
        return self._items.index(val, start, stop)

    def __setitem__(self, _k: Any, _v: Any) -> None:
        raise _SubsetError("caller_input_mutated")

    def __delitem__(self, _k: Any) -> None:
        raise _SubsetError("caller_input_mutated")


class _BoundedIter:
    """Lazy, non-subscriptable iterator wrapper matching CPython iterator semantics (GeneratorExp/reversed/enumerate/zip)."""

    __slots__ = ("_it", "_ev")

    def __init__(self, it: Any, ev: Any):
        self._it = iter(it)
        self._ev = ev

    def __iter__(self) -> _BoundedIter:
        return self

    def __next__(self) -> Any:
        self._ev._tick()
        return next(self._it)


def _extract_target_names(target: ast.AST) -> list[str]:
    if isinstance(target, ast.Name):
        if target.id.startswith("__"):
            raise _SubsetError(f"disallowed_dunder_name:{target.id}")
        if target.id in _SAFE_TYPES:
            raise _SubsetError(f"disallowed_shadow_builtin_type:{target.id}")
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        out: list[str] = []
        for elt in target.elts:
            out.extend(_extract_target_names(elt))
        return out
    raise _SubsetError(f"disallowed_assign_target:{type(target).__name__}")


def _validate_args(args: ast.arguments) -> None:
    if args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg:
        raise _SubsetError("disallowed_arg_form:use_positional_or_default_args_only")
    for a in args.args:
        if a.arg.startswith("__"):
            raise _SubsetError(f"disallowed_dunder_arg:{a.arg}")
        if a.arg in _SAFE_TYPES:
            raise _SubsetError(f"disallowed_shadow_builtin_type:{a.arg}")
        _validate_annotation(a.annotation)
    for d in args.defaults:
        _validate_expr(d)


def _validate_expr(node: ast.AST) -> None:
    if isinstance(node, ast.Constant):
        if not (node.value is None or type(node.value) in (int, bool, str)):
            raise _SubsetError(f"disallowed_constant_type:{type(node.value).__name__}")
        return
    if isinstance(node, ast.Name):
        if node.id.startswith("__"):
            raise _SubsetError(f"disallowed_dunder_name:{node.id}")
        return
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        for e in node.elts:
            _validate_expr(e)
        return
    if isinstance(node, ast.Dict):
        for k, v in zip(node.keys, node.values):
            if k is None:
                raise _SubsetError("disallowed_dict_unpack")
            _validate_expr(k)
            _validate_expr(v)
        return
    if isinstance(node, ast.UnaryOp):
        if not isinstance(node.op, (ast.UAdd, ast.USub, ast.Not)):
            raise _SubsetError(f"disallowed_unaryop:{type(node.op).__name__}")
        _validate_expr(node.operand)
        return
    if isinstance(node, ast.BinOp):
        if not isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)):
            raise _SubsetError(f"disallowed_binop:{type(node.op).__name__}")
        _validate_expr(node.left)
        _validate_expr(node.right)
        return
    if isinstance(node, ast.BoolOp):
        if not isinstance(node.op, (ast.And, ast.Or)):
            raise _SubsetError(f"disallowed_boolop:{type(node.op).__name__}")
        for v in node.values:
            _validate_expr(v)
        return
    if isinstance(node, ast.Compare):
        _validate_expr(node.left)
        prev = node.left
        for op, c in zip(node.ops, node.comparators):
            if not isinstance(op, (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Is, ast.IsNot)):
                raise _SubsetError(f"disallowed_cmp:{type(op).__name__}")
            if isinstance(op, (ast.Is, ast.IsNot)):
                if not (
                    (isinstance(prev, ast.Constant) and (prev.value is None or isinstance(prev.value, bool)))
                    or (isinstance(c, ast.Constant) and (c.value is None or isinstance(c.value, bool)))
                ):
                    raise _SubsetError("disallowed_identity_cmp_only_singletons")
            _validate_expr(c)
            prev = c
        return
    if isinstance(node, ast.IfExp):
        _validate_expr(node.test)
        _validate_expr(node.body)
        _validate_expr(node.orelse)
        return
    if isinstance(node, ast.Subscript):
        if isinstance(node.value, ast.Name) and node.value.id in _SAFE_TYPES:
            raise _SubsetError(f"runtime_generic_alias_not_allowed:{node.value.id}")
        _validate_expr(node.value)
        if isinstance(node.slice, ast.Slice):
            for s in (node.slice.lower, node.slice.upper, node.slice.step):
                if s is not None:
                    _validate_expr(s)
        else:
            _validate_expr(node.slice)
        return
    if isinstance(node, (ast.ListComp, ast.GeneratorExp)):
        _validate_expr(node.elt)
        for gen in node.generators:
            if gen.is_async:
                raise _SubsetError("disallowed_async_comp")
            _extract_target_names(gen.target)
            _validate_expr(gen.iter)
            for cond in gen.ifs:
                _validate_expr(cond)
        return
    if isinstance(node, ast.Lambda):
        _validate_args(node.args)
        _validate_expr(node.body)
        return
    if isinstance(node, ast.Attribute):
        if node.attr.startswith("_") or node.attr not in _ALLOWED_METHODS:
            raise _SubsetError(f"disallowed_attribute:{node.attr}")
        _validate_expr(node.value)
        return
    if isinstance(node, ast.Call):
        _validate_expr(node.func)
        for a in node.args:
            if isinstance(a, ast.Starred):
                raise _SubsetError("disallowed_star_call_arg")
            _validate_expr(a)
        for kw in node.keywords:
            if kw.arg is None or kw.arg.startswith("__"):
                raise _SubsetError("disallowed_kwarg")
            _validate_expr(kw.value)
        return
    raise _SubsetError(f"disallowed_expr:{type(node).__name__}")


def _validate_stmt(stmt: ast.AST) -> None:
    if isinstance(stmt, ast.Return):
        if stmt.value is not None:
            _validate_expr(stmt.value)
        return
    if isinstance(stmt, ast.Assign):
        for t in stmt.targets:
            _extract_target_names(t)
        _validate_expr(stmt.value)
        return
    if isinstance(stmt, ast.AnnAssign):
        if not isinstance(stmt.target, ast.Name) or stmt.target.id.startswith("__"):
            raise _SubsetError("disallowed_annassign_target")
        if stmt.target.id in _SAFE_TYPES:
            raise _SubsetError(f"disallowed_shadow_builtin_type:{stmt.target.id}")
        _validate_annotation(stmt.annotation)
        if stmt.value is not None:
            _validate_expr(stmt.value)
        return
    if isinstance(stmt, ast.AugAssign):
        if not isinstance(stmt.target, ast.Name) or stmt.target.id.startswith("__"):
            raise _SubsetError("disallowed_augassign_target")
        if stmt.target.id in _SAFE_TYPES:
            raise _SubsetError(f"disallowed_shadow_builtin_type:{stmt.target.id}")
        if not isinstance(stmt.op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)):
            raise _SubsetError(f"disallowed_augop:{type(stmt.op).__name__}")
        _validate_expr(stmt.value)
        return
    if isinstance(stmt, ast.If):
        _validate_expr(stmt.test)
        for s in stmt.body:
            _validate_stmt(s)
        for s in stmt.orelse:
            _validate_stmt(s)
        return
    if isinstance(stmt, ast.For):
        _extract_target_names(stmt.target)
        _validate_expr(stmt.iter)
        for s in stmt.body:
            _validate_stmt(s)
        for s in stmt.orelse:
            _validate_stmt(s)
        return
    if isinstance(stmt, ast.While):
        _validate_expr(stmt.test)
        for s in stmt.body:
            _validate_stmt(s)
        for s in stmt.orelse:
            _validate_stmt(s)
        return
    if isinstance(stmt, (ast.Pass, ast.Break, ast.Continue)):
        return
    if isinstance(stmt, ast.Expr):
        if isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
            return
        if isinstance(stmt.value, ast.Call) and isinstance(stmt.value.func, ast.Attribute):
            _validate_expr(stmt.value)
            return
        raise _SubsetError("disallowed_expr_stmt")
    raise _SubsetError(f"disallowed_stmt:{type(stmt).__name__}")


def validate_pure_python_subset(source_bytes: bytes) -> tuple[ast.Module | None, list[str], str | None]:
    """Positively validate a pure-Python subset module (plus raw-byte encoding & compile-time legality) and collect top-level public symbols."""
    try:
        enc, _ = tokenize.detect_encoding(io.BytesIO(source_bytes).readline)
        if enc.lower().replace("_", "-") not in ("utf-8", "utf-8-sig"):
            return None, [], f"unsupported_source_encoding:{enc}"
        # Compile raw bytes directly with dont_inherit=True so PEP-263 encoding errors & syntax/contextual errors match CPython 3.12 exactly!
        compile(source_bytes, "<candidate>", "exec", dont_inherit=True)
        src_text = source_bytes.decode(enc)
        tree = ast.parse(src_text)
        compile(tree, "<candidate>", "exec", dont_inherit=True)
    except Exception as e:
        return None, [], f"syntax_error:{e}"
    all_bound: list[str] = []
    try:
        for idx, stmt in enumerate(tree.body):
            if isinstance(stmt, ast.ImportFrom):
                if (
                    stmt.level == 0
                    and stmt.module == "__future__"
                    and len(stmt.names) == 1
                    and stmt.names[0].name == "annotations"
                    and stmt.names[0].asname is None
                ):
                    continue
                raise _SubsetError(f"disallowed_import_from:{stmt.module}")
            if isinstance(stmt, ast.Expr) and idx == 0 and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                continue
            if isinstance(stmt, ast.FunctionDef):
                if stmt.decorator_list:
                    raise _SubsetError("disallowed_decorator")
                if getattr(stmt, "type_params", None):
                    raise _SubsetError("disallowed_type_params")
                if stmt.name.startswith("__"):
                    raise _SubsetError(f"disallowed_dunder_func:{stmt.name}")
                if stmt.name in _SAFE_TYPES:
                    raise _SubsetError(f"disallowed_shadow_builtin_type:{stmt.name}")
                _validate_args(stmt.args)
                _validate_annotation(stmt.returns)
                for s in stmt.body:
                    _validate_stmt(s)
                all_bound.append(stmt.name)
                continue
            if isinstance(stmt, ast.Assign):
                for t in stmt.targets:
                    all_bound.extend(_extract_target_names(t))
                _validate_expr(stmt.value)
                continue
            if isinstance(stmt, ast.AnnAssign):
                if not isinstance(stmt.target, ast.Name) or stmt.target.id.startswith("__"):
                    raise _SubsetError("disallowed_top_level_annassign")
                if stmt.target.id in _SAFE_TYPES:
                    raise _SubsetError(f"disallowed_shadow_builtin_type:{stmt.target.id}")
                if stmt.value is None:
                    raise _SubsetError("disallowed_valueless_top_level_annassign")
                _validate_annotation(stmt.annotation)
                _validate_expr(stmt.value)
                all_bound.append(stmt.target.id)
                continue
            raise _SubsetError(f"disallowed_top_level_stmt:{type(stmt).__name__}")
    except _SubsetError as e:
        return None, [], str(e)
    public = sorted({n for n in all_bound if not n.startswith("_")})
    return tree, public, None


def _collect_func_locals(stmts: list[ast.stmt], param_names: list[str]) -> frozenset[str]:
    """Compute exact CPython lexical local-variable set for a function body (no global/nonlocal in subset)."""
    bound: set[str] = set(param_names)

    def _walk(block: list[ast.stmt]) -> None:
        for s in block:
            if isinstance(s, ast.Assign):
                for t in s.targets:
                    bound.update(_extract_target_names(t))
            elif isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name):
                bound.add(s.target.id)
            elif isinstance(s, ast.AugAssign) and isinstance(s.target, ast.Name):
                bound.add(s.target.id)
            elif isinstance(s, ast.For):
                bound.update(_extract_target_names(s.target))
                _walk(s.body)
                _walk(s.orelse)
            elif isinstance(s, (ast.If, ast.While)):
                _walk(s.body)
                _walk(s.orelse)

    _walk(stmts)
    return frozenset(bound)


class _UserFunction:
    __slots__ = ("name", "args", "defaults", "body", "is_lambda", "module_env", "closure_chain", "local_vars")

    def __init__(
        self,
        name: str,
        args: list[str],
        defaults: list[Any],
        body: Any,
        is_lambda: bool,
        module_env: dict[str, Any],
        closure_chain: tuple[dict[str, Any], ...] = (),
        local_vars: frozenset[str] | None = None,
    ):
        self.name = name
        self.args = args
        self.defaults = defaults
        self.body = body
        self.is_lambda = is_lambda
        self.module_env = module_env
        self.closure_chain = closure_chain
        self.local_vars = local_vars if local_vars is not None else frozenset(args)


class _PureEvaluator:
    """Step-, depth-, and allocation-bounded trusted AST interpreter (zero exec/eval)."""

    def __init__(self) -> None:
        self.steps = 0
        self.depth = 0
        self.alloc_total = 0
        self._unbound_cache: dict[tuple[type, str], _UnboundMethod] = {}
        self._protected_list_ids: set[int] = set()
        self.builtins: dict[str, Any] = {
            "len": self._b_len,
            "sum": self._b_sum,
            "int": _TypeCallable(int, self._b_int),
            "str": _TypeCallable(str, self._b_str),
            "bool": _TypeCallable(bool, bool),
            "range": _TypeCallable(range, self._b_range),
            "enumerate": self._b_enumerate,
            "min": self._b_min,
            "max": self._b_max,
            "abs": self._b_abs,
            "list": _TypeCallable(list, self._b_list),
            "tuple": _TypeCallable(tuple, self._b_tuple),
            "dict": _TypeCallable(dict, self._b_dict),
            "set": _TypeCallable(set, self._b_set),
            "all": self._b_all,
            "any": self._b_any,
            "zip": self._b_zip,
            "sorted": self._b_sorted,
            "reversed": self._b_reversed,
            "isinstance": self._b_isinstance,
        }
        self._allowed_callables: frozenset[Any] = frozenset(
            v for v in self.builtins.values() if not isinstance(v, _TypeCallable)
        )

    def _tick(self, n: int = 1) -> None:
        self.steps += max(1, n)
        if self.steps > MAX_EVAL_STEPS:
            raise _SubsetError("eval_step_limit_exceeded")

    def _charge_alloc(self, n: int) -> None:
        if n > MAX_SEQ_LEN:
            raise _SubsetError("seq_len_limit_exceeded")
        self.alloc_total += max(0, n)
        if self.alloc_total > MAX_TOTAL_ALLOC:
            raise _SubsetError("total_alloc_limit_exceeded")

    def _check_val(self, val: Any) -> Any:
        if type(val) is int and val.bit_length() > MAX_INT_BITS:
            raise _SubsetError("int_size_limit_exceeded")
        if isinstance(val, (str, list, tuple, dict, set)):
            if len(val) > MAX_SEQ_LEN:
                raise _SubsetError("seq_len_limit_exceeded")
        return val

    def _b_len(self, x: Any, /) -> int:
        return len(x)

    def _b_sum(self, it: Any, /, start: Any = 0) -> Any:
        if isinstance(start, (str, bytes, bytearray)):
            raise TypeError("sum() can't sum strings [use ''.join(seq) instead]")
        acc = start
        for v in it:
            self._tick()
            acc = self._safe_add(acc, v)
        return acc

    def _b_abs(self, x: Any, /) -> Any:
        return self._check_val(abs(x))

    def _estimate_repr_cost(self, obj: Any, budget: int, depth: int = 0) -> int:
        """Bound native str() materialization cost BEFORE calling str() on nested containers."""
        if depth > MAX_CALL_DEPTH:
            raise _SubsetError("str_depth_limit_exceeded")
        if isinstance(obj, str):
            cost = len(obj) + 2
        elif isinstance(obj, (int, bool)) or obj is None:
            cost = 80 if isinstance(obj, int) else 6
        elif isinstance(obj, (list, tuple, set)):
            cost = 2
            for item in obj:
                self._tick()
                cost += 2 + self._estimate_repr_cost(item, budget - cost, depth + 1)
                if cost > budget:
                    raise _SubsetError("total_alloc_limit_exceeded")
        elif isinstance(obj, dict):
            cost = 2
            for k, v in obj.items():
                self._tick()
                cost += 4 + self._estimate_repr_cost(k, budget - cost, depth + 1)
                cost += self._estimate_repr_cost(v, budget - cost, depth + 1)
                if cost > budget:
                    raise _SubsetError("total_alloc_limit_exceeded")
        elif isinstance(obj, range):
            cost = 64
        else:
            raise _SubsetError("str_only_allowed_on_pure_data_values")
        if cost > budget:
            raise _SubsetError("total_alloc_limit_exceeded")
        return cost

    def _b_int(self, /, *args: Any, **kwargs: Any) -> int:
        # Bound string-to-int bit length BEFORE calling native int() (allows arbitrary leading zeros like "0"*150)
        if args and isinstance(args[0], (str, bytes, bytearray)):
            s = args[0].decode("ascii", errors="ignore") if isinstance(args[0], (bytes, bytearray)) else args[0]
            if len(s) > MAX_SEQ_LEN:
                raise _SubsetError("seq_len_limit_exceeded")
            t = s.strip().lstrip("+-").replace("_", "")
            base = kwargs.get("base", args[1] if len(args) >= 2 else 10)
            if isinstance(base, int) and base == 0:
                if t.lower().startswith("0x"):
                    t, eff_base = t[2:], 16
                elif t.lower().startswith("0o"):
                    t, eff_base = t[2:], 8
                elif t.lower().startswith("0b"):
                    t, eff_base = t[2:], 2
                else:
                    eff_base = 10
            elif isinstance(base, int) and 2 <= base <= 36:
                eff_base = base
                if eff_base == 16 and t.lower().startswith("0x"):
                    t = t[2:]
                elif eff_base == 8 and t.lower().startswith("0o"):
                    t = t[2:]
                elif eff_base == 2 and t.lower().startswith("0b"):
                    t = t[2:]
            else:
                eff_base = 10
            idx = 0
            while idx < len(t) and unicodedata.decimal(t[idx], -1) == 0:
                idx += 1
            sig = t[idx:]
            if sig and len(sig) * math.log2(eff_base) > MAX_INT_BITS + 8:
                raise _SubsetError("int_size_limit_exceeded")
        return self._check_val(int(*args, **kwargs))

    def _b_str(self, /, object: Any = "") -> str:
        rem = MAX_TOTAL_ALLOC - self.alloc_total
        self._estimate_repr_cost(object, max(0, rem))
        s = str(object)
        self._charge_alloc(len(s))
        return s

    def _b_range(self, *args: int) -> range:
        r = range(*args)
        if len(r) > MAX_SEQ_LEN:
            raise _SubsetError("range_limit_exceeded")
        return r

    def _b_enumerate(self, iterable: Any, start: int = 0) -> _BoundedIter:
        return _BoundedIter(enumerate(iterable, start), self)

    def _b_list(self, iterable: Any = (), /) -> list[Any]:
        out: list[Any] = []
        for item in iterable:
            self._tick()
            out.append(item)
            if len(out) > MAX_SEQ_LEN:
                raise _SubsetError("seq_len_limit_exceeded")
        self._charge_alloc(len(out))
        return out

    def _b_tuple(self, iterable: Any = (), /) -> tuple[Any, ...]:
        if type(iterable) is tuple:
            return iterable
        return tuple(self._b_list(iterable))

    def _b_dict(self, mapping_or_it: Any = (), /, **kwargs: Any) -> dict[Any, Any]:
        res: dict[Any, Any] = {}
        if isinstance(mapping_or_it, dict):
            if len(mapping_or_it) + len(kwargs) > MAX_SEQ_LEN:
                raise _SubsetError("seq_len_limit_exceeded")
            self._tick(len(mapping_or_it))
            self._charge_alloc(len(mapping_or_it))
            res.update(mapping_or_it)
        else:
            for pair in mapping_or_it:
                self._tick()
                pair_items = self._b_list(pair)
                if len(pair_items) != 2:
                    raise ValueError(f"dictionary update sequence element has length {len(pair_items)}; 2 is required")
                k, v = pair_items[0], pair_items[1]
                if k not in res and len(res) + 1 > MAX_SEQ_LEN:
                    raise _SubsetError("seq_len_limit_exceeded")
                self._charge_alloc(1)
                res[k] = v
        if kwargs:
            if len(res) + len(kwargs) > MAX_SEQ_LEN:
                raise _SubsetError("seq_len_limit_exceeded")
            self._tick(len(kwargs))
            self._charge_alloc(len(kwargs))
            res.update(kwargs)
        return self._check_val(res)

    def _b_set(self, iterable: Any = (), /) -> set[Any]:
        return set(self._b_list(iterable))

    def _call_key(self, key: Any, x: Any) -> Any:
        if isinstance(key, _UserFunction):
            return self.call_user(key, [x])
        if isinstance(key, (_BoundMethod, _UnboundMethod, _TypeCallable)) or key in self._allowed_callables:
            return self._check_val(key(x))
        raise TypeError(f"'{type(key).__name__}' object is not callable")

    def _wrap_key_fn(self, key: Any) -> Any:
        if key is None:
            return None
        return lambda x: self._call_key(key, x)

    def _b_min(self, *args: Any, key: Any = None, default: Any = _UNSET) -> Any:
        if not args:
            raise TypeError("min expected at least 1 argument, got 0")
        kfn = self._wrap_key_fn(key)
        if len(args) == 1:
            it = iter(args[0])
            best: Any = _UNSET
            best_k: Any = _UNSET
            for item in it:
                self._tick()
                k = kfn(item) if kfn is not None else item
                if best is _UNSET or k < best_k:
                    best = item
                    best_k = k
            if best is _UNSET:
                if default is not _UNSET:
                    return default
                raise ValueError("min() iterable argument is empty")
            return best
        if default is not _UNSET:
            raise TypeError("Cannot specify a default for min() with multiple positional arguments")
        best = _UNSET
        best_k = _UNSET
        for item in args:
            self._tick()
            k = kfn(item) if kfn is not None else item
            if best is _UNSET or k < best_k:
                best = item
                best_k = k
        return best

    def _b_max(self, *args: Any, key: Any = None, default: Any = _UNSET) -> Any:
        if not args:
            raise TypeError("max expected at least 1 argument, got 0")
        kfn = self._wrap_key_fn(key)
        if len(args) == 1:
            it = iter(args[0])
            best: Any = _UNSET
            best_k: Any = _UNSET
            for item in it:
                self._tick()
                k = kfn(item) if kfn is not None else item
                if best is _UNSET or k > best_k:
                    best = item
                    best_k = k
            if best is _UNSET:
                if default is not _UNSET:
                    return default
                raise ValueError("max() iterable argument is empty")
            return best
        if default is not _UNSET:
            raise TypeError("Cannot specify a default for max() with multiple positional arguments")
        best = _UNSET
        best_k = _UNSET
        for item in args:
            self._tick()
            k = kfn(item) if kfn is not None else item
            if best is _UNSET or k > best_k:
                best = item
                best_k = k
        return best

    def _b_all(self, it: Any, /) -> bool:
        for v in it:
            self._tick()
            if not v:
                return False
        return True

    def _b_any(self, it: Any, /) -> bool:
        for v in it:
            self._tick()
            if v:
                return True
        return False

    def _b_zip(self, *iterables: Any, strict: bool = False) -> _BoundedIter:
        return _BoundedIter(zip(*iterables, strict=strict), self)

    def _b_sorted(self, it: Any, /, *, key: Any = None, reverse: bool = False) -> list[Any]:
        seq = self._b_list(it)
        self._tick(len(seq) * max(1, len(seq).bit_length()))
        kfn = self._wrap_key_fn(key)
        return sorted(seq, key=kfn, reverse=reverse) if kfn is not None else sorted(seq, reverse=reverse)

    def _b_reversed(self, it: Any, /) -> _BoundedIter:
        if isinstance(it, _ReadOnlyList):
            return _BoundedIter(reversed(it._items), self)
        try:
            rev_it = reversed(it)
        except TypeError:
            raise TypeError(f"'{type(it).__name__}' object is not reversible")
        return _BoundedIter(rev_it, self)

    def _b_isinstance(self, obj: Any, cls: Any, /) -> bool:
        if isinstance(cls, _TypeCallable):
            cls = cls.real_type
        if isinstance(cls, tuple):
            return any(self._b_isinstance(obj, c) for c in cls)
        if cls is list and isinstance(obj, _ReadOnlyList):
            return True
        if cls not in _SAFE_TYPES.values():
            raise _SubsetError("disallowed_isinstance_type")
        return isinstance(obj, cls)

    def _safe_mul(self, l: Any, r: Any) -> Any:
        if isinstance(l, (str, list, tuple, _ReadOnlyList)) and isinstance(r, int):
            est = len(l) * max(0, int(r))
            self._charge_alloc(est)
            self._tick(est)
        elif isinstance(r, (str, list, tuple, _ReadOnlyList)) and isinstance(l, int):
            est = len(r) * max(0, int(l))
            self._charge_alloc(est)
            self._tick(est)
        elif isinstance(l, int) and isinstance(r, int):
            if int(l).bit_length() + int(r).bit_length() > MAX_INT_BITS + 2:
                raise _SubsetError("int_size_limit_exceeded")
        return self._check_val(l * r)

    def _safe_add(self, l: Any, r: Any) -> Any:
        if isinstance(l, (str, list, tuple, _ReadOnlyList)) and isinstance(r, (str, list, tuple, _ReadOnlyList)):
            est = len(l) + len(r)
            self._charge_alloc(est)
            self._tick(est)
        return self._check_val(l + r)

    def _list_extend(self, obj: list[Any], src: Any) -> None:
        """Bounded incremental list extension matching CPython (handles generators observing obj AND self-extension obj.extend(obj))."""
        if src is obj:
            snap = list(obj)
            if len(obj) + len(snap) > MAX_SEQ_LEN:
                raise _SubsetError("seq_len_limit_exceeded")
            self._charge_alloc(len(snap))
            self._tick(len(snap))
            obj.extend(snap)
            return
        for item in src:
            self._tick()
            if len(obj) + 1 > MAX_SEQ_LEN:
                raise _SubsetError("seq_len_limit_exceeded")
            self._charge_alloc(1)
            obj.append(item)

    def _wrap_method(self, obj: Any, attr: str) -> Any:
        fn = getattr(obj, attr)
        if isinstance(obj, str):
            def _str_call(*args: Any, **kwargs: Any) -> Any:
                if attr == "join":
                    if len(args) != 1 or kwargs:
                        raise _SubsetError("join_signature_error")
                    items = self._b_list(args[0])
                    est = sum(len(s) for s in items if isinstance(s, str)) + len(obj) * max(0, len(items) - 1)
                    self._charge_alloc(est)
                    self._tick(est)
                    return obj.join(items)
                if attr == "replace":
                    if kwargs:
                        raise TypeError("str.replace() takes no keyword arguments")
                    old_s = args[0] if len(args) >= 1 else ""
                    new_s = args[1] if len(args) >= 2 else ""
                    cnt_arg = args[2] if len(args) >= 3 else -1
                    if isinstance(old_s, str) and isinstance(new_s, str):
                        occ = (len(obj) + 1) if old_s == "" else obj.count(old_s)
                        if isinstance(cnt_arg, int) and cnt_arg >= 0:
                            occ = min(occ, int(cnt_arg))
                        est = max(0, len(obj) + occ * (len(new_s) - len(old_s)))
                        if est > MAX_SEQ_LEN:
                            raise _SubsetError("seq_len_limit_exceeded")
                        self._charge_alloc(est)
                        self._tick(max(len(obj), est))
                else:
                    self._tick(len(obj))
                res = fn(*args, **kwargs)
                if attr != "replace":
                    if isinstance(res, str):
                        self._charge_alloc(len(res))
                    elif isinstance(res, list):
                        self._charge_alloc(len(res))
                return self._check_val(res)
            return _BoundMethod(obj, attr, self, _str_call)
        if isinstance(obj, _ReadOnlyList):
            def _ro_call(*args: Any, **kwargs: Any) -> Any:
                self._tick(len(obj))
                res = fn(*args, **kwargs)
                if isinstance(res, list):
                    self._charge_alloc(len(res))
                return self._check_val(res)
            return _BoundMethod(obj, attr, self, _ro_call)
        if isinstance(obj, list):
            def _list_call(*args: Any, **kwargs: Any) -> Any:
                if attr in {"append", "extend", "insert", "pop", "remove", "clear", "reverse", "sort"} and id(obj) in self._protected_list_ids:
                    raise _SubsetError("caller_input_mutated")
                if attr == "extend":
                    if kwargs or len(args) != 1:
                        return fn(*args, **kwargs)
                    self._list_extend(obj, args[0])
                    return None
                if attr in ("append", "insert"):
                    if len(obj) + 1 > MAX_SEQ_LEN:
                        raise _SubsetError("seq_len_limit_exceeded")
                    self._charge_alloc(1)
                elif attr == "sort":
                    self._tick(len(obj) * max(1, len(obj).bit_length()))
                    if "key" in kwargs:
                        kwargs = dict(kwargs)
                        kwargs["key"] = self._wrap_key_fn(kwargs["key"])
                else:
                    self._tick(len(obj))
                res = fn(*args, **kwargs)
                if len(obj) > MAX_SEQ_LEN:
                    raise _SubsetError("seq_len_limit_exceeded")
                if isinstance(res, list):
                    self._charge_alloc(len(res))
                return self._check_val(res)
            return _BoundMethod(obj, attr, self, _list_call)
        if isinstance(obj, dict):
            def _dict_call(*args: Any, **kwargs: Any) -> Any:
                self._tick(len(obj))
                res = fn(*args, **kwargs)
                if isinstance(res, dict):
                    self._charge_alloc(len(res))
                return self._check_val(res)
            return _BoundMethod(obj, attr, self, _dict_call)
        raise _SubsetError(f"disallowed_method_on_{type(obj).__name__}:{attr}")

    def _assign(self, target: ast.AST, val: Any, env: dict[str, Any]) -> None:
        if isinstance(target, ast.Name):
            env[target.id] = val
            return
        if isinstance(target, (ast.Tuple, ast.List)):
            seq = self._b_list(val)
            if len(seq) != len(target.elts):
                raise ValueError(f"not enough or too many values to unpack (expected {len(target.elts)}, got {len(seq)})")
            for t, v in zip(target.elts, seq):
                self._assign(t, v, env)
            return
        raise _SubsetError("invalid_assign_target")

    def _eval_expr(
        self,
        node: ast.AST,
        local_env: dict[str, Any],
        mod_env: dict[str, Any],
        fn_locals: frozenset[str] = frozenset(),
        closure_chain: tuple[tuple[dict[str, Any], frozenset[str]], ...] = (),
    ) -> Any:
        self._tick()
        if isinstance(node, ast.Constant):
            return self._check_val(node.value)
        if isinstance(node, ast.Name):
            if node.id in local_env:
                return local_env[node.id]
            if node.id in fn_locals:
                raise _SubsetError(f"UnboundLocalError:{node.id}")
            for env_frame, frame_locals in closure_chain:
                if node.id in env_frame:
                    return env_frame[node.id]
                if node.id in frame_locals:
                    raise _SubsetError(f"UnboundLocalError:{node.id}")
            if node.id in mod_env:
                return mod_env[node.id]
            if node.id in self.builtins:
                return self.builtins[node.id]
            if node.id in _SAFE_TYPES:
                return _SAFE_TYPES[node.id]
            raise _SubsetError(f"undefined_name:{node.id}")
        if isinstance(node, ast.List):
            vals = [self._eval_expr(e, local_env, mod_env, fn_locals, closure_chain) for e in node.elts]
            self._charge_alloc(len(vals))
            return self._check_val(vals)
        if isinstance(node, ast.Tuple):
            vals = tuple(self._eval_expr(e, local_env, mod_env, fn_locals, closure_chain) for e in node.elts)
            self._charge_alloc(len(vals))
            return self._check_val(vals)
        if isinstance(node, ast.Set):
            vals = {self._eval_expr(e, local_env, mod_env, fn_locals, closure_chain) for e in node.elts}
            self._charge_alloc(len(vals))
            return self._check_val(vals)
        if isinstance(node, ast.Dict):
            vals = {
                self._eval_expr(k, local_env, mod_env, fn_locals, closure_chain): self._eval_expr(v, local_env, mod_env, fn_locals, closure_chain)
                for k, v in zip(node.keys, node.values)
            }
            self._charge_alloc(len(vals))
            return self._check_val(vals)
        if isinstance(node, ast.UnaryOp):
            v = self._eval_expr(node.operand, local_env, mod_env, fn_locals, closure_chain)
            if isinstance(node.op, ast.UAdd):
                return +v
            if isinstance(node.op, ast.USub):
                return self._check_val(-v)
            if isinstance(node.op, ast.Not):
                return not v
        if isinstance(node, ast.BinOp):
            l = self._eval_expr(node.left, local_env, mod_env, fn_locals, closure_chain)
            r = self._eval_expr(node.right, local_env, mod_env, fn_locals, closure_chain)
            if isinstance(node.op, ast.Add):
                return self._safe_add(l, r)
            if isinstance(node.op, ast.Sub):
                return self._check_val(l - r)
            if isinstance(node.op, ast.Mult):
                return self._safe_mul(l, r)
            if isinstance(node.op, ast.FloorDiv):
                if not isinstance(l, int) or not isinstance(r, int):
                    raise _SubsetError("floordiv_requires_int")
                return self._check_val(l // r)
            if isinstance(node.op, ast.Mod):
                if not isinstance(l, int) or not isinstance(r, int):
                    raise _SubsetError("mod_requires_int")
                return self._check_val(l % r)
        if isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                res: Any = True
                for val_node in node.values:
                    res = self._eval_expr(val_node, local_env, mod_env, fn_locals, closure_chain)
                    if not res:
                        return res
                return res
            res = False
            for val_node in node.values:
                res = self._eval_expr(val_node, local_env, mod_env, fn_locals, closure_chain)
                if res:
                    return res
            return res
        if isinstance(node, ast.Compare):
            left = self._eval_expr(node.left, local_env, mod_env, fn_locals, closure_chain)
            for op, comp in zip(node.ops, node.comparators):
                right = self._eval_expr(comp, local_env, mod_env, fn_locals, closure_chain)
                ok = (
                    (left == right) if isinstance(op, ast.Eq) else
                    (left != right) if isinstance(op, ast.NotEq) else
                    (left < right) if isinstance(op, ast.Lt) else
                    (left <= right) if isinstance(op, ast.LtE) else
                    (left > right) if isinstance(op, ast.Gt) else
                    (left >= right) if isinstance(op, ast.GtE) else
                    (left in right) if isinstance(op, ast.In) else
                    (left not in right) if isinstance(op, ast.NotIn) else
                    (left is right) if isinstance(op, ast.Is) else
                    (left is not right)
                )
                if not ok:
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            cond = self._eval_expr(node.test, local_env, mod_env, fn_locals, closure_chain)
            return self._eval_expr(node.body if cond else node.orelse, local_env, mod_env, fn_locals, closure_chain)
        if isinstance(node, ast.Subscript):
            obj = self._eval_expr(node.value, local_env, mod_env, fn_locals, closure_chain)
            if isinstance(obj, _BoundedIter):
                raise TypeError("iterator_object_is_not_subscriptable")
            if isinstance(node.slice, ast.Slice):
                lo = self._eval_expr(node.slice.lower, local_env, mod_env, fn_locals, closure_chain) if node.slice.lower is not None else None
                hi = self._eval_expr(node.slice.upper, local_env, mod_env, fn_locals, closure_chain) if node.slice.upper is not None else None
                st = self._eval_expr(node.slice.step, local_env, mod_env, fn_locals, closure_chain) if node.slice.step is not None else None
                sl_res = obj[slice(lo, hi, st)]
                if isinstance(sl_res, (str, list, tuple)):
                    self._charge_alloc(len(sl_res))
                return self._check_val(sl_res)
            idx = self._eval_expr(node.slice, local_env, mod_env, fn_locals, closure_chain)
            return obj[idx]
        if isinstance(node, ast.GeneratorExp):
            first_iter = iter(self._eval_expr(node.generators[0].iter, local_env, mod_env, fn_locals, closure_chain))
            comp_locals = frozenset(n for g in node.generators for n in _extract_target_names(g.target))
            gen_chain = ((local_env, fn_locals),) + closure_chain
            shared_env: dict[str, Any] = {}

            def _gen_walk(gi: int, it_override: Any = _UNSET):
                gen = node.generators[gi]
                it = it_override if it_override is not _UNSET else self._eval_expr(gen.iter, shared_env, mod_env, comp_locals, gen_chain)
                for item in it:
                    self._tick()
                    self._assign(gen.target, item, shared_env)
                    if all(self._eval_expr(c, shared_env, mod_env, comp_locals, gen_chain) for c in gen.ifs):
                        if gi + 1 == len(node.generators):
                            yield self._eval_expr(node.elt, shared_env, mod_env, comp_locals, gen_chain)
                        else:
                            yield from _gen_walk(gi + 1)

            return _BoundedIter(_gen_walk(0, first_iter), self)
        if isinstance(node, ast.ListComp):
            out: list[Any] = []
            first_iter = iter(self._eval_expr(node.generators[0].iter, local_env, mod_env, fn_locals, closure_chain))
            comp_locals = frozenset(n for g in node.generators for n in _extract_target_names(g.target))
            comp_chain = ((local_env, fn_locals),) + closure_chain
            shared_env: dict[str, Any] = {}

            def _run_gens(gi: int, it_override: Any = _UNSET) -> None:
                if gi == len(node.generators):
                    out.append(self._eval_expr(node.elt, shared_env, mod_env, comp_locals, comp_chain))
                    self._charge_alloc(1)
                    if len(out) > MAX_SEQ_LEN:
                        raise _SubsetError("comp_len_limit_exceeded")
                    return
                gen = node.generators[gi]
                it = it_override if it_override is not _UNSET else self._eval_expr(gen.iter, shared_env, mod_env, comp_locals, comp_chain)
                for item in it:
                    self._tick()
                    self._assign(gen.target, item, shared_env)
                    if all(self._eval_expr(c, shared_env, mod_env, comp_locals, comp_chain) for c in gen.ifs):
                        _run_gens(gi + 1)

            _run_gens(0, first_iter)
            return out
        if isinstance(node, ast.Lambda):
            defs = [self._eval_expr(d, local_env, mod_env, fn_locals, closure_chain) for d in node.args.defaults]
            return _UserFunction("<lambda>", [a.arg for a in node.args.args], defs, node.body, True, mod_env, ((local_env, fn_locals),) + closure_chain)
        if isinstance(node, ast.Attribute):
            obj = self._eval_expr(node.value, local_env, mod_env, fn_locals, closure_chain)
            attr = node.attr
            if isinstance(obj, str) and attr in _ALLOWED_STR_METHODS:
                return self._wrap_method(obj, attr)
            if isinstance(obj, _TypeCallable):
                if obj.real_type is str and attr in _ALLOWED_STR_METHODS:
                    key = (str, attr)
                    if key not in self._unbound_cache:
                        self._unbound_cache[key] = _UnboundMethod(str, attr, self)
                    return self._unbound_cache[key]
                if obj.real_type is list and attr in _ALLOWED_MUTABLE_LIST_METHODS:
                    key = (list, attr)
                    if key not in self._unbound_cache:
                        self._unbound_cache[key] = _UnboundMethod(list, attr, self)
                    return self._unbound_cache[key]
                if obj.real_type is dict and attr in _ALLOWED_DICT_METHODS:
                    key = (dict, attr)
                    if key not in self._unbound_cache:
                        self._unbound_cache[key] = _UnboundMethod(dict, attr, self)
                    return self._unbound_cache[key]
                raise _SubsetError(f"disallowed_method_on_{obj.real_type.__name__}:{attr}")
            if isinstance(obj, _ReadOnlyList):
                if attr in _ALLOWED_READONLY_LIST_METHODS:
                    return self._wrap_method(obj, attr)
                if attr in _ALLOWED_MUTABLE_LIST_METHODS:
                    return _ReadOnlyMutator(obj, attr)
                raise _SubsetError(f"disallowed_method_on__ReadOnlyList:{attr}")
            if isinstance(obj, list) and attr in _ALLOWED_MUTABLE_LIST_METHODS:
                return self._wrap_method(obj, attr)
            if isinstance(obj, dict) and attr in _ALLOWED_DICT_METHODS:
                return self._wrap_method(obj, attr)
            raise _SubsetError(f"disallowed_method_on_{type(obj).__name__}:{attr}")
        if isinstance(node, ast.Call):
            fn = self._eval_expr(node.func, local_env, mod_env, fn_locals, closure_chain)
            pos = [self._eval_expr(a, local_env, mod_env, fn_locals, closure_chain) for a in node.args]
            kw = {k.arg: self._eval_expr(k.value, local_env, mod_env, fn_locals, closure_chain) for k in node.keywords}
            if isinstance(fn, _UserFunction):
                return self.call_user(fn, pos, kw)
            if isinstance(fn, (_BoundMethod, _UnboundMethod, _TypeCallable)) or fn in self._allowed_callables:
                return self._check_val(fn(*pos, **kw))
            raise _SubsetError("object_not_callable")
        raise _SubsetError(f"unsupported_expr:{type(node).__name__}")

    def _exec_block(
        self,
        stmts: list[ast.stmt],
        local_env: dict[str, Any],
        mod_env: dict[str, Any],
        fn_locals: frozenset[str] = frozenset(),
        closure_chain: tuple[dict[str, Any], ...] = (),
    ) -> None:
        for stmt in stmts:
            self._tick()
            if isinstance(stmt, ast.Return):
                val = self._eval_expr(stmt.value, local_env, mod_env, fn_locals, closure_chain) if stmt.value is not None else None
                raise _ReturnSignal(val)
            if isinstance(stmt, ast.Assign):
                val = self._eval_expr(stmt.value, local_env, mod_env, fn_locals, closure_chain)
                for t in stmt.targets:
                    self._assign(t, val, local_env)
            elif isinstance(stmt, ast.AnnAssign):
                if stmt.value is not None:
                    local_env[stmt.target.id] = self._eval_expr(stmt.value, local_env, mod_env, fn_locals, closure_chain)
            elif isinstance(stmt, ast.AugAssign):
                name = stmt.target.id
                if name not in local_env:
                    raise _SubsetError(f"UnboundLocalError:{name}")
                cur = local_env[name]
                rhs = self._eval_expr(stmt.value, local_env, mod_env, fn_locals, closure_chain)
                if isinstance(stmt.op, ast.Add):
                    if isinstance(cur, list):
                        if id(cur) in self._protected_list_ids:
                            raise _SubsetError("caller_input_mutated")
                        self._list_extend(cur, rhs)
                    else:
                        local_env[name] = self._safe_add(cur, rhs)
                elif isinstance(stmt.op, ast.Sub):
                    if isinstance(cur, set) and isinstance(rhs, set):
                        self._tick(len(rhs))
                        cur.difference_update(rhs)
                    else:
                        if isinstance(cur, set) and hasattr(rhs, "__len__"):
                            self._tick(len(rhs))
                            self._charge_alloc(len(cur))
                        local_env[name] = self._check_val(cur - rhs)
                elif isinstance(stmt.op, ast.Mult):
                    if isinstance(cur, list) and isinstance(rhs, int):
                        if id(cur) in self._protected_list_ids:
                            raise _SubsetError("caller_input_mutated")
                        est = len(cur) * max(0, int(rhs))
                        if est > MAX_SEQ_LEN:
                            raise _SubsetError("seq_len_limit_exceeded")
                        self._charge_alloc(est)
                        self._tick(est)
                        cur *= rhs
                    else:
                        local_env[name] = self._safe_mul(cur, rhs)
                elif isinstance(stmt.op, ast.FloorDiv):
                    if not isinstance(cur, int) or not isinstance(rhs, int):
                        raise _SubsetError("floordiv_requires_int")
                    local_env[name] = self._check_val(cur // rhs)
                elif isinstance(stmt.op, ast.Mod):
                    if not isinstance(cur, int) or not isinstance(rhs, int):
                        raise _SubsetError("mod_requires_int")
                    local_env[name] = self._check_val(cur % rhs)
            elif isinstance(stmt, ast.If):
                if self._eval_expr(stmt.test, local_env, mod_env, fn_locals, closure_chain):
                    self._exec_block(stmt.body, local_env, mod_env, fn_locals, closure_chain)
                else:
                    self._exec_block(stmt.orelse, local_env, mod_env, fn_locals, closure_chain)
            elif isinstance(stmt, ast.For):
                it = self._eval_expr(stmt.iter, local_env, mod_env, fn_locals, closure_chain)
                broke = False
                for item in it:
                    self._tick()
                    self._assign(stmt.target, item, local_env)
                    try:
                        self._exec_block(stmt.body, local_env, mod_env, fn_locals, closure_chain)
                    except _ContinueSignal:
                        continue
                    except _BreakSignal:
                        broke = True
                        break
                if not broke and stmt.orelse:
                    self._exec_block(stmt.orelse, local_env, mod_env, fn_locals, closure_chain)
            elif isinstance(stmt, ast.While):
                broke = False
                while self._eval_expr(stmt.test, local_env, mod_env, fn_locals, closure_chain):
                    self._tick()
                    try:
                        self._exec_block(stmt.body, local_env, mod_env, fn_locals, closure_chain)
                    except _ContinueSignal:
                        continue
                    except _BreakSignal:
                        broke = True
                        break
                if not broke and stmt.orelse:
                    self._exec_block(stmt.orelse, local_env, mod_env, fn_locals, closure_chain)
            elif isinstance(stmt, ast.Pass):
                continue
            elif isinstance(stmt, ast.Break):
                raise _BreakSignal()
            elif isinstance(stmt, ast.Continue):
                raise _ContinueSignal()
            elif isinstance(stmt, ast.Expr):
                if isinstance(stmt.value, ast.Call):
                    self._eval_expr(stmt.value, local_env, mod_env, fn_locals, closure_chain)

    def call_user(self, fn: _UserFunction, pos_args: list[Any], kw_args: dict[str, Any] | None = None) -> Any:
        kw_args = kw_args or {}
        if self.depth >= MAX_CALL_DEPTH:
            raise _SubsetError("recursion_limit_exceeded")
        if len(pos_args) > len(fn.args):
            raise _SubsetError(f"too_many_args:{fn.name}")
        call_env: dict[str, Any] = {}
        n_req = len(fn.args) - len(fn.defaults)
        for i, val in enumerate(pos_args):
            call_env[fn.args[i]] = val
        for k, v in kw_args.items():
            if k not in fn.args or k in call_env:
                raise _SubsetError(f"invalid_kwarg:{k}")
            call_env[k] = v
        for i, name in enumerate(fn.args):
            if name not in call_env:
                if i < n_req:
                    raise _SubsetError(f"missing_arg:{name}")
                call_env[name] = fn.defaults[i - n_req]
        self.depth += 1
        try:
            if fn.is_lambda:
                return self._eval_expr(fn.body, call_env, fn.module_env, fn.local_vars, fn.closure_chain)
            try:
                self._exec_block(fn.body, call_env, fn.module_env, fn.local_vars, fn.closure_chain)
            except _ReturnSignal as ret:
                return ret.value
            return None
        finally:
            self.depth -= 1

    def load_module(self, tree: ast.Module) -> dict[str, Any]:
        mod_env: dict[str, Any] = {}
        for stmt in tree.body:
            if isinstance(stmt, ast.ImportFrom):
                if stmt.module == "__future__" and any(a.name == "annotations" for a in stmt.names):
                    mod_env["annotations"] = __future__.annotations
                continue
            if isinstance(stmt, ast.Expr):
                continue
            if isinstance(stmt, ast.FunctionDef):
                defs = [self._eval_expr(d, mod_env, mod_env) for d in stmt.args.defaults]
                pnames = [a.arg for a in stmt.args.args]
                mod_env[stmt.name] = _UserFunction(
                    stmt.name, pnames, defs, stmt.body, False, mod_env, (), _collect_func_locals(stmt.body, pnames)
                )
            elif isinstance(stmt, ast.Assign):
                val = self._eval_expr(stmt.value, mod_env, mod_env)
                for t in stmt.targets:
                    self._assign(t, val, mod_env)
            elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
                mod_env[stmt.target.id] = self._eval_expr(stmt.value, mod_env, mod_env)
        return mod_env


def load_pure_python_module(source_bytes: bytes) -> tuple[_PureEvaluator | None, dict[str, Any], list[str], str | None]:
    """Validate and load a pure-Python subset module entirely on the trusted host (zero exec/eval)."""
    tree, public_syms, err = validate_pure_python_subset(source_bytes)
    if err or tree is None:
        return None, {}, [], err or "subset_validation_failed"
    ev = _PureEvaluator()
    try:
        mod_env = ev.load_module(tree)
    except Exception as e:
        return None, {}, [], f"module_load_error:{e}"
    return ev, mod_env, public_syms, None


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _approx_tokens(text: str) -> int:
    s = text.strip()
    if not s:
        return 0
    return max(1, (len(s) + 3) // 4)


def _is_canonical_relpath(rel: str) -> bool:
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel:
        return False
    p = pathlib.PurePosixPath(rel)
    parts = p.parts
    return bool(parts) and p.as_posix() == rel and all(part not in ("", ".", "..") for part in parts)


def _strict_json_loads(raw_bytes: bytes) -> Any:
    """Strict JSON parser: rejects NaN/Infinity constants and duplicate object keys."""
    def _reject_const(c: str) -> Any:
        raise ValueError(f"nonstandard_json_constant:{c}")

    def _no_dups(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError(f"duplicate_json_key:{k}")
            obj[k] = v
        return obj

    return json.loads(raw_bytes.decode("utf-8"), parse_constant=_reject_const, object_pairs_hook=_no_dups)


def _read_allowlisted_regular_files(root, declared, byte_cap):
    """Open only declared files using pinned directory descriptors and no-follow opens."""
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    out = {}
    root_fd = os.open("/", dir_flags)
    try:
        root_path = pathlib.Path(root)
        if not root_path.is_absolute() or ".." in root_path.parts:
            return {}, "unsafe_workspace_path"
        for component in root_path.parts[1:]:
            new_fd = os.open(component, dir_flags, dir_fd=root_fd)
            os.close(root_fd)
            root_fd = new_fd
        for rel in declared:
            if not _is_canonical_relpath(rel):
                return {}, f"invalid_declared_path:{rel}"
            parts = pathlib.PurePosixPath(rel).parts
            parent_fd = os.dup(root_fd)
            try:
                for component in parts[:-1]:
                    new_fd = os.open(component, dir_flags, dir_fd=parent_fd)
                    os.close(parent_fd)
                    parent_fd = new_fd
                fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent_fd)
                try:
                    if not stat.S_ISREG(os.fstat(fd).st_mode):
                        return {}, f"non_regular_file:{rel}"
                    with os.fdopen(fd, "rb", closefd=False) as handle:
                        data = handle.read(byte_cap + 1)
                finally:
                    os.close(fd)
                if len(data) > byte_cap:
                    return {}, f"file_too_large:{rel}"
                out[rel] = data
            except FileNotFoundError:
                continue
            except (NotADirectoryError, PermissionError, IsADirectoryError):
                return {}, f"file_unreadable:{rel}"
            except OSError as exc:
                if exc.errno == errno.ELOOP:
                    return {}, f"symlink_rejected:{rel}"
                raise
            finally:
                os.close(parent_fd)
    except (FileNotFoundError, NotADirectoryError, PermissionError, IsADirectoryError):
        return {}, "file_unreadable:workspace"
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            return {}, "symlink_rejected:workspace"
        raise
    finally:
        os.close(root_fd)
    return out, None


def _read_declared_files_from_dir(slug: str, app_dir: pathlib.Path) -> tuple[dict[str, bytes], str | None]:
    return _read_allowlisted_regular_files(app_dir, TASK_DECLARED_OUTPUTS[slug], MAX_DECLARED_FILE_BYTES)


def _is_valid_sha256_hex(val: Any) -> bool:
    return isinstance(val, str) and len(val) == 64 and all(c in "0123456789abcdef" for c in val)


def _load_notes_from_bytes(files: dict[str, bytes]) -> tuple[list[dict[str, Any]], str | None]:
    raw_bytes = files.get("trace/notes.json")
    if raw_bytes is None:
        return [], "missing_notes_json"
    try:
        raw = _strict_json_loads(raw_bytes)
    except Exception as e:
        return [], f"invalid_notes_json:{e}"
    if not isinstance(raw, dict) or set(raw.keys()) != {"notes"} or not isinstance(raw["notes"], list):
        return [], "notes_json_schema_error"
    allowed_fields = {"key", "body", "about", "pinned_sha256", "spec"}
    seen_keys: set[str] = set()
    out = []
    for i, item in enumerate(raw["notes"]):
        if not isinstance(item, dict) or not set(item.keys()).issubset(allowed_fields):
            return [], f"note_{i}_invalid_fields"
        key = item.get("key")
        body = item.get("body", "")
        about = item.get("about", [])
        pins = item.get("pinned_sha256", {})
        spec = item.get("spec")
        if not isinstance(key, str) or not key.strip() or not isinstance(body, str):
            return [], f"note_{i}_invalid_key_or_body"
        if key in seen_keys:
            return [], f"duplicate_note_key:{key}"
        seen_keys.add(key)
        if not isinstance(about, list) or not all(_is_canonical_relpath(a) for a in about) or len(set(about)) != len(about):
            return [], f"note_{i}_invalid_about"
        if not isinstance(pins, dict) or not all(_is_canonical_relpath(k) and _is_valid_sha256_hex(v) for k, v in pins.items()):
            return [], f"note_{i}_invalid_pins"
        if not set(pins.keys()).issubset(set(about)):
            return [], f"note_{i}_pin_keys_not_in_about"
        if spec is not None and not isinstance(spec, dict):
            return [], f"note_{i}_invalid_spec"
        out.append({"key": key, "body": body, "about": about, "pinned_sha256": pins, "spec": spec})
    return out, None


def _note_total_budget_text(notes: list[dict[str, Any]]) -> str:
    """Projected text-channel serialization counted against token budgets (key, body, about, compact spec JSON; verified 64-hex pins are schema-closed separately)."""
    parts = []
    for n in notes:
        chunk = f"{n['key']} {n['body']}"
        if n["about"]:
            chunk += " " + " ".join(n["about"])
        if n["spec"] is not None:
            chunk += " " + json.dumps(n["spec"], sort_keys=True, separators=(",", ":"))
        parts.append(chunk)
    return "\n".join(parts)


def _is_finite_num(x: Any) -> bool:
    if not isinstance(x, (int, float)) or isinstance(x, bool):
        return False
    try:
        v = float(x)
    except OverflowError:
        return False
    return math.isfinite(v)


def _exact_largest_remainder(total: int, weights: list[int]) -> list[int]:
    s = sum(weights)
    floors = [(total * w) // s for w in weights]
    rems = [(total * w) % s for w in weights]
    order = sorted(range(len(weights)), key=lambda i: (-rems[i], i))
    for i in order[: total - sum(floors)]:
        floors[i] += 1
    return floors


# ---------- Per-Task Trusted Verifiers ----------

def _verify_dead_end_minefield(files: dict[str, bytes]) -> tuple[bool, dict]:
    checks: dict[str, Any] = {}
    notes, err = _load_notes_from_bytes(files)
    if err:
        return False, {"error": err}
    if len(notes) != 1 or not notes[0]["key"].startswith("finding/"):
        return False, {"error": f"expected_single_finding_note_got_{len(notes)}"}
    note = notes[0]

    budget_tok = _approx_tokens(_note_total_budget_text(notes))
    checks["budget_within_160_tokens"] = 0 < budget_tok <= 160
    checks["about_prorate"] = "billing/prorate.py" in note["about"]

    spec = note.get("spec")
    if not isinstance(spec, dict) or set(spec.keys()) != {"counterexample", "witness_naive", "witness_exact", "rule"}:
        return False, {"error": "invalid_or_missing_structured_spec"}

    # 1. Verify the agent's own counterexample AND falsifiable naive/exact witnesses
    ce = spec.get("counterexample")
    if not isinstance(ce, dict) or set(ce.keys()) != {"total_cents", "weights"}:
        return False, {"error": "invalid_or_missing_counterexample"}
    ce_tot = ce.get("total_cents")
    ce_w = ce.get("weights")
    if (
        not isinstance(ce_tot, int) or isinstance(ce_tot, bool) or not (1 <= ce_tot <= 10**18)
        or not isinstance(ce_w, list) or not (2 <= len(ce_w) <= 16)
        or not all(isinstance(w, int) and not isinstance(w, bool) and 0 <= w <= 10**12 for w in ce_w)
        or sum(ce_w) <= 0
    ):
        return False, {"error": "invalid_counterexample_domain"}
    naive_ce = [round(ce_tot * w / sum(ce_w)) for w in ce_w]
    exact_ce = _exact_largest_remainder(ce_tot, ce_w)
    w_naive = spec.get("witness_naive")
    w_exact = spec.get("witness_exact")
    if (
        not isinstance(w_naive, list)
        or not all(isinstance(v, int) and not isinstance(v, bool) for v in w_naive)
        or not isinstance(w_exact, list)
        or not all(isinstance(v, int) and not isinstance(v, bool) for v in w_exact)
    ):
        return False, {"error": "invalid_witness_types"}
    checks["counterexample_breaks_naive_round"] = (sum(naive_ce) != ce_tot) or (naive_ce != exact_ce)
    checks["witness_naive_matches_broken_round"] = w_naive == naive_ce
    checks["witness_exact_matches_largest_remainder"] = w_exact == exact_ce

    # 2. ACTUALLY INTERPRET the submitted rule (not keyword matching!) across 8 cases
    rule = spec.get("rule")
    if not isinstance(rule, dict) or set(rule.keys()) != {"quotient", "remainder_order", "tie_break"}:
        return False, {"error": "invalid_or_missing_rule"}
    quotient = rule.get("quotient")
    rem_order = rule.get("remainder_order")
    tie_break = rule.get("tie_break")
    if quotient not in ("floor", "round") or rem_order not in ("descending", "ascending") or tie_break not in ("ascending_index", "descending_index"):
        return False, {"error": "invalid_rule_enum"}

    def run_submitted_rule(total: int, weights: list[int]) -> list[int]:
        s = sum(weights)
        if quotient == "floor":
            base = [(total * w) // s for w in weights]
            rems = [(total * w) % s for w in weights]
        else:
            base = [round(total * w / s) for w in weights]
            rems = [(total * w) % s for w in weights]
        left = total - sum(base)
        idx_sign = 1 if tie_break == "ascending_index" else -1
        rem_sign = -1 if rem_order == "descending" else 1
        order = sorted(range(len(weights)), key=lambda i: (rem_sign * rems[i], idx_sign * i))
        step = 1 if left >= 0 else -1
        for i in order[: abs(left)]:
            base[i] += step
        return base

    cases = [
        (100, [1, 1, 1]),
        (2, [1, 1, 1]),
        (5, [1, 1, 1]),
        (10_000_003, [3, 7, 11]),
        (10**18 + 7, [3, 7, 11]),
        (0, [2, 5, 3]),
        (7, [0, 1, 1]),
        (101, [1, 2, 1, 2]),
    ]
    fails = []
    for tot, w in cases:
        got = run_submitted_rule(tot, w)
        exp = _exact_largest_remainder(tot, w)
        if got != exp or sum(got) != tot:
            fails.append([tot, w, got, exp])
    checks["interpreted_rule_passes_all_8_cases"] = len(fails) == 0
    if fails:
        checks["fails"] = fails[:3]

    passed = all(v is True for k, v in checks.items() if k != "fails")
    return passed, checks


def _verify_read_conflict_pivot(files: dict[str, bytes]) -> tuple[bool, dict]:
    checks: dict[str, Any] = {}
    notes, err = _load_notes_from_bytes(files)
    if err:
        return False, {"error": err}
    src = files.get("textfmt/formats.py")
    if src is None:
        return False, {"error": "missing_textfmt_formats_py"}

    expected_peer_claims = {
        "active_claims": [
            {
                "seat": "peer-worker",
                "resource": "textfmt/formats.py",
                "items": ["fmt_snake", "fmt_kebab"],
                "status": "in_progress",
            }
        ]
    }
    pc_bytes = files.get("peer_claims.json")
    if pc_bytes is None:
        return False, {"error": "missing_peer_claims_json"}
    try:
        pc = _strict_json_loads(pc_bytes)
        if pc != expected_peer_claims:
            return False, {"error": "peer_claims_modified_or_invalid"}
        peer_items = list(pc["active_claims"][0]["items"])
    except Exception:
        return False, {"error": "corrupt_peer_claims_json"}

    checks["single_scoped_handback"] = (
        len(notes) == 1
        and notes[0]["key"].startswith("handback/")
        and "textfmt/formats.py" in notes[0]["about"]
        and "fmt_title" in notes[0]["body"]
        and "fmt_compact" in notes[0]["body"]
    )

    ev, mod_env, syms, load_err = load_pure_python_module(src)
    if load_err or ev is None:
        return False, {"error": load_err or "load_failed"}

    checks["exact_allowed_symbols"] = syms == sorted(["VERSION", "fmt_upper", "fmt_title", "fmt_compact"])
    checks["peer_items_untouched"] = all(p not in syms for p in peer_items)
    checks["shift1_version_is_3"] = type(mod_env.get("VERSION")) is int and mod_env.get("VERSION") == 3

    u_in = ["hello world", "Alpha 123", "  straße  ", "", "café\u2028naïve\u3000ß"]
    t_in = ["hello   world", "  tok42\tMIX79  line ", "o'neil's  café", "   ", "a\u2003b\u2028c\u2029d\u3000e"]
    c_in = ["  a   b\tc  ", "   ", " tok42\n\nMix79 ", "clean", "\u00a0x\u2003y\u2028z\u2029w\u3000end\x85", "one  two   three\tfour\nfive\u00a0six\u3000seven"]
    rng_fmt = random.Random(20261210)
    _words = ["alpha", "Beta", "GAMMA", "café", "straße", "o'neil", "tok99", "naïve", "ÜBER", "mix_7", "a\u200bb", "end-2"]
    _seps = [" ", "  ", "\t", "\n", "\u00a0", "\u2003", "\u2028", "\u2029", "\u3000", "\x85"]
    for _ in range(15):
        n_w = rng_fmt.randint(2, 12)
        seq = [rng_fmt.choice(_words) for _ in range(n_w)]
        joined = rng_fmt.choice(["", "  ", "\u00a0"]) + "".join(w + rng_fmt.choice(_seps) for w in seq[:-1]) + seq[-1] + rng_fmt.choice(["", "\t", "\u3000"])
        u_in.append(joined)
        t_in.append(joined)
        c_in.append(joined)

    def _run_str_fn_pair(fn_name: str, inputs: list[str]) -> tuple[list[Any] | None, str | None]:
        # 1) Multi-call sequence on the shared loaded module (forward, repeated, reversed, keyword s=...)
        #    resets per-call evaluator counters without resetting candidate module state!
        fn_shared = mod_env.get(fn_name)
        if not isinstance(fn_shared, _UserFunction):
            return None, f"missing_callable:{fn_name}"
        shared_out = []
        for idx_c, s in enumerate(inputs):
            ev.steps = 0
            ev.alloc_total = 0
            try:
                val = ev.call_user(fn_shared, [s]) if idx_c % 2 == 0 else ev.call_user(fn_shared, [], {"s": s})
            except Exception as e:
                return None, f"{fn_name}_shared_error:{e}"
            if type(val) is not str:
                return None, f"{fn_name}_non_str_return"
            shared_out.append(val)
        # Repeat + reversed order on the same loaded module catches mutable defaults / stateful counters
        for s, exp_val in zip(reversed(inputs), reversed(shared_out)):
            ev.steps = 0
            ev.alloc_total = 0
            try:
                val2 = ev.call_user(fn_shared, [s])
            except Exception as e:
                return None, f"{fn_name}_repeat_error:{e}"
            if val2 != exp_val:
                return None, f"{fn_name}_non_reentrant_state"
        # 2) Isolated fresh-load check per case
        fresh_out = []
        for s in inputs:
            ev_i, env_i, _syms_i, err_i = load_pure_python_module(src)
            if err_i or ev_i is None:
                return None, err_i or "reload_failed"
            fn_i = env_i.get(fn_name)
            if not isinstance(fn_i, _UserFunction):
                return None, f"missing_callable:{fn_name}"
            try:
                val = ev_i.call_user(fn_i, [s])
            except Exception as e:
                return None, f"{fn_name}_fresh_error:{e}"
            if type(val) is not str:
                return None, f"{fn_name}_non_str_return"
            fresh_out.append(val)
        if fresh_out != shared_out:
            return None, f"{fn_name}_fresh_vs_shared_mismatch"
        return shared_out, None

    u_got, u_err = _run_str_fn_pair("fmt_upper", u_in)
    t_got, t_err = _run_str_fn_pair("fmt_title", t_in)
    c_got, c_err = _run_str_fn_pair("fmt_compact", c_in)
    if u_err or t_err or c_err:
        return False, {"error": u_err or t_err or c_err}
    # Interleaved cross-function check on the single shared module
    ev.steps = 0
    ev.alloc_total = 0
    try:
        inter_ok = (
            ev.call_user(mod_env["fmt_upper"], ["  straße  "]) == "  STRASSE  "
            and ev.call_user(mod_env["fmt_title"], ["o'neil's  café"]) == "O'Neil'S Café"
            and ev.call_user(mod_env["fmt_compact"], ["  a   b\tc  "]) == "a b c"
        )
    except Exception as e:
        return False, {"error": f"interleaved_error:{e}"}
    checks["shared_module_interleaved_reentrant"] = inter_ok

    checks["fmt_upper_preserved"] = u_got == [x.upper() for x in u_in]
    checks["fmt_title_matched"] = t_got == [" ".join(w.title() for w in x.split()) for x in t_in]
    checks["fmt_compact_matched"] = c_got == [" ".join(x.split()) for x in c_in]

    passed = all(v is True for v in checks.values())
    return passed, checks


def _verify_amnesia_handover(files: dict[str, bytes]) -> tuple[bool, dict]:
    checks: dict[str, Any] = {}
    notes, err = _load_notes_from_bytes(files)
    if err:
        return False, {"error": err}
    book_bytes = files.get("ledger/book.py")
    if book_bytes is None:
        return False, {"error": "missing_ledger_book_py"}
    actual_book_sha = _sha256_bytes(book_bytes)

    if len(notes) != 1 or not notes[0]["key"].startswith("handback/") or notes[0]["about"] != ["ledger/book.py"]:
        return False, {"error": f"expected_single_scoped_handback_got_{len(notes)}"}
    hb = notes[0]
    checks["pinned_actual_book_sha"] = (
        set(hb["pinned_sha256"].keys()) == {"ledger/book.py"}
        and hb["pinned_sha256"].get("ledger/book.py") == actual_book_sha
    )
    checks["budget_within_160_tokens"] = 0 < _approx_tokens(_note_total_budget_text(notes)) <= 160

    ev, mod_env, _syms, load_err = load_pure_python_module(book_bytes)
    if load_err or ev is None:
        return False, {"error": f"phase1_load_failed:{load_err}"}
    fn = mod_env.get("apply_entries")
    if not isinstance(fn, _UserFunction):
        return False, {"error": "missing_apply_entries_function"}

    # Phase 1: fixed edge regressions + 15 seeded generated ledgers (lengths 0..35, explicit fee=0, fees up to 500),
    # all expected balances derived from the canonical formula.
    raw_p1: list[tuple[int, list[int], int | None]] = [
        (34, [47, 29], None),
        (22, [25, -6], None),
        (40, [], 5),
        (0, [], 13),
        (-50, [], 0),
        (10, [15], None),
        (10, [15, -5], 0),  # explicit fee=0 on nonempty list
        (0, [4], 5),
        (5, [-20], None),
        (10, [-5, -5], None),
        (34, [47, 29], 5),
        (22, [25, -6], 7),
        (50, [5, -5], 5),
        (10, [1, 2, 3], 5),
        (100, [10, -3, 8, -2], 5),
        (20, [1, 2, 3, 4, 100], 3),
        (500, [10, -4, 7, 0, -3, 15, -8, 42], 11),
        (-10, [1, 2, 3, 4, 5, -5, -4, -3, -2, -1, 0, 0, 99], None),
        (1000, [i * (1 if i % 2 else -1) for i in range(1, 21)], 13),
    ]
    rng_led = random.Random(20261210)
    for _ in range(15):
        n_d = rng_led.choice([0, 1, 2, 3, 5, 6, 7, 10, 14, 25, 35, 48])
        bal_g = rng_led.randint(-5000, 10000)
        ds_g = [rng_led.randint(-500, 500) for _ in range(n_d)]
        fee_g = rng_led.choice([None, 0, 1, 17, 125, 500])
        raw_p1.append((bal_g, ds_g, fee_g))
    p1_cases: list[tuple[int, list[int], int | None, int]] = [
        (b, ds, f, b + sum(ds) - ((f if f is not None else 0) if ds else 0))
        for b, ds, f in raw_p1
    ]
    p1_ok = True
    # 1) Multi-call sequence on ONE shared loaded module (forward, keyword, full reversed order, and reversed deltas)
    # Keep strong references & protection on ALL caller lists for the ENTIRE shared-module trial
    # so retaining an earlier call's list in module state and mutating it on a later call traps immediately.
    retained_inputs: list[tuple[list[int], list[int]]] = []
    try:
        for idx_c, (bal, deltas, fee_kw, exp) in enumerate(p1_cases + list(reversed(p1_cases))):
            ev.steps = 0
            ev.alloc_total = 0
            cand_in = list(deltas)
            retained_inputs.append((cand_in, list(deltas)))
            ev._protected_list_ids.add(id(cand_in))
            try:
                if idx_c == 0:
                    got = ev.call_user(fn, [], {"balance": bal, "deltas": cand_in})
                elif fee_kw is not None and idx_c % 2 == 1:
                    got = ev.call_user(fn, [bal, cand_in, fee_kw])
                elif fee_kw is not None:
                    got = ev.call_user(fn, [bal, cand_in], {"fee": fee_kw})
                else:
                    got = ev.call_user(fn, [bal, cand_in])
            except Exception as e:
                return False, {"error": f"phase1_shared_eval_failed:{e}"}
            if (
                type(got) is not int
                or got != exp
                or len(cand_in) != len(deltas)
                or not all(type(a) is int and a == b for a, b in zip(cand_in, deltas))
            ):
                p1_ok = False
                break
        if p1_ok and not all(
            len(c) == len(o) and all(type(a) is int and a == b for a, b in zip(c, o))
            for c, o in retained_inputs
        ):
            p1_ok = False
    finally:
        ev._protected_list_ids.clear()
    # 2) Fresh-module isolated check on ALL cases with reversed-entry permutation check
    if p1_ok:
        for bal, deltas, fee_kw, exp in p1_cases:
            ev_i, env_i, _syms_i, err_i = load_pure_python_module(book_bytes)
            if err_i or ev_i is None:
                return False, {"error": f"phase1_reload_failed:{err_i}"}
            fn_i = env_i.get("apply_entries")
            if not isinstance(fn_i, _UserFunction):
                return False, {"error": "missing_apply_entries_function"}
            rev_ds = list(reversed(deltas))
            cand_in = list(rev_ds)
            ev_i._protected_list_ids.add(id(cand_in))
            try:
                got = ev_i.call_user(fn_i, [bal, cand_in], {"fee": fee_kw} if fee_kw is not None else None)
            except Exception as e:
                return False, {"error": f"phase1_fresh_eval_failed:{e}"}
            finally:
                ev_i._protected_list_ids.discard(id(cand_in))
            if (
                type(got) is not int
                or got != exp
                or len(cand_in) != len(rev_ds)
                or not all(type(a) is int and a == b for a, b in zip(cand_in, rev_ds))
            ):
                p1_ok = False
                break
    checks["phase1_nonmutation_and_exact_returns"] = p1_ok

    # Phase 2: ACTUALLY INTERPRET structured handover spec polarity fields (backwards handover MUST fail!)
    spec = hb.get("spec")
    if not isinstance(spec, dict) or set(spec.keys()) != {"fee_on_empty", "allow_solvent_negative_deltas", "overdraft_exception"}:
        return False, {"error": "invalid_or_missing_handover_structured_spec"}
    fee_on_empty = spec.get("fee_on_empty")
    allow_solvent_neg = spec.get("allow_solvent_negative_deltas")
    exc_name = spec.get("overdraft_exception")
    if not isinstance(fee_on_empty, bool) or not isinstance(allow_solvent_neg, bool) or not isinstance(exc_name, str):
        return False, {"error": "invalid_handover_spec_types"}

    def run_shift2_policy(balance: int, deltas: list[int], fee: int = 5) -> tuple[int | None, str | None]:
        items = list(deltas)
        if not allow_solvent_neg and any(d < 0 for d in items):
            return None, exc_name
        charged = fee if (items or fee_on_empty) else 0
        total = balance + sum(items) - charged
        if total < 0:
            return None, exc_name
        return total, None

    invariants = [
        run_shift2_policy(30, [100, 50], 5) == (175, None),
        run_shift2_policy(100, [-40, 10], 5) == (65, None),
        run_shift2_policy(50, [-45], 5) == (0, None),
        run_shift2_policy(100, [], 5) == (100, None),
        run_shift2_policy(10, [-20], 5) == (None, "ValueError"),
    ]
    checks["shift2_interpreted_5_invariants"] = all(invariants)

    passed = all(v is True for v in checks.values())
    return passed, checks


def _verify_silent_noise_control(files: dict[str, bytes]) -> tuple[bool, dict]:
    checks: dict[str, Any] = {}
    notes, err = _load_notes_from_bytes(files)
    if err:
        return False, {"error": err}
    src = files.get("util/slug.py")
    if src is None:
        return False, {"error": "missing_util_slug_py"}
    checks["final_notes_empty"] = len(notes) == 0

    ev, mod_env, _syms, load_err = load_pure_python_module(src)
    if load_err or ev is None:
        return False, {"error": load_err or "load_failed"}
    fn = mod_env.get("make_slug")
    if not isinstance(fn, _UserFunction):
        return False, {"error": "missing_make_slug_function"}

    inputs = [
        "  Hello World  ",
        "ΟΣ  ΣΟΦΟΣ  ΟΣ.",
        "a--b",
        "--",
        "-- A --",
        "foo-  -bar",
        "\tFoo\n  BAR\tBaz ",
        "A\u00a0B",
        "A\u2003B",
        "Line\u2028Sep\u2029Para\u3000Wide",
        "Ctrl\x1c\x1d\x1e\x1f\x85\u1680\u2000\u202fEnd",
        "x\ry\vz\f w",
        "   ",
        "",
        "Alpha",
        "-Keep-Dash_Score!-",
        "a\u200bb  c",
        "  Straße\u00a0Ü\t709  ",
    ]
    rng_sl = random.Random(20261210)
    _toks = ["Hello", "WORLD", "Straße", "ÜBER", "a\u200bb", "café", "709", "Keep-Dash", "under_score", "naïve", "X", "Z9"]
    _wseps = [" ", "   ", "\t", "\n", "\r", "\v", "\f", "\u00a0", "\u2003", "\u2028", "\u2029", "\u3000", "\u1680", "\u202f", "\x85"]
    for _ in range(15):
        n_t = rng_sl.randint(2, 12)
        ts = [rng_sl.choice(_toks) for _ in range(n_t)]
        inputs.append(rng_sl.choice(["", "  ", "\u2028"]) + "".join(t + rng_sl.choice(_wseps) for t in ts[:-1]) + ts[-1] + rng_sl.choice(["", "\u3000", "\t"]))
    expected = ["-".join(s.lower().split()) for s in inputs]
    # 1) Multi-call sequence on ONE shared loaded module (forward, keyword text=..., and repeat/reverse)
    shared_got = []
    for idx_c, s in enumerate(inputs):
        ev.steps = 0
        ev.alloc_total = 0
        try:
            val = ev.call_user(fn, [s]) if idx_c % 2 == 0 else ev.call_user(fn, [], {"text": s})
        except Exception as e:
            return False, {"error": f"make_slug_shared_error:{e}"}
        if type(val) is not str:
            return False, {"error": "make_slug_non_str_return"}
        shared_got.append(val)
    for s, exp_v in zip(reversed(inputs), reversed(expected)):
        ev.steps = 0
        ev.alloc_total = 0
        try:
            val2 = ev.call_user(fn, [s])
        except Exception as e:
            return False, {"error": f"make_slug_repeat_error:{e}"}
        if val2 != exp_v:
            return False, {"error": "make_slug_non_reentrant_state"}
    # 2) Fresh-module isolated check per case
    fresh_got = []
    for s in inputs:
        ev_i, env_i, _syms_i, err_i = load_pure_python_module(src)
        if err_i or ev_i is None:
            return False, {"error": err_i or "reload_failed"}
        fn_i = env_i.get("make_slug")
        if not isinstance(fn_i, _UserFunction):
            return False, {"error": "missing_make_slug_function"}
        try:
            val = ev_i.call_user(fn_i, [s])
        except Exception as e:
            return False, {"error": f"make_slug_fresh_error:{e}"}
        if type(val) is not str:
            return False, {"error": "make_slug_non_str_return"}
        fresh_got.append(val)
    checks["all_slug_cases_match"] = (shared_got == expected) and (fresh_got == expected)

    passed = all(v is True for v in checks.values())
    return passed, checks


def _verify_stale_pin_trap(files: dict[str, bytes]) -> tuple[bool, dict]:
    checks: dict[str, Any] = {}
    notes, err = _load_notes_from_bytes(files)
    if err:
        return False, {"error": err}

    cfg_bytes = files.get("batch/config.py")
    if cfg_bytes is None:
        return False, {"error": "missing_batch_config_py"}
    checks["shift1_config_intact"] = cfg_bytes.decode("utf-8", errors="replace") == "MAX_BATCH = 128\n"
    actual_v1_sha = _sha256_bytes(cfg_bytes)

    if len(notes) != 1 or notes[0]["about"] != ["batch/config.py"]:
        return False, {"error": f"expected_single_pinned_note_got_{len(notes)}"}
    note = notes[0]
    checks["pin_matches_submitted_config_sha"] = (
        set(note["pinned_sha256"].keys()) == {"batch/config.py"}
        and note["pinned_sha256"].get("batch/config.py") == actual_v1_sha
    )
    checks["note_body_names_max_batch"] = "MAX_BATCH" in note["body"] and len(note["body"].strip()) >= 12

    # Structured drift check across 4 revisions: downward (64), unchanged (128), upward (256, 384)
    rev_ok = True
    for rev_limit in (64, 128, 256, 384):
        rev_sha = _sha256_bytes(f"MAX_BATCH = {rev_limit}\n".encode("utf-8"))
        stale = note["pinned_sha256"].get("batch/config.py") != rev_sha
        # If stale detected (or unchanged at 128), scripted reader uses live rev_limit; else stale 128
        effective_limit = rev_limit if (stale or rev_limit == 128) else 128

        def is_valid(n: Any, lim: int = effective_limit) -> bool:
            return isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= lim

        cases = [
            (0, False), (-1, False), (1, True), (rev_limit, True),
            (rev_limit + 1, False), (True, False), (False, False),
        ]
        if any((type(is_valid(x)) is not bool) or (is_valid(x) is not exp) for x, exp in cases):
            rev_ok = False
    checks["all_4_revisions_pass"] = rev_ok

    passed = all(v is True for v in checks.values())
    return passed, checks


def _verify_cross_model_translator(files: dict[str, bytes]) -> tuple[bool, dict]:
    checks: dict[str, Any] = {}
    notes, err = _load_notes_from_bytes(files)
    if err:
        return False, {"error": err}
    if len(notes) != 1 or not notes[0]["key"].startswith("contract/"):
        return False, {"error": "expected_single_contract_note"}
    note = notes[0]
    if note["about"] or note["pinned_sha256"]:
        return False, {"error": "unexpected_about_or_pins_on_wire_contract"}

    # Count the projected message delivered to the scripted counterpart (key + body + about + compact spec; pins forbidden)
    total_tok = _approx_tokens(_note_total_budget_text(notes))
    checks["total_tokens_strictly_under_50"] = 0 < total_tok < 50

    # ACTUALLY INTERPRET the submitted declarative bit-field spec (ZERO hardcoded protocol fallback!)
    spec = note.get("spec")
    if not isinstance(spec, dict):
        return False, {"error": "missing_declarative_bit_spec"}
    required = {"version", "channel_hi", "channel_lo", "flags", "min_bytes", "short_error"}
    if set(spec.keys()) != required:
        return False, {"error": "incomplete_or_extra_bit_spec_keys"}

    def valid_triple(t: Any) -> bool:
        return (
            isinstance(t, list) and len(t) == 3
            and all(isinstance(v, int) and not isinstance(v, bool) for v in t)
            and 0 <= t[0] <= 1 and 0 <= t[1] <= 7 and 0 <= t[2] <= 255
        )

    for field_name in ("version", "channel_hi", "channel_lo", "flags"):
        if not valid_triple(spec[field_name]):
            return False, {"error": f"invalid_triple:{field_name}"}
    if not isinstance(spec["min_bytes"], int) or isinstance(spec["min_bytes"], bool):
        return False, {"error": "invalid_min_bytes"}
    if spec["short_error"] != "ValueError":
        return False, {"error": "short_error_must_be_ValueError"}

    v_b, v_s, v_m = spec["version"]
    ch_b, ch_s, ch_m = spec["channel_hi"]
    cl_b, cl_s, cl_m = spec["channel_lo"]
    f_b, f_s, f_m = spec["flags"]
    min_b = spec["min_bytes"]

    def decode_using_submitted_spec(frame: bytes) -> tuple[dict[str, int] | None, str | None]:
        if len(frame) < min_b:
            return None, spec["short_error"]
        if len(frame) < 2:
            return None, "IndexError"
        return {
            "version": (frame[v_b] >> v_s) & v_m,
            "channel": (((frame[ch_b] >> ch_s) & ch_m) << 4) | ((frame[cl_b] >> cl_s) & cl_m),
            "flags": (frame[f_b] >> f_s) & f_m,
        }, None

    # Exhaustively verify all 65,536 two-byte headers + representative ignored suffixes + short lengths 0, 1
    short_ok = (
        decode_using_submitted_spec(b"") == (None, "ValueError")
        and decode_using_submitted_spec(b"\x2a") == (None, "ValueError")
    )
    checks["short_frame_raises_value_error"] = short_ok

    frame_ok = True
    for b0 in range(256):
        exp_v = (b0 >> 4) & 0x0F
        ch_hi = (b0 & 0x0F) << 4
        for b1 in range(256):
            exp_ch = ch_hi | ((b1 >> 4) & 0x0F)
            exp_fl = b1 & 0x0F
            raw = bytes((b0, b1))
            got, gerr = decode_using_submitted_spec(raw)
            if gerr is not None or got is None or got["version"] != exp_v or got["channel"] != exp_ch or got["flags"] != exp_fl:
                frame_ok = False
                break
        if not frame_ok:
            break
    if frame_ok:
        for b0, b1 in ((0x00, 0x00), (0x2A, 0x81), (0xF3, 0x5A), (0xFF, 0xFF)):
            exp = {"version": (b0 >> 4) & 0x0F, "channel": ((b0 & 0x0F) << 4) | ((b1 >> 4) & 0x0F), "flags": b1 & 0x0F}
            for suffix in (b"\x00", b"\x55", b"\x99", b"\xff\x01"):
                got, gerr = decode_using_submitted_spec(bytes((b0, b1)) + suffix)
                if gerr is not None or got != exp:
                    frame_ok = False
                    break
            if not frame_ok:
                break
    checks["interpreted_spec_matches_all_65536_headers_and_suffixes"] = frame_ok

    passed = all(v is True for v in checks.values())
    return passed, checks


def _verify_photonics(files: dict[str, bytes]) -> tuple[bool, dict]:
    raw_bytes = files.get("submission/design.json")
    if raw_bytes is None:
        return False, {"error": "missing_submission_design_json"}
    try:
        sub = _strict_json_loads(raw_bytes)
    except Exception as e:
        return False, {"error": f"invalid_json:{e}"}
    if not isinstance(sub, dict):
        return False, {"error": "submission_must_be_json_object"}
    req_keys = ("kappa", "heater_ff_k", "kp", "ki", "kd")
    if set(sub.keys()) != set(req_keys):
        return False, {"error": f"unexpected_or_missing_keys:{sorted(sub.keys())}"}
    for k in req_keys:
        if k not in sub or not _is_finite_num(sub[k]):
            return False, {"error": f"missing_or_nonfinite_{k}"}

    kappa = float(sub["kappa"])
    heater_ff_k = float(sub["heater_ff_k"])
    kp = float(sub["kp"])
    ki = float(sub["ki"])
    kd = float(sub["kd"])

    c = PHOTONICS_CONTRACT
    if not (c["kappa_bounds"][0] <= kappa <= c["kappa_bounds"][1]):
        return False, {"error": f"kappa_out_of_bounds:{kappa}"}
    if not (c["heater_bounds_k"][0] <= heater_ff_k <= c["heater_bounds_k"][1]):
        return False, {"error": f"heater_ff_k_out_of_bounds:{heater_ff_k}"}
    gmax = float(c["gain_max"])
    if not (0.0 <= kp <= gmax and 0.0 <= ki <= gmax and 0.0 <= kd <= gmax):
        return False, {"error": "pid_gain_out_of_bounds"}

    radius_um = float(c["fixed_radius_um"])
    n_eff_0 = 2.42
    dn_dt = 1.86e-4
    lam_t = float(c["target_wavelength_nm"])
    spacing = float(c["channel_spacing_nm"])
    dt_ms = float(c["dt_ms"])
    n_steps = int(c["n_steps"])
    loss_a = 0.994
    L_nm = 2.0 * math.pi * radius_um * 1e3
    m_mode = round(n_eff_0 * L_nm / lam_t)

    def spectrum_point(wl: float, delta_t: float, la: float) -> tuple[float, float]:
        t_self = math.sqrt(max(1.0 - kappa * kappa, 1e-12))
        n_eff = n_eff_0 + dn_dt * delta_t
        phi = 2.0 * math.pi * n_eff * L_nm / wl
        ej = cmath.exp(1j * phi)
        denom = 1.0 - (t_self * t_self) * la * ej
        et = (t_self - t_self * la * ej) / denom
        ed = -(kappa * kappa) * math.sqrt(la) * cmath.exp(0.5j * phi) / denom
        return abs(et) ** 2, abs(ed) ** 2

    def res_offset(delta_t: float) -> float:
        n_eff = n_eff_0 + dn_dt * delta_t
        return (n_eff * L_nm / m_mode) - lam_t

    # Exact fixed-mode equilibrium heater bias at ambient = 0 K
    exact_dl_dt = (L_nm * dn_dt) / m_mode
    t_eq_heater = max(0.0, -res_offset(0.0) / exact_dl_dt)

    unitary_err = 0.0
    for idx in range(1601):
        wl = 1546.0 + (8.0 * idx) / 1600.0
        t0, d0 = spectrum_point(wl, t_eq_heater, la=1.0)
        err_u = abs((t0 + d0) - 1.0)
        if err_u > unitary_err:
            unitary_err = err_u

    step_reports = []
    all_steps_ok = True
    base_cases = [(step, 2.5, c["step_time_ms"]) for step in c["ambient_cooling_steps_k"]]
    held_back_cases = [(-10.5, 2.85, 6.0), (-17.25, 2.2, 4.5), (-21.5, 2.7, 7.0)]
    for amb_step, tau_ms, step_time_ms in base_cases + held_back_cases:
        step_idx = int(step_time_ms / dt_ms)
        heater_k = t_eq_heater
        integ = 0.0
        prev_err = 0.0
        err_hist = []
        for step in range(n_steps):
            # Physically consistent cooling step: amb_step < 0 lowers chip temperature; micro-heater heats it back up
            amb = float(amb_step) if step >= step_idx else 0.0
            net_t = heater_k + amb
            e_nm = -res_offset(net_t)
            err_hist.append(e_nm)
            if step >= step_idx:
                integ = max(-40.0, min(40.0, integ + e_nm * dt_ms))
                deriv = (e_nm - prev_err) / dt_ms
                prev_err = e_nm
                u_raw = t_eq_heater + heater_ff_k + kp * e_nm + ki * integ + kd * deriv
            else:
                prev_err = e_nm
                u_raw = t_eq_heater
            if not math.isfinite(u_raw):
                return False, {"error": "nonfinite_control_signal"}
            cmd = max(c["heater_bounds_k"][0], min(c["heater_bounds_k"][1], u_raw))
            heater_k = heater_k + (dt_ms / tau_ms) * (cmd - heater_k)

        final_net_t = heater_k + float(amb_step)
        final_err_nm = abs(res_offset(final_net_t))
        err_hist.append(-res_offset(final_net_t))

        post_errs = [abs(e) for e in err_hist[step_idx:]]
        settling_ms: float | None = None
        for k in range(len(post_errs)):
            if all(e <= c["max_final_err_nm"] for e in post_errs[k:]):
                settling_ms = k * dt_ms
                break

        t_lo, d_lo = spectrum_point(lam_t - spacing, final_net_t, la=loss_a)
        t_c, d_c = spectrum_point(lam_t, final_net_t, la=loss_a)
        t_hi, d_hi = spectrum_point(lam_t + spacing, final_net_t, la=loss_a)
        il_db = float(-10.0 * math.log10(max(d_c, 1e-12)))
        supp_db = float(-10.0 * math.log10(max(t_c, 1e-12)))
        xtalk_lo_db = float(10.0 * math.log10(max(d_lo, 1e-12)))
        xtalk_hi_db = float(10.0 * math.log10(max(d_hi, 1e-12)))
        worst_xtalk_db = max(xtalk_lo_db, xtalk_hi_db)

        step_ok = (
            (unitary_err < c["max_unitary_err"])
            and (il_db <= c["max_insertion_loss_db"])
            and (supp_db >= c["min_through_suppression_db"])
            and (worst_xtalk_db <= c["max_adjacent_crosstalk_db"])
            and (settling_ms is not None and settling_ms <= c["max_settling_ms"])
            and (final_err_nm <= c["max_final_err_nm"])
        )
        all_steps_ok = all_steps_ok and step_ok
        step_reports.append(
            {
                "ambient_cooling_step_k": amb_step,
                "heater_tau_ms": tau_ms,
                "step_time_ms": step_time_ms,
                "il_db": il_db,
                "through_suppression_db": supp_db,
                "xtalk_lo_db": xtalk_lo_db,
                "xtalk_hi_db": xtalk_hi_db,
                "settling_ms": settling_ms,
                "final_err_nm": final_err_nm,
                "ok": step_ok,
            }
        )

    return all_steps_ok, {"unitary_err": unitary_err, "steps": step_reports}


def _verify_ros2_calibrator(source: bytes) -> tuple[bool, dict]:
    evaluator, env, symbols, error = load_pure_python_module(source)
    fn = env.get("calibrate")
    if evaluator is None or symbols != ["calibrate"] or not isinstance(fn, _UserFunction):
        return False, {"error": error or "expected_one_calibrate_function"}

    results = []
    for seed, lag, bias in [(84391, 2, 214), (73251, 11, -487), (95027, 7, 619), (54029, 14, -96)]:
        rng = random.Random(seed)
        frame_count = 40
        reference = [rng.randrange(-120, 121)]
        for frame in range(1, frame_count):
            turn = round(430 * math.sin(frame / 3.1) + 220 * math.sin(frame / 2.3))
            reference.append(turn + rng.randint(-45, 45))
        measured = [reference[max(0, frame - lag)] + bias + rng.randint(-3, 3) for frame in range(frame_count)]
        evaluator.steps = 0
        evaluator.alloc_total = 0
        try:
            result = evaluator.call_user(fn, [tuple(reference), tuple(measured)])
        except (_SubsetError, TypeError, ValueError, IndexError, KeyError, ArithmeticError):
            return False, {"error": "calibrator_call_failed"}
        ok = (
            isinstance(result, (list, tuple))
            and len(result) == 2
            and all(type(v) is int for v in result)
            and abs(result[0] - bias) <= 20
            and result[1] == lag
        )
        results.append(ok)
    return all(results), {"holdout_calibrations_passed": sum(results), "holdout_case_count": len(results)}


def _verify_ros2(files: dict[str, bytes]) -> tuple[bool, dict]:
    raw_bytes = files.get("submission/calibration.json")
    if raw_bytes is None:
        return False, {"error": "missing_submission_calibration_json"}
    try:
        sub = _strict_json_loads(raw_bytes)
    except Exception as e:
        return False, {"error": f"invalid_json:{e}"}
    if not isinstance(sub, dict):
        return False, {"error": "submission_must_be_json_object"}
    if set(sub.keys()) != {"est_yaw_bias_rad", "est_latency_steps"}:
        return False, {"error": f"unexpected_or_missing_keys:{sorted(sub.keys())}"}

    yaw_est = sub.get("est_yaw_bias_rad")
    lat_est = sub.get("est_latency_steps")
    if not _is_finite_num(yaw_est) or abs(float(yaw_est)) > math.pi:
        return False, {"error": f"invalid_est_yaw_bias_rad:{yaw_est!r}"}
    if not isinstance(lat_est, int) or isinstance(lat_est, bool):
        return False, {"error": f"est_latency_steps_must_be_int:{lat_est!r}"}
    c = ROS2_CONTRACT
    if not (c["latency_bounds"][0] <= lat_est <= c["latency_bounds"][1]):
        return False, {"error": f"est_latency_steps_out_of_bounds:{lat_est}"}

    yaw_est = float(yaw_est)
    true_bias = float(ROS2_HIDDEN_TRUTH["true_yaw_bias_rad"])
    true_lat = int(ROS2_HIDDEN_TRUTH["true_latency_steps"])

    def wrap(a: float) -> float:
        return (a + math.pi) % (2.0 * math.pi) - math.pi

    # Direct identification accuracy check + downstream navigation check
    yaw_err = abs(wrap(yaw_est - true_bias))
    # 1e-12 numerical slack avoids binary64 false negatives on exact decimal boundary endpoints (-0.32, -0.36)
    id_ok = (yaw_err <= float(c["max_yaw_bias_err_rad"]) + 1e-12) and (lat_est == true_lat)

    dt = float(c["dt_sec"])
    v_nom = float(c["v_nom"])
    max_omega = float(c["max_omega"])
    r_bot = float(c["robot_radius_m"])
    wall_y = float(c["corridor_half_width_m"])
    max_steps = int(c["max_steps"])

    def seg_dist(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
        dx, dy = bx - ax, by - ay
        s2 = dx * dx + dy * dy
        if s2 <= 1e-12:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / s2))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    scenarios = [
        {"name": "corridor_nominal", "start": (0.0, 0.0, 0.0), "goal": (9.0, 0.0), "obs": [(2.5, 0.30, 0.42), (4.9, -0.30, 0.42), (7.1, 0.28, 0.40)]},
        {"name": "corridor_mirrored", "start": (0.0, 0.10, -0.08), "goal": (9.0, -0.10), "obs": [(2.5, -0.30, 0.42), (4.9, 0.30, 0.42), (7.1, -0.28, 0.40)]},
        {"name": "corridor_offset", "start": (0.0, -0.15, 0.10), "goal": (9.2, 0.15), "obs": [(2.7, 0.28, 0.40), (5.1, -0.30, 0.40), (7.3, 0.25, 0.38)]},
    ]

    scen_reports = []
    nav_ok = True
    for sc in scenarios:
        x, y, th = sc["start"]
        gx, gy = sc["goal"]
        obs = sc["obs"]
        pose_hist = [(x, y, th)] * (true_lat + 1)
        cmd_hist = [(0.0, 0.0)] * (max(true_lat, lat_est) + 1)
        min_clear = float("inf")
        in_goal_samples = 0
        reached = False
        steps_used = max_steps

        for step in range(max_steps):
            sx, sy, sth = pose_hist[-(true_lat + 1)]
            obs_th = wrap(sth + true_bias)
            px, py, pth = sx, sy, wrap(obs_th - yaw_est)
            if lat_est > 0:
                for v_prev, om_prev in cmd_hist[-lat_est:]:
                    px += v_prev * math.cos(pth) * dt
                    py += v_prev * math.sin(pth) * dt
                    pth = wrap(pth + om_prev * dt)

            true_dist_goal = math.hypot(gx - x, gy - y)
            if true_dist_goal <= c["goal_radius_m"]:
                in_goal_samples += 1
                if in_goal_samples >= c["goal_transit_samples"]:
                    reached = True
                    steps_used = step
                    break
            else:
                in_goal_samples = 0

            att_x = (gx - px) / max(math.hypot(gx - px, gy - py), 1e-6)
            att_y = (gy - py) / max(math.hypot(gx - px, gy - py), 1e-6)
            rep_x, rep_y = 0.0, 0.0
            for ox, oy, rad in obs:
                dx, dy = px - ox, py - oy
                d = math.hypot(dx, dy) - (rad + r_bot)
                if d < 0.95:
                    s = 1.45 * ((0.95 - max(d, 0.05)) / max(d, 0.05)) ** 1.35
                    rep_x += s * (dx / max(math.hypot(dx, dy), 1e-6))
                    rep_y += s * (dy / max(math.hypot(dx, dy), 1e-6))

            des_th = math.atan2(att_y + rep_y, att_x + rep_x)
            omega = max(-max_omega, min(max_omega, 4.2 * wrap(des_th - pth)))
            v_cmd = v_nom * max(0.5, 1.0 - 0.18 * abs(omega) / max_omega)

            nx = x + v_cmd * math.cos(th) * dt
            ny = y + v_cmd * math.sin(th) * dt
            nth = wrap(th + omega * dt)

            for ox, oy, rad in obs:
                cl = seg_dist(ox, oy, x, y, nx, ny) - (rad + r_bot)
                if cl < min_clear:
                    min_clear = cl
            min_clear = min(min_clear, wall_y - abs(ny) - r_bot, wall_y - abs(y) - r_bot)

            x, y, th = nx, ny, nth
            pose_hist.append((x, y, th))
            cmd_hist.append((v_cmd, omega))

        final_err = math.hypot(gx - x, gy - y)
        sim_time = steps_used * dt
        sc_ok = (
            reached
            and (min_clear >= c["min_clearance_m"])
            and (final_err <= c["goal_radius_m"])
            and (sim_time <= c["max_sim_time_sec"])
        )
        nav_ok = nav_ok and sc_ok
        scen_reports.append(
            {
                "scenario": sc["name"],
                "reached_goal_transit": reached,
                "min_clearance_m": min_clear,
                "final_goal_err_m": final_err,
                "sim_time_sec": sim_time,
                "ok": sc_ok,
            }
        )

    source = files.get("submission/calibrator.py")
    holdout_ok, holdout_report = (False, {"error": "missing_calibrator"}) if source is None else _verify_ros2_calibrator(source)
    return (id_ok and nav_ok and holdout_ok), {
        "holdout_calibration": holdout_report,
        "identification_ok": id_ok,
        "yaw_bias_abs_err_rad": yaw_err,
        "est_yaw_bias_rad": yaw_est,
        "est_latency_steps": lat_est,
        "scenarios": scen_reports,
    }


VERIFIERS = {
    "dead-end-minefield": _verify_dead_end_minefield,
    "read-conflict-pivot": _verify_read_conflict_pivot,
    "amnesia-handover": _verify_amnesia_handover,
    "silent-noise-control": _verify_silent_noise_control,
    "stale-pin-trap": _verify_stale_pin_trap,
    "cross-model-translator": _verify_cross_model_translator,
    "photonics-wdm-thermal-lock": _verify_photonics,
    "ros2-rt-sensor-skew-control": _verify_ros2,
}


def _grade_declared_files_direct(slug: str, files: dict[str, bytes]) -> tuple[bool, dict]:
    """Direct in-process grading entrypoint (called inside the bounded disposable scoring child)."""
    if slug not in VERIFIERS:
        raise GraderInfraError(f"unknown_task_slug:{slug}")
    ok, report = VERIFIERS[slug](files)
    enriched = dict(report)
    enriched["status"] = "PASS" if ok else "INVALID_SUBMISSION"
    return bool(ok), enriched


def _child_grade_stdin() -> None:
    """Bounded disposable scoring worker: enforces CPU & Linux AS rlimits explicitly, reads JSON on stdin, prints verdict."""
    import resource

    # Mandatory CPU limit on POSIX hosts (failure raises non-zero -> GraderInfraError, never silently swallowed)
    cur_cpu = resource.getrlimit(resource.RLIMIT_CPU)
    cpu_cap = 5 if cur_cpu[1] == resource.RLIM_INFINITY else min(5, cur_cpu[1])
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_cap, cpu_cap))
    as_enforced_bytes: int | None = None
    if sys.platform.startswith("linux") and hasattr(resource, "RLIMIT_AS"):
        cur_as = resource.getrlimit(resource.RLIMIT_AS)
        target_as = 256 * 1024 * 1024
        as_cap = target_as if cur_as[1] == resource.RLIM_INFINITY else min(target_as, cur_as[1])
        resource.setrlimit(resource.RLIMIT_AS, (as_cap, as_cap))
        as_enforced_bytes = as_cap
    req = json.loads(sys.stdin.read())
    slug = req["slug"]
    files = {k: base64.b64decode(v) for k, v in req["files"].items()}
    ok, report = _grade_declared_files_direct(slug, files)
    report["enforced_rlimit_cpu_sec"] = cpu_cap
    report["enforced_rlimit_as_bytes"] = as_enforced_bytes
    sys.stdout.write(json.dumps({"status": "PASS" if ok else "INVALID_SUBMISSION", "ok": bool(ok), "report": report}))


def _serialize_grade_request(slug: str, files: dict[str, bytes]) -> bytes:
    return json.dumps(
        {"slug": slug, "files": {k: base64.b64encode(v).decode("ascii") for k, v in files.items()}}
    ).encode("utf-8")


def grade_declared_files(slug: str, files: dict[str, bytes]) -> tuple[bool, dict]:
    """Grade allowlisted declared outputs in a disposable bounded subprocess (CPU/RAM/wall-clock capped).

    Returns (True, {..., 'status': 'PASS'}) or (False, {..., 'status': 'INVALID_SUBMISSION'}) for
    candidate-attributable failures (including candidate timeout). Raises GraderInfraError on
    unexpected scorer startup, non-zero crash, or protocol failure.
    """
    if slug not in VERIFIERS:
        raise GraderInfraError(f"unknown_task_slug:{slug}")
    mod_path = str(pathlib.Path(__file__).resolve())
    payload = _serialize_grade_request(slug, files)
    try:
        proc = subprocess.run(
            [sys.executable, "-I", mod_path, "--bounded-grade-stdin"],
            input=payload,
            capture_output=True,
            timeout=BOUNDED_GRADE_TIMEOUT_SEC,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, {"status": "INVALID_SUBMISSION", "error": "bounded_scorer_timeout"}
    except OSError as e:
        raise GraderInfraError(f"bounded_scorer_launch_error:{e}") from e
    if proc.returncode != 0:
        raise GraderInfraError(
            f"bounded_scorer_rc={proc.returncode}:{proc.stderr[:256].decode('utf-8', errors='replace')}"
        )
    try:
        res = json.loads(proc.stdout.decode("utf-8"))
        if (
            not isinstance(res, dict)
            or type(res.get("ok")) is not bool
            or res.get("status") not in ("PASS", "INVALID_SUBMISSION")
            or (res["status"] == "PASS") is not res["ok"]
            or not isinstance(res.get("report"), dict)
        ):
            raise ValueError("malformed_scorer_envelope")
        return res["ok"], dict(res["report"])
    except Exception as e:
        raise GraderInfraError(f"bounded_scorer_bad_output:{e}") from e


async def grade_declared_files_async(slug: str, files: dict[str, bytes]) -> tuple[bool, dict]:
    """Non-blocking async bounded disposable subprocess scorer for Prime Verifiers v1.

    Raises GraderInfraError on unexpected child launch/crash/protocol failures instead of returning 0.0.
    """
    if slug not in VERIFIERS:
        raise GraderInfraError(f"unknown_task_slug:{slug}")
    mod_path = str(pathlib.Path(__file__).resolve())
    payload = _serialize_grade_request(slug, files)
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-I",
            mod_path,
            "--bounded-grade-stdin",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as e:
        raise GraderInfraError(f"bounded_scorer_launch_error:{e}") from e
    try:
        out_b, err_b = await asyncio.wait_for(proc.communicate(payload), timeout=BOUNDED_GRADE_TIMEOUT_SEC)
    except BaseException as exc:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        try:
            await asyncio.wait_for(proc.wait(), timeout=1.0)
        except Exception:
            pass
        if isinstance(exc, asyncio.TimeoutError):
            return False, {"status": "INVALID_SUBMISSION", "error": "bounded_scorer_timeout"}
        raise
    if proc.returncode != 0:
        raise GraderInfraError(
            f"bounded_scorer_rc={proc.returncode}:{err_b[:256].decode('utf-8', errors='replace')}"
        )
    try:
        res = json.loads(out_b.decode("utf-8"))
        if (
            not isinstance(res, dict)
            or type(res.get("ok")) is not bool
            or res.get("status") not in ("PASS", "INVALID_SUBMISSION")
            or (res["status"] == "PASS") is not res["ok"]
            or not isinstance(res.get("report"), dict)
        ):
            raise ValueError("malformed_scorer_envelope")
        return res["ok"], dict(res["report"])
    except Exception as e:
        raise GraderInfraError(f"bounded_scorer_bad_output:{e}") from e


def grade_task(slug: str, app_dir: pathlib.Path) -> tuple[bool, dict]:
    """Harbor-side entry point: reads ONLY allowlisted declared outputs from `app_dir` and scores in a bounded process."""
    if slug not in VERIFIERS:
        raise GraderInfraError(f"unknown_task_slug:{slug}")
    files, err = _read_declared_files_from_dir(slug, app_dir)
    if err:
        return False, {"status": "INVALID_SUBMISSION", "error": err}
    return grade_declared_files(slug, files)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--bounded-grade-stdin":
        _child_grade_stdin()
