import ast
from pathlib import Path

from utils.patterns import should_ignore_path


class PythonASTTool:
    COMPLEXITY_THRESHOLD = 10

    def analyze_directory(self, root: Path) -> dict:
        files_analyzed = 0
        total_classes = 0
        total_functions = 0
        total_imports = 0
        high_complexity: list[dict] = []
        unused_import_candidates: list[dict] = []
        all_imports: list[str] = []

        for path in root.rglob("*.py"):
            if should_ignore_path(path.relative_to(root)):
                continue
            try:
                source = path.read_text(encoding="utf-8", errors="ignore")
                tree = ast.parse(source)
            except SyntaxError:
                continue

            files_analyzed += 1
            rel_path = str(path.relative_to(root))

            classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
            functions = [
                n for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            imports = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))]

            total_classes += len(classes)
            total_functions += len(functions)
            total_imports += len(imports)

            for func in functions:
                complexity = self._cyclomatic_complexity(func)
                if complexity >= self.COMPLEXITY_THRESHOLD:
                    high_complexity.append({
                        "file": rel_path,
                        "function": func.name,
                        "complexity": complexity,
                        "line": func.lineno,
                    })

            imported_names = self._extract_import_names(imports)
            used_names = self._extract_used_names(tree)
            for name in imported_names:
                all_imports.append(name)
                if name not in used_names and not name.startswith("_"):
                    unused_import_candidates.append({"file": rel_path, "import": name})

        return {
            "files_analyzed": files_analyzed,
            "total_classes": total_classes,
            "total_functions": total_functions,
            "total_imports": total_imports,
            "high_complexity_functions": high_complexity[:50],
            "unused_import_candidates": unused_import_candidates[:50],
            "unique_imports": sorted(set(all_imports))[:100],
        }

    def _cyclomatic_complexity(self, node: ast.AST) -> int:
        complexity = 1
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                complexity += len(child.values) - 1
            elif isinstance(child, (ast.ExceptHandler, ast.comprehension)):
                complexity += 1
        return complexity

    def _extract_import_names(self, imports: list[ast.AST]) -> list[str]:
        names: list[str] = []
        for node in imports:
            if isinstance(node, ast.Import):
                names.extend(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    names.append(node.module.split(".")[0])
                names.extend(alias.name for alias in node.names)
        return names

    def _extract_used_names(self, tree: ast.AST) -> set[str]:
        used: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                used.add(node.id)
            elif isinstance(node, ast.Attribute):
                if isinstance(node.value, ast.Name):
                    used.add(node.value.id)
        return used
