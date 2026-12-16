"""Guard the boundaries used by the UML package diagram."""
import ast
from pathlib import Path


APP = Path(__file__).resolve().parents[1] / "app"


def sources(folder):
    for path in (APP / folder).rglob("*.py"):
        yield path, ast.parse(path.read_text(encoding="utf-8"))


def test_layer_dependencies():
    forbidden = {
        "presentation/controllers": ("app.data", "sqlalchemy", "app.business.ai"),
        "business": ("app.presentation", "fastapi"),
        "business/domain": ("app.data", "app.presentation", "app.core", "sqlalchemy", "fastapi", "pydantic"),
        "data": ("app.business", "app.presentation", "fastapi"),
        "core": ("app.business", "app.presentation", "app.data"),
    }
    for package, blocked in forbidden.items():
        for path, tree in sources(package):
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    imports = [f"{node.module}.{a.name}" for a in node.names]
                elif isinstance(node, ast.Import):
                    imports = [a.name for a in node.names]
                else:
                    continue
                for target in imports:
                    assert not target.startswith(blocked), (path, node.lineno, target)


def test_business_leaves_queries_and_persistence_to_data():
    for path, tree in sources("business"):
        for call in (node for node in ast.walk(tree) if isinstance(node, ast.Call)):
            name = ast.unparse(call.func)
            assert name not in {"select", "insert", "update", "delete", "text"}, (path, call.lineno)
            if name.startswith(("db.", "self.db.")):
                assert name.split(".")[-1] in {"commit", "rollback", "flush"}, (path, call.lineno, name)


def test_api_methods_belong_to_concrete_controllers():
    from app.main import app
    from importlib import import_module

    endpoints = [route.endpoint for route in app.routes if route.path.startswith("/api/v1/")]
    assert endpoints
    for endpoint in endpoints:
        owner, method = endpoint.__qualname__.split(".")
        assert owner.endswith("Controller")
        cls = getattr(import_module(endpoint.__module__), owner)
        assert getattr(cls, method) is endpoint

