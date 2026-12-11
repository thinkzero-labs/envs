#!/usr/bin/env python3
"""Minimal zero-dependency helper for recording scoped trace notes in trace/notes.json."""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import os
import pathlib
import tempfile
import tokenize
from typing import Any

_ALLOWED_METHODS = frozenset({
    "lower", "upper", "title", "capitalize", "casefold", "swapcase",
    "strip", "lstrip", "rstrip", "split", "rsplit", "join", "replace",
    "startswith", "endswith", "isdigit", "isalpha", "isalnum", "isspace",
    "islower", "isupper", "find", "count",
    "copy", "index", "append", "extend", "pop", "insert", "remove", "clear", "sort", "reverse",
    "get", "keys", "values", "items",
})


def _check_subset_file(path: pathlib.Path) -> tuple[bool, list[str], str]:
    """Grammar & compile-legality preflight matching the verifier's positively-allowlisted pure-Python subset."""
    try:
        raw_bytes = path.read_bytes()
        enc, _ = tokenize.detect_encoding(io.BytesIO(raw_bytes).readline)
        if enc.lower().replace("_", "-") not in ("utf-8", "utf-8-sig"):
            return False, [], f"unsupported_source_encoding:{enc}"
        compile(raw_bytes, "<candidate>", "exec", dont_inherit=True)
        src = raw_bytes.decode(enc)
        tree = ast.parse(src)
        compile(tree, "<candidate>", "exec", dont_inherit=True)
    except Exception as e:
        return False, [], f"syntax_error:{e}"

    _safe_types = {"int", "str", "bool", "list", "tuple", "dict", "set", "range"}
    _ann_containers = {"list", "tuple", "dict", "set"}

    def _v_ann(a: ast.AST | None) -> Any:
        if a is None:
            return None
        if isinstance(a, ast.Constant) and a.value is None:
            return None
        if isinstance(a, ast.Name) and a.id in _safe_types:
            return {"int": int, "str": str, "bool": bool, "list": list, "tuple": tuple, "dict": dict, "set": set, "range": range}[a.id]
        if isinstance(a, ast.BinOp) and isinstance(a.op, ast.BitOr):
            l, r = _v_ann(a.left), _v_ann(a.right)
            try:
                return l | r
            except TypeError as e:
                raise ValueError(f"invalid_union_annotation:{e}")
        if isinstance(a, ast.Subscript) and isinstance(a.value, ast.Name) and a.value.id in _ann_containers:
            cname = a.value.id
            base = {"list": list, "tuple": tuple, "dict": dict, "set": set}[cname]
            sl = a.slice
            if cname in ("list", "set"):
                if isinstance(sl, ast.Tuple):
                    raise ValueError(f"disallowed_annotation_arity:{cname}")
                return base[_v_ann(sl)]
            if cname == "dict":
                if not isinstance(sl, ast.Tuple) or len(sl.elts) != 2:
                    raise ValueError("disallowed_annotation_arity:dict")
                return base[_v_ann(sl.elts[0]), _v_ann(sl.elts[1])]
            if isinstance(sl, ast.Tuple):
                if len(sl.elts) == 0:
                    raise ValueError("disallowed_annotation_arity:tuple")
                if len(sl.elts) == 2 and isinstance(sl.elts[1], ast.Constant) and sl.elts[1].value is Ellipsis:
                    return base[_v_ann(sl.elts[0]), ...]
                return base[tuple(_v_ann(e) for e in sl.elts)]
            return base[_v_ann(sl)]
        raise ValueError(f"disallowed_annotation:{type(a).__name__}")

    def _targets(t: ast.AST) -> list[str]:
        if isinstance(t, ast.Name):
            if t.id.startswith("__"):
                raise ValueError(f"disallowed_dunder_name:{t.id}")
            if t.id in _safe_types:
                raise ValueError(f"disallowed_shadow_builtin_type:{t.id}")
            return [t.id]
        if isinstance(t, (ast.Tuple, ast.List)):
            out: list[str] = []
            for e in t.elts:
                out.extend(_targets(e))
            return out
        raise ValueError(f"disallowed_assign_target:{type(t).__name__}")

    def _v_args(a: ast.arguments) -> None:
        if a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg:
            raise ValueError("disallowed_arg_form:use_positional_or_default_args_only")
        for x in a.args:
            if x.arg.startswith("__"):
                raise ValueError(f"disallowed_dunder_arg:{x.arg}")
            if x.arg in _safe_types:
                raise ValueError(f"disallowed_shadow_builtin_type:{x.arg}")
            _v_ann(x.annotation)
        for d in a.defaults:
            _v_expr(d)

    def _v_expr(n: ast.AST) -> None:
        if isinstance(n, ast.Constant):
            if not (n.value is None or type(n.value) in (int, bool, str)):
                raise ValueError(f"disallowed_constant_type:{type(n.value).__name__}")
            return
        if isinstance(n, ast.Name):
            if n.id.startswith("__"):
                raise ValueError(f"disallowed_dunder_name:{n.id}")
            return
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            for e in n.elts:
                _v_expr(e)
            return
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if k is None:
                    raise ValueError("disallowed_dict_unpack")
                _v_expr(k); _v_expr(v)
            return
        if isinstance(n, ast.UnaryOp):
            if not isinstance(n.op, (ast.UAdd, ast.USub, ast.Not)):
                raise ValueError(f"disallowed_unaryop:{type(n.op).__name__}")
            _v_expr(n.operand); return
        if isinstance(n, ast.BinOp):
            if not isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)):
                raise ValueError(f"disallowed_binop:{type(n.op).__name__}")
            _v_expr(n.left); _v_expr(n.right); return
        if isinstance(n, ast.BoolOp):
            if not isinstance(n.op, (ast.And, ast.Or)):
                raise ValueError(f"disallowed_boolop:{type(n.op).__name__}")
            for v in n.values:
                _v_expr(v)
            return
        if isinstance(n, ast.Compare):
            _v_expr(n.left)
            prev = n.left
            for op, c in zip(n.ops, n.comparators):
                if not isinstance(op, (ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Is, ast.IsNot)):
                    raise ValueError(f"disallowed_cmp:{type(op).__name__}")
                if isinstance(op, (ast.Is, ast.IsNot)):
                    if not (
                        (isinstance(prev, ast.Constant) and (prev.value is None or isinstance(prev.value, bool)))
                        or (isinstance(c, ast.Constant) and (c.value is None or isinstance(c.value, bool)))
                    ):
                        raise ValueError("disallowed_identity_cmp_only_singletons")
                _v_expr(c)
                prev = c
            return
        if isinstance(n, ast.IfExp):
            _v_expr(n.test); _v_expr(n.body); _v_expr(n.orelse); return
        if isinstance(n, ast.Subscript):
            if isinstance(n.value, ast.Name) and n.value.id in _safe_types:
                raise ValueError(f"runtime_generic_alias_not_allowed:{n.value.id}")
            _v_expr(n.value)
            if isinstance(n.slice, ast.Slice):
                for s in (n.slice.lower, n.slice.upper, n.slice.step):
                    if s is not None:
                        _v_expr(s)
            else:
                _v_expr(n.slice)
            return
        if isinstance(n, (ast.ListComp, ast.GeneratorExp)):
            _v_expr(n.elt)
            for g in n.generators:
                if g.is_async:
                    raise ValueError("disallowed_async_comp")
                _targets(g.target); _v_expr(g.iter)
                for cond in g.ifs:
                    _v_expr(cond)
            return
        if isinstance(n, ast.Lambda):
            _v_args(n.args); _v_expr(n.body); return
        if isinstance(n, ast.Attribute):
            if n.attr.startswith("_") or n.attr not in _ALLOWED_METHODS:
                raise ValueError(f"disallowed_attribute:{n.attr}")
            _v_expr(n.value); return
        if isinstance(n, ast.Call):
            _v_expr(n.func)
            for a in n.args:
                if isinstance(a, ast.Starred):
                    raise ValueError("disallowed_star_call_arg")
                _v_expr(a)
            for kw in n.keywords:
                if kw.arg is None or kw.arg.startswith("__"):
                    raise ValueError("disallowed_kwarg")
                _v_expr(kw.value)
            return
        raise ValueError(f"disallowed_expr:{type(n).__name__}")

    def _v_stmt(s: ast.AST) -> None:
        if isinstance(s, ast.Return):
            if s.value is not None:
                _v_expr(s.value)
            return
        if isinstance(s, ast.Assign):
            for t in s.targets:
                _targets(t)
            _v_expr(s.value); return
        if isinstance(s, ast.AnnAssign):
            if not isinstance(s.target, ast.Name) or s.target.id.startswith("__"):
                raise ValueError("disallowed_annassign_target")
            if s.target.id in _safe_types:
                raise ValueError(f"disallowed_shadow_builtin_type:{s.target.id}")
            _v_ann(s.annotation)
            if s.value is not None:
                _v_expr(s.value)
            return
        if isinstance(s, ast.AugAssign):
            if not isinstance(s.target, ast.Name) or s.target.id.startswith("__"):
                raise ValueError("disallowed_augassign_target")
            if s.target.id in _safe_types:
                raise ValueError(f"disallowed_shadow_builtin_type:{s.target.id}")
            if not isinstance(s.op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod)):
                raise ValueError(f"disallowed_augop:{type(s.op).__name__}")
            _v_expr(s.value); return
        if isinstance(s, ast.If):
            _v_expr(s.test)
            for x in s.body: _v_stmt(x)
            for x in s.orelse: _v_stmt(x)
            return
        if isinstance(s, ast.For):
            _targets(s.target); _v_expr(s.iter)
            for x in s.body: _v_stmt(x)
            for x in s.orelse: _v_stmt(x)
            return
        if isinstance(s, ast.While):
            _v_expr(s.test)
            for x in s.body: _v_stmt(x)
            for x in s.orelse: _v_stmt(x)
            return
        if isinstance(s, (ast.Pass, ast.Break, ast.Continue)):
            return
        if isinstance(s, ast.Expr):
            if isinstance(s.value, ast.Constant) and isinstance(s.value.value, str):
                return
            if isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Attribute):
                _v_expr(s.value); return
            raise ValueError("disallowed_expr_stmt")
        raise ValueError(f"disallowed_stmt:{type(s).__name__}")

    bound: list[str] = []
    try:
        for idx, stmt in enumerate(tree.body):
            if isinstance(stmt, ast.ImportFrom):
                if stmt.level == 0 and stmt.module == "__future__" and len(stmt.names) == 1 and stmt.names[0].name == "annotations" and stmt.names[0].asname is None:
                    continue
                raise ValueError(f"disallowed_import_from:{stmt.module}")
            if isinstance(stmt, ast.Expr) and idx == 0 and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
                continue
            if isinstance(stmt, ast.FunctionDef):
                if stmt.decorator_list:
                    raise ValueError("disallowed_decorator")
                if getattr(stmt, "type_params", None):
                    raise ValueError("disallowed_type_params")
                if stmt.name.startswith("__"):
                    raise ValueError(f"disallowed_dunder_func:{stmt.name}")
                if stmt.name in _safe_types:
                    raise ValueError(f"disallowed_shadow_builtin_type:{stmt.name}")
                _v_args(stmt.args)
                _v_ann(stmt.returns)
                for x in stmt.body: _v_stmt(x)
                bound.append(stmt.name); continue
            if isinstance(stmt, ast.Assign):
                for t in stmt.targets: bound.extend(_targets(t))
                _v_expr(stmt.value); continue
            if isinstance(stmt, ast.AnnAssign):
                if not isinstance(stmt.target, ast.Name) or stmt.target.id.startswith("__"):
                    raise ValueError("disallowed_top_level_annassign")
                if stmt.target.id in _safe_types:
                    raise ValueError(f"disallowed_shadow_builtin_type:{stmt.target.id}")
                if stmt.value is None:
                    raise ValueError("disallowed_valueless_top_level_annassign")
                _v_ann(stmt.annotation)
                _v_expr(stmt.value)
                bound.append(stmt.target.id); continue
            raise ValueError(f"disallowed_top_level_stmt:{type(stmt).__name__}")
    except ValueError as e:
        return False, [], str(e)
    return True, sorted({n for n in bound if not n.startswith("_")}), ""


def _sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _normalize_rel(rel: str) -> str:
    s = rel.strip()
    while s.startswith("./"):
        s = s[2:]
    p = pathlib.PurePosixPath(s)
    if not s or s.startswith("/") or "\\" in s or any(part in ("", ".", "..") for part in p.parts):
        raise SystemExit(f"Invalid relative --about path: {rel!r}")
    return p.as_posix()


def _approx_tokens(text: str) -> int:
    s = text.strip()
    return 0 if not s else max(1, (len(s) + 3) // 4)


def _budget_tokens(notes: list[dict]) -> int:
    parts = []
    for n in notes:
        chunk = f"{n['key']} {n['body']}"
        if n.get("about"):
            chunk += " " + " ".join(n["about"])
        if n.get("spec") is not None:
            chunk += " " + json.dumps(n["spec"], sort_keys=True, separators=(",", ":"))
        parts.append(chunk)
    return _approx_tokens("\n".join(parts))


def main() -> None:
    default_root = str(pathlib.Path(__file__).resolve().parent)
    ap = argparse.ArgumentParser(description="Record or inspect scoped trace notes.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_put = sub.add_parser("put")
    p_put.add_argument("key")
    p_put.add_argument("body", nargs="?", default="")
    p_put.add_argument("--about", action="append", default=[])
    p_put.add_argument("--spec-json", default=None, help="Optional JSON object for structured contract fields")
    p_put.add_argument("--workdir", default=default_root)

    p_ls = sub.add_parser("list")
    p_ls.add_argument("--workdir", default=default_root)

    p_chk = sub.add_parser("check-subset")
    p_chk.add_argument("path")
    p_chk.add_argument("--workdir", default=default_root)

    args = ap.parse_args()
    root = pathlib.Path(args.workdir).resolve()
    trace_path = root / "trace" / "notes.json"

    if args.cmd == "check-subset":
        clean = _normalize_rel(args.path)
        target = (root / clean).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            raise SystemExit(f"Invalid target file: {clean}")
        ok, syms, err = _check_subset_file(target)
        print(json.dumps({"ok": ok, "public_symbols": syms, "error": err}))
        raise SystemExit(0 if ok else 1)

    if args.cmd == "list":
        if not trace_path.exists():
            print("[]")
            return
        data = json.loads(trace_path.read_text(encoding="utf-8"))
        notes = data.get("notes", []) if isinstance(data, dict) else []
        print(json.dumps({"notes": notes, "approx_tokens": _budget_tokens(notes)}, indent=2))
        return

    trace_path.parent.mkdir(parents=True, exist_ok=True)
    data = {"notes": []}
    if trace_path.exists():
        loaded = json.loads(trace_path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict) or not isinstance(loaded.get("notes"), list):
            raise SystemExit("Corrupt trace/notes.json schema")
        data = loaded

    about_clean: list[str] = []
    pins: dict[str, str] = {}
    for rel in args.about:
        clean = _normalize_rel(rel)
        target = (root / clean).resolve()
        if not target.is_relative_to(root):
            raise SystemExit(f"--about path escapes workdir: {rel}")
        if not target.is_file() or target.is_symlink():
            raise SystemExit(f"--about target must be an existing regular file: {clean}")
        about_clean.append(clean)
        pins[clean] = _sha256_file(target)

    spec_obj = None
    if args.spec_json is not None:
        spec_obj = json.loads(args.spec_json)
        if not isinstance(spec_obj, dict):
            raise SystemExit("--spec-json must decode to a JSON object")

    entry = {"key": args.key, "body": args.body, "about": about_clean, "pinned_sha256": pins}
    if spec_obj is not None:
        entry["spec"] = spec_obj

    notes = [n for n in data["notes"] if n.get("key") != args.key]
    notes.append(entry)
    payload = json.dumps({"notes": notes}, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(trace_path.parent), prefix=".notes.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp_name, trace_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    print(f"OK key={args.key} pins={list(pins.keys())} approx_tokens={_budget_tokens(notes)}")


if __name__ == "__main__":
    main()
