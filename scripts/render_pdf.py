"""Render a finalized Word manuscript to PDF with a deterministic, checked handoff.

The helper delegates layout to LibreOffice/OpenOffice in headless mode. It never
silently substitutes a preview image for a PDF. A missing renderer, conversion
failure, or malformed output returns a structured error and a non-zero exit code.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile


WINDOWS_RENDERERS = (
    Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
    Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe"),
    Path(r"C:\Program Files\OpenOffice\program\soffice.exe"),
    Path(r"C:\Program Files (x86)\OpenOffice\program\soffice.exe"),
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fail(message: str, *, code: str = "render_error", details: dict | None = None) -> int:
    payload = {"status": "error", "code": code, "message": message}
    if details:
        payload["details"] = details
    print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
    return 2


def find_renderer(explicit: str | None) -> Path | None:
    candidates: list[str | Path] = []
    if explicit:
        candidates.append(Path(os.path.expandvars(os.path.expanduser(explicit))))
    candidates.extend(("soffice", "libreoffice"))
    candidates.extend(WINDOWS_RENDERERS)
    seen: set[str] = set()
    for candidate in candidates:
        raw = str(candidate)
        if raw in seen:
            continue
        seen.add(raw)
        if isinstance(candidate, Path):
            if candidate.is_file():
                return candidate.resolve()
        else:
            found = shutil.which(candidate)
            if found:
                return Path(found).resolve()
    return None


def validate_docx(path: Path) -> None:
    if path.suffix.lower() != ".docx":
        raise ValueError("输入文件必须是 .docx，当前默认交付从最终 Word 稿生成 PDF")
    try:
        with ZipFile(path) as archive:
            if archive.testzip() is not None or "word/document.xml" not in archive.namelist():
                raise ValueError("Word 文件损坏，缺少 word/document.xml")
    except (BadZipFile, OSError) as exc:
        raise ValueError("无法读取 Word 文件，请先确认文件未损坏") from exc


def convert(input_path: Path, output_path: Path, renderer: Path, timeout: int) -> dict:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".rw-pdf-", dir=output_path.parent) as temp:
        temp_dir = Path(temp)
        command = [
            str(renderer),
            "--headless",
            "--nologo",
            "--nodefault",
            "--nolockcheck",
            "--norestore",
            "--nofirststartwizard",
            "--convert-to",
            "pdf:writer_pdf_Export",
            "--outdir",
            str(temp_dir),
            str(input_path),
        ]
        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            raise RuntimeError("PDF 渲染器路径不可执行") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(f"PDF 转换超过 {timeout} 秒，已终止") from exc
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()[-2000:]
            raise RuntimeError(f"LibreOffice 转换失败，退出码 {result.returncode}。{detail}")
        generated = temp_dir / f"{input_path.stem}.pdf"
        if not generated.is_file():
            files = [p.name for p in temp_dir.iterdir()]
            raise RuntimeError("转换命令已结束，但没有生成 PDF 文件")
        payload = generated.read_bytes()
        if not payload.startswith(b"%PDF-"):
            raise RuntimeError("生成文件不是有效的 PDF（缺少 %PDF- 文件头）")
        # A valid PDF may contain a small amount of trailing whitespace or
        # implementation-specific bytes after the final marker.
        if b"%%EOF" not in payload[-1024:]:
            raise RuntimeError("生成的 PDF 似乎不完整（缺少 %%EOF）")
        shutil.copyfile(generated, output_path)
    return {
        "status": "ok",
        "input": str(input_path),
        "output": str(output_path),
        "renderer": str(renderer),
        "input_sha256": sha256(input_path),
        "output_sha256": sha256(output_path),
        "output_bytes": output_path.stat().st_size,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="从最终 Word 稿生成经检查的 PDF。默认输出到同名 .pdf 文件。"
    )
    parser.add_argument("input", type=Path, help="最终 Word 稿（.docx）")
    parser.add_argument("--output", type=Path, help="PDF 输出路径，默认与输入同名")
    parser.add_argument("--renderer", help="soffice/libreoffice 可执行文件路径，优先级高于自动发现")
    parser.add_argument("--timeout", type=int, default=180, help="转换超时秒数，默认 180")
    parser.add_argument("--force", action="store_true", help="允许覆盖已有 PDF")
    args = parser.parse_args(argv)
    try:
        input_path = args.input.expanduser().resolve()
        if not input_path.is_file():
            return fail(f"找不到输入文件：{input_path}", code="missing_input")
        validate_docx(input_path)
        output_path = (args.output or input_path.with_suffix(".pdf")).expanduser().resolve()
        if output_path == input_path:
            return fail("PDF 输出路径不能覆盖输入 Word 文件", code="same_path")
        if output_path.suffix.lower() != ".pdf":
            return fail("输出路径必须以 .pdf 结尾", code="invalid_output")
        if output_path.exists() and not args.force:
            return fail(f"输出文件已存在：{output_path}。如需覆盖请加 --force", code="output_exists")
        if args.timeout <= 0:
            return fail("--timeout 必须是正整数", code="invalid_timeout")
        renderer = find_renderer(args.renderer or os.environ.get("RW_PDF_RENDERER"))
        if renderer is None:
            return fail(
                "未找到 LibreOffice/OpenOffice 的 soffice。请安装 LibreOffice，或用 --renderer 指定路径。",
                code="renderer_missing",
            )
        result = convert(input_path, output_path, renderer, args.timeout)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, RuntimeError, OSError) as exc:
        return fail(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
