"""Pytest plugin verifying 31 mandatory Domain operations across 20 classes during real HTTP flows."""
from __future__ import annotations

import ast
from contextvars import ContextVar
from dataclasses import dataclass
from functools import lru_cache, wraps
from importlib import import_module
import inspect
import os
from pathlib import Path
import sys
from typing import Any

from fastapi import FastAPI

BACKEND_DIR = Path(__file__).resolve().parents[1]
APP_DIR = BACKEND_DIR / "app"


@dataclass(frozen=True)
class OperationSpec:
    op_id: str
    module: str
    class_name: str
    method_name: str
    params: tuple[tuple[str, str], ...]
    return_type: str


TARGET_OPERATIONS: tuple[OperationSpec, ...] = (
    # Phase 1 - Catalog & Shop
    OperationSpec("OP-01", "app.business.domain.products", "Shop", "publish_product", (("product", "Product"),), "bool"),
    OperationSpec("OP-02", "app.business.domain.products", "Shop", "suspend", (("reason", "str"),), "None"),
    OperationSpec("OP-03", "app.business.domain.products", "Category", "add_product", (("product", "Product"),), "None"),
    OperationSpec("OP-04", "app.business.domain.products", "ProductImage", "mark_primary", (), "None"),
    OperationSpec("OP-05", "app.business.domain.products", "ProductVariant", "change_price", (("new_price", "int"),), "None"),
    # Phase 2 - Inventory & Price History
    OperationSpec("OP-06", "app.business.domain.products", "ProductVariant", "reserve", (("quantity", "int"),), "bool"),
    OperationSpec("OP-07", "app.business.domain.products", "ProductVariant", "release_reserved", (("quantity", "int"),), "None"),
    OperationSpec("OP-08", "app.business.domain.products", "InventoryAdjustment", "apply_to", (("variant", "ProductVariant"),), "None"),
    OperationSpec("OP-09", "app.business.domain.products", "VariantPriceHistory", "price_change", (), "int"),
    # Phase 3 - Checkout & Voucher
    OperationSpec("OP-10", "app.business.domain.cart_order", "CheckoutGroup", "total_due", (), "int"),
    OperationSpec("OP-11", "app.business.domain.cart_order", "CheckoutGroup", "failed_orders", (), "list[Order]"),
    OperationSpec("OP-12", "app.business.domain.voucher", "VoucherUsage", "consume", (("at", "datetime"),), "None"),
    OperationSpec("OP-13", "app.business.domain.voucher", "VoucherUsage", "release", (("at", "datetime"),), "None"),
    # Phase 4 - Payment & Shipping
    OperationSpec("OP-14", "app.business.domain.payment", "PaymentAttempt", "is_successful", (), "bool"),
    OperationSpec("OP-15", "app.business.domain.payment", "PaymentEvent", "is_successful", (), "bool"),
    OperationSpec("OP-16", "app.business.domain.shipping", "ShipmentEvent", "matches_status", (("status", "str"),), "bool"),
    # Phase 5 - Return & Refund
    OperationSpec("OP-17", "app.business.domain.returns", "ReturnRequest", "authorize", (("instructions", "str"),), "None"),
    OperationSpec("OP-18", "app.business.domain.returns", "ReturnRequest", "ship", (("tracking", "str"),), "None"),
    OperationSpec("OP-19", "app.business.domain.returns", "ReturnRequest", "receive", (("received_at", "datetime"),), "None"),
    OperationSpec("OP-20", "app.business.domain.returns", "ReturnRequest", "calculate_refund", (), "int"),
    OperationSpec("OP-21", "app.business.domain.returns", "ReturnItem", "remaining_quantity", (), "int"),
    OperationSpec("OP-22", "app.business.domain.returns", "ReturnItem", "inspect", (("good_quantity", "int"),), "None"),
    # Phase 6 - Settlement
    OperationSpec("OP-23", "app.business.domain.settlement", "Settlement", "net_payout", (), "int"),
    OperationSpec("OP-24", "app.business.domain.settlement", "Settlement", "settle", (("settled_at", "datetime"),), "None"),
    # Phase 7 - Review
    OperationSpec("OP-25", "app.business.domain.review", "Review", "edit", (("rating", "int"), ("comment", "str")), "None"),
    # Phase 8 - Support & Audit
    OperationSpec("OP-26", "app.business.domain.support", "SupportTicket", "add_message", (("message", "SupportMessage"),), "None"),
    OperationSpec("OP-27", "app.business.domain.support", "SupportTicket", "resolve", (("reply", "str"),), "None"),
    OperationSpec("OP-28", "app.business.domain.support", "SupportMessage", "is_from_admin", (), "bool"),
    OperationSpec("OP-29", "app.business.domain.audit", "AuditLog", "describes", (("entity_type", "str"), ("entity_id", "str")), "bool"),
    # Phase 9 - AI Search & Voice Search
    OperationSpec("OP-30", "app.business.domain.search", "VoiceTranscript", "normalized_text", (), "str"),
    OperationSpec("OP-31", "app.business.domain.search", "SearchIntent", "requires_clarification", (), "bool"),
)

TARGET_CLASS_KEYS: tuple[tuple[str, str], ...] = tuple(
    dict.fromkeys((spec.module, spec.class_name) for spec in TARGET_OPERATIONS)
)
assert len(TARGET_CLASS_KEYS) == 20
assert len(TARGET_OPERATIONS) == 31


_active_http_endpoint: ContextVar[str | None] = ContextVar("op_cov_http_endpoint", default=None)
_current_test_nodeid: ContextVar[str | None] = ContextVar("op_cov_test_nodeid", default=None)
_active_test_nodeid: str | None = None

_raw_hits: dict[str, set[tuple[str, str]]] = {spec.op_id: set() for spec in TARGET_OPERATIONS}
_passed_assertive_tests: set[str] = set()
_test_has_assertion: dict[str, bool] = {}

_present_classes: set[tuple[str, str]] = set()
_valid_operations: set[str] = set()
_signature_matches: set[str] = set()
_stub_or_cheat_ops: dict[str, str] = {}
_architecture_violations: list[str] = []
_instrumented = False


@lru_cache(maxsize=256)
def _parse_file(path_str: str) -> ast.Module | None:
    try:
        return ast.parse(Path(path_str).read_text(encoding="utf-8"))
    except Exception:
        return None


@lru_cache(maxsize=1024)
def _is_discarded_call_at(path_str: str, lineno: int, method_name: str) -> bool:
    """Return True if the call to `method_name` starting/spanning `lineno` is a bare `ast.Expr`."""
    tree = _parse_file(path_str)
    if tree is None:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            call = node.value
            func = call.func
            called_name = func.attr if isinstance(func, ast.Attribute) else (func.id if isinstance(func, ast.Name) else "")
            if called_name != method_name:
                continue
            start = getattr(node, "lineno", -1)
            end = getattr(node, "end_lineno", start)
            if start <= lineno <= end:
                return True
    return False


def _strip_docstring(body: list[ast.stmt]) -> list[ast.stmt]:
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        return body[1:]
    return body


def _is_stub_or_constant_method(fn_node: ast.FunctionDef) -> str | None:
    stmts = _strip_docstring(fn_node.body)
    if not stmts:
        return "empty_body"
    if len(stmts) == 1:
        only = stmts[0]
        if isinstance(only, ast.Pass):
            return "pass_only"
        if isinstance(only, ast.Expr) and isinstance(only.value, ast.Constant) and only.value.value is Ellipsis:
            return "ellipsis_only"
        if isinstance(only, ast.Raise):
            exc_txt = ast.unparse(only.exc) if only.exc else ""
            if "NotImplementedError" in exc_txt:
                return "not_implemented_error"
        if isinstance(only, ast.Return) and (only.value is None or isinstance(only.value, ast.Constant)):
            return "constant_return_stub"

    for sub in ast.walk(fn_node):
        if isinstance(sub, ast.Raise) and sub.exc is not None and "NotImplementedError" in ast.unparse(sub.exc):
            return "raises_not_implemented"

    return_nodes = [n for n in ast.walk(fn_node) if isinstance(n, ast.Return) and n.value is not None]
    if return_nodes and all(isinstance(r.value, ast.Constant) for r in return_nodes):
        # Allow multi-branch boolean logic only if it actually inspects attributes/parameters in conditions.
        names_used = {n.id for n in ast.walk(fn_node) if isinstance(n, ast.Name)}
        param_names = {a.arg for a in fn_node.args.args}
        if not (names_used & param_names):
            return "constant_without_state"
    return None


def _check_architecture_and_test_hooks() -> list[str]:
    violations: list[str] = []
    forbidden = {
        "presentation/controllers": ("app.data", "sqlalchemy", "app.business.ai"),
        "business": ("app.presentation", "fastapi"),
        "business/domain": ("app.data", "app.presentation", "app.core", "sqlalchemy", "fastapi", "pydantic"),
        "data": ("app.business", "app.presentation", "fastapi"),
        "core": ("app.business", "app.presentation", "app.data"),
    }

    for package, blocked in forbidden.items():
        pkg_dir = APP_DIR / package
        for path in pkg_dir.rglob("*.py"):
            tree = _parse_file(str(path))
            if tree is None:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    imports = [f"{node.module}.{a.name}" for a in node.names]
                elif isinstance(node, ast.Import):
                    imports = [a.name for a in node.names]
                else:
                    continue
                for target in imports:
                    if target.startswith(blocked):
                        violations.append(f"Forbidden import {target} in {path}:{node.lineno}")

    for path in (APP_DIR / "business").rglob("*.py"):
        tree = _parse_file(str(path))
        if tree is None:
            continue
        for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
            name = ast.unparse(call.func)
            if name in {"select", "insert", "update", "delete", "text"}:
                violations.append(f"Direct SQL construct {name} in {path}:{call.lineno}")
            if name.startswith(("db.", "self.db.")) and name.split(".")[-1] not in {"commit", "rollback", "flush"}:
                violations.append(f"Direct DB query {name} in {path}:{call.lineno}")

    # Reject test-only branches inside production layer packages
    for layer_pkg in ("presentation", "business", "data", "core"):
        for path in (APP_DIR / layer_pkg).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            for marker in ("PYTEST_CURRENT_TEST", "_called_from_test", "operation_coverage"):
                if marker in text:
                    violations.append(f"Test-environment hook '{marker}' found in production file {path}")

    from app.main import app as fastapi_app

    for route in fastapi_app.routes:
        if getattr(route, "path", "").startswith("/api/v1/"):
            endpoint = route.endpoint
            qual_parts = endpoint.__qualname__.split(".")
            if len(qual_parts) != 2 or not qual_parts[0].endswith("Controller"):
                violations.append(f"Non-controller endpoint {endpoint.__qualname__} for {route.path}")

    return violations


def _find_method_ast(module_name: str, class_name: str, method_name: str) -> ast.FunctionDef | None:
    rel = Path(*module_name.split(".")).with_suffix(".py")
    tree = _parse_file(str(BACKEND_DIR / rel))
    if tree is None:
        return None
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method_name:
                    return item
    return None


def _matches_signature(fn_node: ast.FunctionDef, spec: OperationSpec) -> bool:
    if fn_node.args.vararg is not None or fn_node.args.kwarg is not None or fn_node.args.kwonlyargs:
        return False
    args = fn_node.args.args
    if not args or args[0].arg != "self":
        return False
    actual_params: list[tuple[str, str]] = []
    for arg in args[1:]:
        ann = ast.unparse(arg.annotation).strip().strip("'\"") if arg.annotation is not None else ""
        actual_params.append((arg.arg, ann))
    if tuple(actual_params) != spec.params:
        return False
    ret_ann = ast.unparse(fn_node.returns).strip().strip("'\"") if fn_node.returns is not None else ""
    return ret_ann == spec.return_type


def _item_contains_assertion(item: Any) -> bool:
    obj = getattr(item, "obj", None)
    if obj is None:
        return False
    try:
        src = inspect.getsource(obj)
        import textwrap

        tree = ast.parse(textwrap.dedent(src))
    except Exception:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call):
            fn_txt = ast.unparse(node.func)
            if fn_txt.endswith("raises") or "assert" in fn_txt:
                return True
    return False


def _is_valid_production_caller(frame: Any, spec: OperationSpec) -> bool:
    if frame is None:
        return False
    filename = Path(frame.f_code.co_filename).resolve()
    try:
        rel = filename.relative_to(BACKEND_DIR)
    except ValueError:
        return False
    parts = rel.parts
    if not parts or parts[0] != "app":
        # Reject direct calls from tests/, scripts/seed*, scripts/demo*, etc.
        return False
    if spec.return_type != "None":
        if _is_discarded_call_at(str(filename), frame.f_lineno, spec.method_name):
            return False
    return True


def _wrap_operation(target_cls: type, raw_method: Any, spec: OperationSpec):
    @wraps(raw_method)
    def _traced(self, *args, **kwargs):
        endpoint = _active_http_endpoint.get()
        test_id = _current_test_nodeid.get() or _active_test_nodeid
        caller = sys._getframe(1)
        eligible = (
            endpoint is not None
            and test_id is not None
            and isinstance(self, target_cls)
            and _is_valid_production_caller(caller, spec)
        )
        result = raw_method(self, *args, **kwargs)
        if eligible:
            _raw_hits[spec.op_id].add((endpoint, test_id))
        return result

    return _traced


def pytest_collection_finish(session):
    global _instrumented
    _architecture_violations.clear()
    _architecture_violations.extend(_check_architecture_and_test_hooks())

    for item in session.items:
        _test_has_assertion[item.nodeid] = _item_contains_assertion(item)

    if _instrumented:
        return

    loaded_classes: dict[tuple[str, str], type] = {}
    for mod_name, cls_name in TARGET_CLASS_KEYS:
        try:
            mod = import_module(mod_name)
            cls = getattr(mod, cls_name, None)
        except Exception:
            cls = None
        if isinstance(cls, type) and cls.__module__ == mod_name:
            _present_classes.add((mod_name, cls_name))
            loaded_classes[(mod_name, cls_name)] = cls

    for spec in TARGET_OPERATIONS:
        cls = loaded_classes.get((spec.module, spec.class_name))
        if cls is None or spec.method_name not in cls.__dict__:
            continue
        fn_ast = _find_method_ast(spec.module, spec.class_name, spec.method_name)
        if fn_ast is None:
            continue
        stub_reason = _is_stub_or_constant_method(fn_ast)
        if stub_reason is not None:
            _stub_or_cheat_ops[spec.op_id] = stub_reason
            continue
        _valid_operations.add(spec.op_id)
        if _matches_signature(fn_ast, spec):
            _signature_matches.add(spec.op_id)

        raw_fn = cls.__dict__[spec.method_name]
        setattr(cls, spec.method_name, _wrap_operation(cls, raw_fn, spec))

    original_call = FastAPI.__call__

    @wraps(original_call)
    async def _http_monitor(self, scope, receive, send):
        if scope.get("type") == "http":
            method = scope.get("method", "HTTP")
            path = scope.get("path", "")
            token = _active_http_endpoint.set(f"{method} {path}")
            try:
                return await original_call(self, scope, receive, send)
            finally:
                _active_http_endpoint.reset(token)
        return await original_call(self, scope, receive, send)

    FastAPI.__call__ = _http_monitor
    _instrumented = True


def pytest_runtest_call(item):
    global _active_test_nodeid
    _active_test_nodeid = item.nodeid
    token = _current_test_nodeid.set(item.nodeid)
    item._op_cov_token = token


def pytest_runtest_teardown(item, nextitem):
    global _active_test_nodeid
    _active_test_nodeid = None
    token = getattr(item, "_op_cov_token", None)
    if token is not None:
        _current_test_nodeid.reset(token)
        item._op_cov_token = None


def pytest_runtest_makereport(item, call):
    if call.when == "call" and call.excinfo is None:
        if _test_has_assertion.get(item.nodeid, False):
            _passed_assertive_tests.add(item.nodeid)


def pytest_sessionfinish(session, exitstatus):
    verified_http_ops: dict[str, set[tuple[str, str]]] = {}
    for spec in TARGET_OPERATIONS:
        if spec.op_id not in _valid_operations or spec.op_id not in _signature_matches:
            continue
        valid_hits = {
            (ep, tid)
            for (ep, tid) in _raw_hits.get(spec.op_id, set())
            if tid in _passed_assertive_tests
        }
        if valid_hits:
            verified_http_ops[spec.op_id] = valid_hits

    cls_count = len(_present_classes)
    op_count = len(_valid_operations)
    sig_count = len(_signature_matches)
    http_count = len(verified_http_ops)
    missing_count = len(TARGET_OPERATIONS) - op_count
    unused_count = op_count - http_count
    arch_count = len(_architecture_violations)

    print("\nBANG MARKET - OPERATION COVERAGE\n")
    print(f"{'Target classes':<28} {cls_count}/20")
    print(f"{'Target operations':<28} {op_count}/31")
    print(f"{'Signature matches':<28} {sig_count}/31")
    print(f"{'HTTP operation coverage':<28} {http_count}/31")
    print(f"{'Missing operations':<28} {missing_count:>4}")
    print(f"{'Unused operations':<28} {unused_count:>4}")
    print(f"{'Architecture violations':<28} {arch_count:>4}")

    if missing_count or (31 - sig_count) or unused_count or arch_count:
        missing_ids = [s.op_id for s in TARGET_OPERATIONS if s.op_id not in _valid_operations]
        bad_sig_ids = [s.op_id for s in TARGET_OPERATIONS if s.op_id not in _signature_matches]
        unused_ids = [s.op_id for s in TARGET_OPERATIONS if s.op_id in _valid_operations and s.op_id not in verified_http_ops]
        if missing_ids:
            print("Missing/Stub operations:", ", ".join(missing_ids), _stub_or_cheat_ops)
        if bad_sig_ids:
            print("Signature mismatches:", ", ".join(bad_sig_ids))
        if unused_ids:
            print("Unused in HTTP flows:", ", ".join(unused_ids))
        if _architecture_violations:
            for v in _architecture_violations[:10]:
                print("Architecture violation:", v)
        if not exitstatus:
            session.exitstatus = 1
    elif os.environ.get("OPERATION_COVERAGE_VERBOSE") == "1":
        print("\nVerified HTTP Endpoints per Operation:")
        for spec in TARGET_OPERATIONS:
            hits = sorted(verified_http_ops[spec.op_id])
            sample_ep, sample_tid = hits[0]
            print(f"  {spec.op_id} {spec.class_name}.{spec.method_name} -> {sample_ep} ({sample_tid})")
