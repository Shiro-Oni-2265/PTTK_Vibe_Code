"""Optional pytest plugin for the Visual Paradigm analysis model."""
from contextvars import ContextVar
from functools import wraps
from importlib import import_module
import re
import sqlite3

from fastapi import FastAPI
from sqlalchemy import event

from scripts.design_index import ROOT, entries


def analysis_classes():
    path = ROOT / "docs/uml/BangMarket-Analysis-55.vpp"
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        names = dict(db.execute("SELECT id,name FROM model_element WHERE model_type='Class'"))
        edges = []
        for (definition,) in db.execute("SELECT definition FROM model_element WHERE model_type='Generalization'"):
            parent, child = (re.search(key + rb"Model=<([^>]+)>", definition)[1].decode()
                             for key in (b"from", b"to"))
            edges.append((names[parent], names[child]))
    finally:
        db.close()
    assert len(set(names.values())) == 55 and len(set(edges)) == 17
    classes = {}
    for package, path, _, name, _ in entries():
        if name in names.values() and package in ("business.domain", "business.dto", "data.entities"):
            # Prefer the domain type over a database record with the same name.
            module = import_module(f"app.{package}.{path.stem}")
            classes.setdefault(name, getattr(module, name))
    assert not set(names.values()) - classes.keys(), set(names.values()) - classes.keys()
    for parent, child in edges:
        assert classes[parent] in classes[child].__bases__, (parent, child)
    return classes


active = ContextVar("active_http", default=False)
observed = set()
classes = {}


def pytest_collection_finish(session):
    classes.update(analysis_classes())
    original = FastAPI.__call__

    @wraps(original)
    async def monitor(self, scope, receive, send):
        token = active.set(scope["type"] == "http")
        try:
            return await original(self, scope, receive, send)
        finally:
            active.reset(token)

    FastAPI.__call__ = monitor
    for cls in classes.values():
        if cls.__module__.startswith("app.data."):
            event.listen(cls, "load", record)
            event.listen(cls, "init", record)
        else:
            cls.__init__ = instrument(cls.__init__)


def record(obj, *args):
    if active.get():
        observed.update(type(obj).__mro__)


def instrument(init):
    @wraps(init)
    def observed_init(self, *args, **kwargs):
        init(self, *args, **kwargs)
        record(self)
    return observed_init


def pytest_sessionfinish(session, exitstatus):
    missing = sorted(name for name, cls in classes.items() if cls not in observed)
    print(f"\nHTTP coverage: {len(classes)-len(missing)}/{len(classes)} classes, 17 inheritance links verified")
    if missing:
        print("Unobserved:", ", ".join(missing))
        if not exitstatus:
            session.exitstatus = 1
