"""Generate a design index from the declarations in the current checkout."""
import ast
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "backend/app"


def entries():
    for path in sorted((ROOT / "frontend/src/pages").glob("*.tsx")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"^(?:export )?class (\w+) extends Component", text, re.M):
            body = text[match.end():].split("\n}", 1)[0]
            methods = re.findall(r"^  (?:async )?(\w+)\(", body, re.M)
            yield "presentation.views", path, text.count("\n", 0, match.start()) + 1, match[1], [
                method + "()" for method in methods
            ]
    for layer in ("presentation", "business", "data"):
        for path in sorted((APP / layer).rglob("*.py")):
            package = ".".join(path.relative_to(APP).parent.parts)
            for cls in ast.parse(path.read_text(encoding="utf-8")).body:
                if not isinstance(cls, ast.ClassDef):
                    continue
                members = []
                for item in cls.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and not item.name.startswith("_"):
                        members.append(item.name + "()")
                    elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                        members.append(item.target.id)
                yield package, path, cls.lineno, cls.name, members


def render():
    lines = ["# Danh mục lớp Băng Market", "",
             "Tạo lại bằng lệnh python -m scripts.design_index trong thư mục backend.",
             "Tên lớp dẫn tới khai báo trong mã nguồn. Bảng liệt kê phương thức công khai và trường có chú thích kiểu được khai báo trực tiếp."]
    current = None
    for package, path, line, name, members in entries():
        if current != package:
            current = package
            lines.extend(["", f"## {package}", "", "| Lớp | Thuộc tính và phương thức |", "|---|---|"])
        link = f"{path.relative_to(ROOT).as_posix()}#L{line}"
        lines.append(f"| [{name}]({link}) | {', '.join(members) or '—'} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (ROOT / "CLASS_INDEX.md").write_text(render(), encoding="utf-8")
