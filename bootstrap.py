"""Подготовка пользовательского окружения при запуске калькулятора."""
import errno
import hashlib
from importlib.metadata import version
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import sys
import time
from contextlib import contextmanager


ROOT = Path(__file__).resolve().parent
REQUIREMENTS = ROOT / "requirements.txt"


def environment_dir():
    override = os.environ.get("STASIK_DATA_DIR")
    if override:
        data = Path(override)
    elif os.name == "nt":
        data = Path(os.environ["LOCALAPPDATA"]) / "StasikDestroyer"
    else:
        data = Path.home() / "Library" / "Application Support" / "StasikDestroyer"
    identity = "|".join((sys.implementation.cache_tag, platform.machine(),
                         os.path.normcase(str(Path(sys.executable).resolve()))))
    key = hashlib.sha256(identity.encode() + REQUIREMENTS.read_bytes()).hexdigest()[:12]
    return data / "venvs" / key


def probe():
    """Проверяем также нативные модули, используемые для формул и рисунков."""
    try:
        for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
            if line and line[0].isalnum() and "==" in line:
                package, expected = line.split()[0].split("==")
                if version(package) != expected:
                    raise RuntimeError(f"Для {package} требуется версия {expected}.")
        from charset_normalizer import from_bytes
        from PIL import Image
        from docx import Document
        from lxml import etree
        from pypdf import PdfReader
        from reportlab.pdfgen.canvas import Canvas
        from resvg_py import svg_to_bytes
        from io import BytesIO

        Document()
        etree.XSLT(etree.parse(str(ROOT / "ssc_mathml_to_omml.xsl")))
        png = svg_to_bytes(svg_string='<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"><rect width="2" height="2"/></svg>')
        with Image.open(BytesIO(png)) as diagram:
            diagram.load()
        buffer = BytesIO()
        canvas = Canvas(buffer)
        canvas.drawString(10, 10, "PDF")
        canvas.save()
        buffer.seek(0)
        if len(PdfReader(buffer).pages) != 1 or from_bytes(b"PDF").best() is None:
            raise RuntimeError("Не удалось открыть пробный лист схемы.")
        return 0
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1


def is_ready(python):
    if not python.is_file():
        return False
    try:
        result = subprocess.run([str(python), "-I", "-B", __file__, "--probe"],
                                capture_output=True, timeout=40)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


@contextmanager
def installation_lock(path):
    """При двух запусках одновременно только один процесс меняет окружение."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            if not lock.tell():
                lock.write(b"0")
                lock.flush()
            lock.seek(0)
            while True:
                try:
                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno != errno.EACCES:
                        raise
                    time.sleep(0.3)
        else:
            import fcntl
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        yield  # Закрытие файла освобождает блокировку и после ошибки установки.


def consent():
    print("Для расчётов, выгрузки Word и печати схем нужны библиотеки из офлайн-комплекта калькулятора.")
    try:
        answer = input("Установить недостающие компоненты из папки dependencies? [д/н] ").strip().casefold()
    except EOFError:
        return False
    return answer in {"д", "да", "y", "yes"}


def install_wheels(python):
    wheels = ROOT / "dependencies" / "wheels"
    requirements = REQUIREMENTS
    if not wheels.is_dir():
        raise RuntimeError("Папка dependencies/wheels отсутствует. Распакуй ZIP целиком.")
    with tempfile.TemporaryDirectory(prefix="ssc-pip-") as tmp:
        if os.name == "nt":
            # pip converts wheel paths to URLs. Long UNC paths from a shared drive
            # can then exceed Windows' limit, so install from a short local path.
            local = Path(tmp)
            source = str(wheels)
            if not source.startswith('\\\\?\\'):
                source = '\\\\?\\UNC\\' + source[2:] if source.startswith('\\\\') else '\\\\?\\' + source
            shutil.copytree(source, local / "wheels")
            requirements = local / "requirements.txt"
            requirements.write_bytes(REQUIREMENTS.read_bytes())
            wheels = local / "wheels"
        pip_env = dict(os.environ, PIP_CONFIG_FILE=os.devnull)
        subprocess.run([str(python), "-I", "-X", "utf8", "-m", "pip", "--isolated", "--disable-pip-version-check",
                        "--no-cache-dir", "install", "--no-index", "--find-links", str(wheels),
                        "--only-binary=:all:", "--require-hashes", "--force-reinstall",
                        "-r", str(requirements)], check=True, env=pip_env)


def main(args):
    os.environ["PYTHONUTF8"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.environ.pop("PYTHONHOME", None)
    os.environ.pop("PYTHONPATH", None)
    if args == ["--probe"]:
        return probe()
    approved = args[:1] == ["--install"]
    if approved:
        args = args[1:]
    has_catalog = any((ROOT / name).is_file() for name in ("Варианты.json", "Варианты.example.json"))
    cad = ROOT / "assets" / "schematics" / "cad"
    schematic_files = [cad / f"{unit}{suffix}" for unit in ("ag", "ok")
                       for suffix in ("-frame.pdf", ".kicad_pro", ".kicad_sch.in", ".kicad_sym.in", ".sym-lib-table")]
    schematic_files.extend(cad / name for name in (
        "ag1-frame.pdf", "ag1.kicad_sch.in", "ok_bjt_rc-frame.pdf", "ok_bjt_rc.kicad_sch.in",
        "ag3-frame.pdf", "ag3.kicad_sch.in", "ok_bjt-frame.pdf",
        "ok_bjt.kicad_sch.in", "ok_bjt.kicad_sym.in"))
    missing_file = not all((ROOT / name).is_file() for name in (
        "coursecalc.py", "chapters.py", "ag.py", "ag_report.py", "ssc.py", "bkf.py", "figures.py", "word_section.py",
        "ag_collector_base.py", "ag_collector_base_report.py", "ag_collector_base_circuit.py",
        "ag_tank.py", "ag_tank_report.py", "ag_tank_circuit.py", "ok_bjt_report.py",
        "assets/ok_bjt.png", "assets/ok_bjt_stage.png", "assets/ok_bjt_input.png", "assets/ok_bjt_input_r.png",
        "ok_calc.py", "ok_report.py", "assets/ok_fet.png", "assets/ok_phase.png", "assets/ok_stage.png",
        "assets/ok_stage_match2.png", "assets/rpu_structure.png",
        "note_cover.py", "note_text.py", "note_contents.py",
        "schematics.py", "schematic_cad.py", "schematic_parts.py", "parts_passive.py", "parts_wound.py",
        "assets/schematics/fonts/LETIDraftA-Italic.ttf", "assets/schematics/fonts/LETIDraftA-Regular.ttf",
        "assets/schematics/fonts/LICENSE", "assets/schematics/fonts/README.md",
        "assets/schematics/cad/portrait.kicad_wks", "assets/schematics/cad/drawing-fonts.kicad_inc",
        "assets/schematics/cad/NOTICE.txt", "requirements.txt", "ssc_mathml_to_omml.xsl",
        "formatting/spec.json", "labdocx/builder.py", "Калькулятор курсовой.html",
    ))
    if not has_catalog or missing_file or not all(path.is_file() for path in schematic_files):
        raise RuntimeError("Файлы калькулятора распакованы не полностью. Распакуй ZIP целиком и повтори запуск.")
    directory = environment_dir()
    python = directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not is_ready(python):
        if is_ready(Path(sys.executable)):
            python = Path(sys.executable)
        else:
            if not approved and not consent():
                print("Установка отменена. Для продолжения снова открой запускалку.")
                return 0
            print("Подготавливаю библиотеки калькулятора…", flush=True)
            with installation_lock(directory.with_suffix(".lock")):
                if not is_ready(python):
                    subprocess.run([sys.executable, "-I", "-X", "utf8", "-m", "venv", str(directory)], check=True)
                    install_wheels(python)
                    subprocess.run([str(python), "-I", "-B", __file__, "--probe"], check=True)
    command = [str(python), str(ROOT / "coursecalc.py"), *(args or ["serve"])]
    if os.name == "nt":
        return subprocess.call(command)
    os.execv(str(python), command)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        print(f"Калькулятор не запустился. {error}", file=sys.stderr)
        print("Проверь, что архив распакован целиком и на диске есть свободное место. Затем открой запускалку ещё раз.", file=sys.stderr)
        sys.exit(1)
