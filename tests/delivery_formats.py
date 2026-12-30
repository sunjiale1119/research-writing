"""Checks that full-paper delivery defaults to editable Word plus PDF output."""
from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[1]).resolve()


def require_any(text: str, markers: tuple[str, ...], label: str) -> None:
    assert any(marker in text for marker in markers), f"{label}: expected one of {markers}"


def main() -> None:
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    workflows = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "workflows").glob("*.md"))
    commands = (ROOT / "shared" / "commands.md").read_text(encoding="utf-8")

    require_any(skill, ("\u9ed8\u8ba4\u4ea4\u4ed8", "\u9ed8\u8ba4\u6587\u4ef6\u4ea4\u4ed8", "\u9ed8\u8ba4\u751f\u6210"), "SKILL default-delivery policy")
    assert "manuscript.docx" in skill, "SKILL Word filename"
    assert "manuscript.pdf" in skill, "SKILL PDF filename"
    require_any(skill, ("\u540c\u4e00\u4efd\u6700\u7ec8\u4e3b\u7a3f", "\u540c\u4e00\u6700\u7ec8\u4e3b\u7a3f", "\u540c\u4e00\u6700\u7ec8\u7248\u672c"), "SKILL version consistency")
    require_any(readme, ("manuscript.docx", "Word"), "README Word artifact")
    require_any(readme, ("manuscript.pdf", "manuscript-preview.pdf", "PDF"), "README PDF artifact")
    require_any(workflows, ("\u9ed8\u8ba4\u4ea4\u4ed8", "\u9ed8\u8ba4\u6587\u4ef6\u4ea4\u4ed8"), "workflow default-delivery policy")
    require_any(workflows, ("manuscript.docx",), "workflow Word filename")
    require_any(workflows, ("manuscript.pdf",), "workflow PDF filename")

    # The canonical editable artifact and a fixed reading artifact must be named
    # explicitly somewhere in the project documentation.
    docs = "\n".join((ROOT / name).read_text(encoding="utf-8") for name in ("SKILL.md", "README.md"))
    require_any(docs, ("manuscript.docx", "working-draft.docx"), "Word filename")
    require_any(docs, ("manuscript.pdf", "manuscript-preview.pdf"), "PDF filename")
    assert (ROOT / "scripts" / "render_pdf.py").is_file(), "PDF render helper"
    print(json.dumps({"passed": 8, "checks": ["default Word and PDF delivery", "artifact naming", "workflow documentation"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
