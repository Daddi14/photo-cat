#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors
# SPDX-License-Identifier: GPL-3.0-only
"""
Create a local virtual environment and install all required libraries.

This file intentionally uses only the Python standard library so it can run
before the project dependencies are installed.
"""

import ctypes
import os
import re
import subprocess
import sys
import venv
import shutil
from datetime import datetime
from pathlib import Path

from .i18n import initialize_language, tr
from .pipeline_display import ActivityBar


MINIMUM_PYTHON_VERSION = (3, 10)
PROJECT_DIR = Path(__file__).resolve().parents[2]
VERSION_FILE = PROJECT_DIR / "VERSION"
VENV_DIR = PROJECT_DIR / ".venv"
VENV_PROJECT_MARKER_FILE = VENV_DIR / ".photo_cat_project_dir"
PYPROJECT_FILE = PROJECT_DIR / "pyproject.toml"
LOG_DIR = PROJECT_DIR / "logs"
INSTALL_LOG_FILE = LOG_DIR / "install.log"

try:
    PROGRAM_VERSION = VERSION_FILE.read_text(encoding="utf-8", errors="replace").strip() or "unknown"
except Exception:
    PROGRAM_VERSION = "unknown"


class Style:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    CYAN = "\033[36m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    MAGENTA = "\033[35m"
    GRAY = "\033[90m"


def enable_windows_ansi() -> None:
    if (os.name != "nt"):
        return

    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()

        if (kernel32.GetConsoleMode(handle, ctypes.byref(mode))):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass  # ANSI colours are cosmetic; plain output still works


def supports_color() -> bool:
    if (os.environ.get("NO_COLOR")):
        return False

    return sys.stdout.isatty()


USE_COLOR = supports_color()


def color(text: str, style: str) -> str:
    if (not USE_COLOR):
        return text

    return f"{style}{text}{Style.RESET}"


RULE_WIDTH = 72
INFO_LABEL_WIDTH = 20


def write_rule(style: str = Style.CYAN, char: str = "-") -> None:
    print(color(char * RULE_WIDTH, style))


def write_title_rule(style: str = Style.CYAN) -> None:
    print(color("=" * RULE_WIDTH, style))


def write_info_line(label: str, value: object) -> None:
    print(f"  {tr(label):<{INFO_LABEL_WIDTH}}: {value}")


def write_note(message: str) -> None:
    print(color(f"  {tr(message)}", Style.DIM))


def write_header(title: str) -> None:
    write_title_rule(Style.CYAN)
    print(color(tr(title), Style.BOLD + Style.CYAN))
    write_title_rule(Style.CYAN)
    print()
    write_info_line("Version", PROGRAM_VERSION)
    write_info_line("Project folder", PROJECT_DIR)
    write_info_line("Virtual environment", VENV_DIR)
    write_info_line("Installation log", INSTALL_LOG_FILE)
    print()


def write_step(index: int, total: int, message: str) -> None:
    print()
    print(color(f"{tr('Step')} {index} {tr('of')} {total} - {tr(message)}", Style.CYAN))
    write_rule(Style.GRAY)


def write_ok(message: str) -> None:
    print(color(f"[ OK ] {tr(message)}", Style.GREEN))


def write_warn(message: str) -> None:
    print(color(f"[{tr('WARN')}] {tr(message)}", Style.YELLOW))


def write_error(message: str) -> None:
    print(color(f"[{tr('ERROR')}] {tr(message)}", Style.RED))


def write_progress_suffix(suffix: str) -> None:
    if (not suffix):
        return

    # Keep counters such as "3/3" and "7/7" in the default console color,
    # but render the processed package/task name in grey for consistency with
    # the pipeline progress bars.
    match = re.match(r"^(?:(?P<spinner>[-\\|/])\s+)?(?P<count>\d+/\d+)(?P<rest>\s+\[.*\])$", suffix)
    if (match):
        spinner = match.group("spinner")
        count = match.group("count")
        rest = match.group("rest")

        if (spinner):
            sys.stdout.write(color(f"  {spinner}", Style.GRAY))
            sys.stdout.write(f"  {count}")
        else:
            sys.stdout.write(f"  {count}")

        sys.stdout.write(color(rest, Style.GRAY))
        return

    sys.stdout.write(color(f"  {suffix}", Style.GRAY))


def progress_bar(percent: int, detail: str = "", spinner: str = "", complete: bool = False, width: int = 34) -> None:
    percent = max(0, min(int(percent), 100))

    terminal_width = shutil.get_terminal_size((88, 20)).columns
    max_width = max(42, min(terminal_width - 1, 96))

    prefix = "    "
    percent_text = f"{percent:3d}%"

    suffix_parts = []
    if (spinner):
        suffix_parts.append(str(spinner))
    if (detail):
        suffix_parts.append(str(detail))
    suffix = "  ".join(suffix_parts)

    min_bar_width = 10
    max_bar_width = min(width, 34)
    reserved = len(prefix) + len(percent_text) + 4

    max_suffix_len = max(0, max_width - reserved - min_bar_width - 2)
    if (len(suffix) > max_suffix_len):
        suffix = suffix[:max(0, max_suffix_len - 1)] + "." if (max_suffix_len > 1) else ""

    bar_width = max_width - reserved - len(suffix)
    if (suffix):
        bar_width -= 2
    bar_width = max(min_bar_width, min(max_bar_width, bar_width))

    filled = int(round(bar_width * (percent / 100.0)))
    empty = bar_width - filled

    filled_part = "=" * filled
    empty_part = "-" * empty

    # Clear the current console line before rewriting it. The line is also
    # kept short enough to avoid wrapping when the user resizes the window.
    if (USE_COLOR):
        sys.stdout.write("\r\033[2K")
    else:
        sys.stdout.write("\r" + (" " * max_width) + "\r")

    sys.stdout.write(prefix)
    if (filled_part):
        sys.stdout.write(color(filled_part, Style.MAGENTA))
    if (empty_part):
        sys.stdout.write(color(empty_part, Style.GRAY))
    sys.stdout.write("  ")
    sys.stdout.write(color(percent_text, Style.GREEN))
    if (suffix):
        write_progress_suffix(suffix)
    sys.stdout.flush()

    if (complete):
        sys.stdout.write("\n")
        sys.stdout.flush()


def venv_python_path() -> Path:
    if (os.name == "nt"):
        return (VENV_DIR / "Scripts" / "python.exe")

    return (VENV_DIR / "bin" / "python")


def normalized_path_text(path: Path) -> str:
    try:
        text = str(path.resolve())
    except Exception:
        text = str(path.absolute())

    text = text.replace("\\", "/").rstrip("/")

    if (os.name == "nt"):
        text = text.casefold()

    return text


def normalized_reference_text(text: str) -> str:
    normalized = str(text).strip().strip("'\"").replace("\\", "/").rstrip("/")

    if (os.name == "nt"):
        normalized = normalized.casefold()

    return normalized


def read_stored_project_dir() -> str:
    if (not VENV_PROJECT_MARKER_FILE.is_file()):
        return ""

    try:
        return VENV_PROJECT_MARKER_FILE.read_text(encoding="utf-8", errors="replace").strip()
    except Exception:
        return ""


def write_stored_project_dir() -> None:
    VENV_PROJECT_MARKER_FILE.write_text(str(PROJECT_DIR.resolve()) + "\n", encoding="utf-8")


def extract_venv_path_references(text: str) -> list[str]:
    references: list[str] = []
    quoted_patterns = [
        r"['\"]([A-Za-z]:[\\/][^\r\n'\"]*?\.venv)['\"]",
        r"['\"](/[^\r\n'\"]*?\.venv)['\"]",
    ]
    unquoted_patterns = [
        r"[A-Za-z]:[\\/][^\s\r\n'\"]*?\.venv",
        r"/[^\s\r\n'\"]*?\.venv",
    ]

    for pattern in quoted_patterns:
        for match in re.finditer(pattern, text):
            reference = match.group(1).strip()
            if ((reference) and (reference not in references)):
                references.append(reference)

    unquoted_text = re.sub(r"(['\"]).*?\1", " ", text)

    for pattern in unquoted_patterns:
        for match in re.finditer(pattern, unquoted_text):
            reference = match.group(0).strip()
            if ((reference) and (reference not in references)):
                references.append(reference)

    return references


def find_different_embedded_venv_path() -> str:
    candidate_files = [
        VENV_DIR / "pyvenv.cfg",
        VENV_DIR / "bin" / "activate",
        VENV_DIR / "bin" / "activate.csh",
        VENV_DIR / "bin" / "activate.fish",
        VENV_DIR / "bin" / "pip",
        VENV_DIR / "bin" / "pip3",
        VENV_DIR / "Scripts" / "activate",
        VENV_DIR / "Scripts" / "activate.bat",
        VENV_DIR / "Scripts" / "Activate.ps1",
        VENV_DIR / "Scripts" / "pip-script.py",
    ]

    current_venv = normalized_path_text(VENV_DIR)

    for candidate_file in candidate_files:
        if (not candidate_file.is_file()):
            continue

        try:
            file_text = candidate_file.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue

        for reference in extract_venv_path_references(file_text):
            if (normalized_reference_text(reference) != current_venv):
                return reference

    return ""


def venv_python_health_failure() -> str:
    python_exe = venv_python_path()
    if (not python_exe.is_file()):
        return "the virtual environment Python executable is missing"

    try:
        process = subprocess.run(
            [str(python_exe), "-c", "import sys; print(sys.executable)"],
            cwd=PROJECT_DIR,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=15,
        )
    except Exception as exc:
        append_log("Virtual environment Python health check failed before it could run.")
        append_log(f"Details: {exc}")
        append_log("")
        return "the virtual environment Python executable could not be started"

    if (process.stdout):
        append_log("Virtual environment Python health check output:")
        append_log(process.stdout.rstrip())

    append_log(f"Virtual environment Python health check exit code: {process.returncode}")
    append_log("")

    if (process.returncode != 0):
        return "the virtual environment Python executable is broken or points to a removed Python installation"

    return ""


def virtual_environment_rebuild_reason() -> str:
    if (not VENV_DIR.exists()):
        return ""

    if (not VENV_DIR.is_dir()):
        return f"{VENV_DIR} exists but is not a folder"

    stored_project_dir = read_stored_project_dir()
    if (stored_project_dir):
        if (normalized_reference_text(stored_project_dir) != normalized_path_text(PROJECT_DIR)):
            return f"PHOTO-CAT was moved from {stored_project_dir} to {PROJECT_DIR}"
    else:
        embedded_venv_path = find_different_embedded_venv_path()
        if (embedded_venv_path):
            return f"the existing virtual environment still points to {embedded_venv_path}"

    python_health_failure = venv_python_health_failure()
    if (python_health_failure):
        return python_health_failure

    return ""


def rebuild_virtual_environment(reason: str) -> bool:
    write_warn("The existing .venv needs to be rebuilt.")
    print(f"  {tr('Reason:')} {tr(reason)}")
    write_note("PHOTO-CAT will recreate .venv now. Dependencies may be downloaded again.")
    append_log(f"Rebuilding virtual environment: {reason}")

    try:
        with ActivityBar("removing the old virtual environment"):
            shutil.rmtree(VENV_DIR)
    except Exception as exc:
        write_error("Could not remove the old .venv folder.")
        print(f"{tr('Details:')} {tr(exc)}")
        append_log(f"ERROR: could not remove old .venv: {exc}")
        return False

    write_ok("Old virtual environment removed.")
    return True


def reset_log_file() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    with INSTALL_LOG_FILE.open("w", encoding="utf-8", errors="replace") as log_file:
        log_file.write("PHOTO-CAT dependency setup log\n")
        log_file.write(f"Started: {datetime.now().isoformat(timespec='seconds')}\n")
        log_file.write(f"Version: {PROGRAM_VERSION}\n")
        log_file.write(f"Project folder: {PROJECT_DIR}\n")
        log_file.write(f"Virtual environment: {VENV_DIR}\n")
        log_file.write("\n")


def append_log(message: str) -> None:
    with INSTALL_LOG_FILE.open("a", encoding="utf-8", errors="replace") as log_file:
        log_file.write(message)
        if (not message.endswith("\n")):
            log_file.write("\n")


def tail_log(max_lines: int = 40) -> list[str]:
    if (not INSTALL_LOG_FILE.is_file()):
        return []

    lines = INSTALL_LOG_FILE.read_text(encoding="utf-8", errors="replace").splitlines()
    return lines[-max_lines:]


def run_logged(command: list[str], description: str) -> bool:
    append_log("=" * 80)
    append_log(description)
    append_log("> " + " ".join(str(part) for part in command))
    append_log("=" * 80)

    with INSTALL_LOG_FILE.open("a", encoding="utf-8", errors="replace") as log_file:
        process = subprocess.run(
            command,
            cwd=PROJECT_DIR,
            stdout=log_file,
            stderr=subprocess.STDOUT,
            text=True,
        )

    append_log("")
    append_log(f"Exit code: {process.returncode}")
    append_log("")

    return (process.returncode == 0)


def run_logged_with_progress(
    command: list[str],
    description: str,
    detail: str,
    completed_items: int,
    total_items: int,
    complete: bool = False,
) -> bool:
    """Run opaque subprocess work indeterminately, then record real item progress."""
    append_log("=" * 80)
    append_log(description)
    append_log("> " + " ".join(str(part) for part in command))
    append_log("=" * 80)

    with INSTALL_LOG_FILE.open("a", encoding="utf-8", errors="replace") as log_file:
        with ActivityBar(detail):
            process = subprocess.run(
                command,
                cwd=PROJECT_DIR,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                text=True,
            )
        exit_code = process.returncode

    append_log("")
    append_log(f"Exit code: {exit_code}")
    append_log("")

    if (exit_code == 0):
        total_items = max(1, int(total_items))
        completed_items = max(0, min(int(completed_items), total_items))
        percent = int(round((completed_items / total_items) * 100.0))
        progress_bar(percent, f"{completed_items}/{total_items} [{detail}]", complete=complete)
        return True

    return False


class ProgressEnvBuilder(venv.EnvBuilder):
    """Expose the real phases performed by Python's otherwise opaque venv builder."""

    PHASE_COUNT = 6

    def __init__(self) -> None:
        super().__init__(with_pip=True)
        self.phase_index = 0

    def _run_phase(self, label: str, operation, *args):
        phase_number = self.phase_index + 1
        detail = f"{phase_number}/{self.PHASE_COUNT} [{tr(label)}]"
        with ActivityBar(detail):
            result = operation(*args)
        self.phase_index = phase_number
        return result

    def ensure_directories(self, env_dir):
        return self._run_phase("creating environment folders", super().ensure_directories, env_dir)

    def create_configuration(self, context) -> None:
        self._run_phase("writing pyvenv.cfg", super().create_configuration, context)

    def setup_python(self, context) -> None:
        self._run_phase("installing the Python executable", super().setup_python, context)

    def _setup_pip(self, context) -> None:
        self._run_phase("bootstrapping pip", super()._setup_pip, context)

    def setup_scripts(self, context) -> None:
        self._run_phase("installing activation scripts", super().setup_scripts, context)

    def post_setup(self, context) -> None:
        self._run_phase("finalizing the virtual environment", super().post_setup, context)


def create_virtual_environment() -> None:
    """Create the local environment while reporting each completed venv phase."""
    ProgressEnvBuilder().create(VENV_DIR)

def print_failure_details() -> None:
    write_error("Dependency installation failed.")
    print(f"{tr('Detailed log:')} {INSTALL_LOG_FILE}")

    log_tail = tail_log()
    if (log_tail):
        print()
        print(color(tr("Last log lines:"), Style.YELLOW))
        print("-" * 64)
        for line in log_tail:
            print(line)
        print("-" * 64)




def parse_quoted_string(value: str) -> str:
    value = value.strip()
    if ((len(value) >= 2) and (value[0] == value[-1]) and (value[0] in {"'", '"'})):
        return value[1:-1]
    return value


def strip_inline_comment(value: str) -> str:
    in_quote = ""
    escaped = False

    for index, char in enumerate(value):
        if (escaped):
            escaped = False
            continue

        if (char == "\\"):
            escaped = True
            continue

        if (char in {"'", '"'}):
            if (not in_quote):
                in_quote = char
            elif (in_quote == char):
                in_quote = ""
            continue

        if ((char == "#") and (not in_quote)):
            return value[:index].rstrip()

    return value.strip()


def parse_inline_poetry_table(value: str) -> dict[str, str]:
    value = value.strip()
    if ((not value.startswith("{")) or (not value.endswith("}"))):
        return {}

    body = value[1:-1].strip()
    result: dict[str, str] = {}
    parts: list[str] = []
    current = []
    depth = 0
    in_quote = ""
    escaped = False

    for char in body:
        if (escaped):
            current.append(char)
            escaped = False
            continue

        if (char == "\\"):
            current.append(char)
            escaped = True
            continue

        if (char in {"'", '"'}):
            current.append(char)
            if (not in_quote):
                in_quote = char
            elif (in_quote == char):
                in_quote = ""
            continue

        if ((char == "[") and (not in_quote)):
            depth += 1
        elif ((char == "]") and (not in_quote)):
            depth = max(0, depth - 1)

        if ((char == ",") and (depth == 0) and (not in_quote)):
            parts.append("".join(current).strip())
            current = []
            continue

        current.append(char)

    if (current):
        parts.append("".join(current).strip())

    for part in parts:
        if ("=" not in part):
            continue

        key, raw_value = part.split("=", 1)
        result[key.strip()] = raw_value.strip()

    return result


def parse_extras(value: str) -> list[str]:
    value = value.strip()
    if ((not value.startswith("[")) or (not value.endswith("]"))):
        return []

    extras = []
    for raw_extra in value[1:-1].split(","):
        extra = parse_quoted_string(raw_extra.strip())
        if (extra):
            extras.append(extra)

    return extras


def python_constraint_to_marker(constraint: str) -> str:
    """Turn a Poetry ``python = ">=3.11"`` constraint into a pip environment marker."""
    clauses = []
    for clause in constraint.split(","):
        match = re.fullmatch(r"(>=|<=|==|!=|<|>)\s*(3\.\d+)", clause.strip())
        if (match is None):
            raise ValueError(f"Unsupported python constraint in pyproject.toml: {constraint!r}")
        clauses.append(f'python_version {match[1]} "{match[2]}"')

    return "; " + " and ".join(clauses)


def poetry_dependency_to_requirement(name: str, value: str) -> str:
    value = strip_inline_comment(value)
    package_name = name.strip().strip('"').strip("'")
    marker = ""

    if (not package_name):
        return ""

    if (package_name.lower() == "python"):
        return ""

    if (value.startswith("{")):
        table = parse_inline_poetry_table(value)
        if (parse_quoted_string(table.get("optional", "false")).lower() == "true"):
            return ""

        version = parse_quoted_string(table.get("version", "*")).strip()
        extras = parse_extras(table.get("extras", "[]"))
        if (extras):
            package_name = f"{package_name}[{','.join(extras)}]"
        if ("python" in table):
            marker = python_constraint_to_marker(parse_quoted_string(table["python"]))
    else:
        version = parse_quoted_string(value).strip()

    if ((not version) or (version == "*")):
        return f"{package_name}{marker}"

    if (version.startswith("@")):
        return f"{package_name} {version}"

    if (version.startswith("^")):
        # Keep caret requirements readable in logs, but do not attempt to
        # implement Poetry's full resolver here. PHOTO-CAT release metadata
        # currently uses pip-compatible specifiers.
        raise ValueError(
            f"Dependency {name!r} uses Poetry caret syntax ({version}). "
            "Use a pip-compatible specifier for the release launcher."
        )

    if (version.startswith("~") and (not version.startswith("~="))):
        raise ValueError(
            f"Dependency {name!r} uses Poetry tilde syntax ({version}). "
            "Use a pip-compatible specifier for the release launcher."
        )

    return f"{package_name}{version}{marker}"


def read_project_dependencies() -> list[str]:
    dependencies: list[str] = []
    in_dependencies = False

    for raw_line in PYPROJECT_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()

        if ((not line) or line.startswith("#")):
            continue

        if (line.startswith("[") and line.endswith("]")):
            in_dependencies = (line == "[tool.poetry.dependencies]")
            continue

        if (not in_dependencies):
            continue

        if ("=" not in line):
            continue

        name, raw_value = line.split("=", 1)
        requirement = poetry_dependency_to_requirement(name, raw_value)
        if (requirement):
            dependencies.append(requirement)

    return dependencies


def display_requirement_name(requirement: str) -> str:
    cleaned = requirement.split(";", 1)[0].strip()
    cleaned = re.split(r"[<>=!~]", cleaned, maxsplit=1)[0].strip()
    return (cleaned or requirement)


def project_package_is_ready(python_exe: Path) -> bool:
    helper_code = r"""
import importlib.metadata
import subprocess
import sys

expected_version = sys.argv[1]

try:
    installed_version = importlib.metadata.version("photo-cat")
except importlib.metadata.PackageNotFoundError:
    print("PHOTO-CAT package is not installed in the local environment.")
    raise SystemExit(1)

if installed_version != expected_version:
    print(f"PHOTO-CAT package version mismatch: installed {installed_version}, expected {expected_version}.")
    raise SystemExit(1)

check = subprocess.run(
    [sys.executable, "-m", "pip", "check"],
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)

if check.stdout:
    print(check.stdout.rstrip())

raise SystemExit(check.returncode)
"""

    append_log("=" * 80)
    append_log("Checking installed PHOTO-CAT package")
    append_log("=" * 80)

    process = subprocess.run(
        [str(python_exe), "-c", helper_code, PROGRAM_VERSION],
        cwd=PROJECT_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    if (process.stdout):
        append_log(process.stdout.rstrip())

    append_log(f"Exit code: {process.returncode}")
    append_log("")

    return (process.returncode == 0)


def install_project_dependencies(python_exe: Path, dependencies: list[str]) -> bool:
    total = max(1, len(dependencies) + 1)

    for index, requirement in enumerate(dependencies, start=1):
        package_name = display_requirement_name(requirement)

        if (not run_logged_with_progress(
            [
                str(python_exe),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--upgrade",
                requirement,
            ],
            f"Installing dependency: {requirement}",
            f"downloading/installing {package_name}",
            index,
            total,
            complete=False,
        )):
            print_failure_details()
            return False

    return True


def install_project_package(python_exe: Path, package_index: int, total: int) -> bool:
    return run_logged_with_progress(
        [
            str(python_exe),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--upgrade",
            "--no-deps",
            ".",
        ],
        "Installing PHOTO-CAT package",
        "building/installing photo-cat",
        package_index,
        total,
        complete=True,
    )


def main() -> int:
    initialize_language(PROJECT_DIR / "config.yaml")
    enable_windows_ansi()
    reset_log_file()

    if (sys.version_info < MINIMUM_PYTHON_VERSION):
        current_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        required_version = f"{MINIMUM_PYTHON_VERSION[0]}.{MINIMUM_PYTHON_VERSION[1]}"
        write_error(f"Python {required_version} or newer is required. You are using Python {current_version}.")
        print(tr("Install Python from https://www.python.org/downloads/ and run this again."))
        return 1

    if (not PYPROJECT_FILE.is_file()):
        write_error(f"pyproject.toml was not found here: {PYPROJECT_FILE}")
        return 1

    write_header("PHOTO-CAT - dependency setup")

    write_step(1, 3, "Prepare local environment")

    rebuild_reason = virtual_environment_rebuild_reason()
    if (rebuild_reason):
        sys.stdout.write("\n")
        sys.stdout.flush()
        if (not rebuild_virtual_environment(rebuild_reason)):
            return 1

    if (not VENV_DIR.exists()):
        try:
            create_virtual_environment()
        except Exception as exc:
            write_error("Could not create the virtual environment.")
            print(tr("On Linux, you may need to install the python3-venv package first."))
            print(f"{tr('Details:')} {tr(exc)}")
            append_log(f"ERROR: could not create virtual environment: {exc}")
            return 1

        write_ok("Virtual environment created.")
    else:
        write_ok("Virtual environment already exists. Reusing it.")

    python_exe = venv_python_path()
    if (not python_exe.is_file()):
        write_error(f"Could not find the virtual environment Python here: {python_exe}")
        print(tr("Delete the .venv folder and run the installer again."))
        return 1

    try:
        write_stored_project_dir()
    except Exception as exc:
        write_warn(f"Could not save the .venv path marker: {exc}")
        append_log(f"WARNING: could not save .venv path marker: {exc}")

    write_step(2, 3, "Verify installation tools")
    tools = ["pip", "setuptools", "wheel"]
    for index, tool_name in enumerate(tools, start=1):
        if (not run_logged_with_progress(
            [
                str(python_exe),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--upgrade",
                tool_name,
            ],
            f"Upgrading {tool_name}",
            f"downloading/upgrading {tool_name}",
            index,
            len(tools),
            complete=(index == len(tools)),
        )):
            print_failure_details()
            return 1

    write_ok("Installation tools are ready.")

    try:
        project_dependencies = read_project_dependencies()
    except Exception as exc:
        write_error("Could not read dependencies from pyproject.toml.")
        print(f"{tr('Details:')} {tr(exc)}")
        append_log(f"ERROR: could not read project dependencies: {exc}")
        return 1

    write_step(3, 3, "Verify PHOTO-CAT package")
    with ActivityBar("checking photo-cat and dependency consistency"):
        package_ready = project_package_is_ready(python_exe)
    if (package_ready):
        write_note("PHOTO-CAT and its dependencies are already available.")
        write_ok("PHOTO-CAT package is ready.")
    else:
        write_note("Installing PHOTO-CAT and dependencies from pyproject.toml.")

        if (not install_project_dependencies(python_exe, project_dependencies)):
            return 1

        total_items = max(1, len(project_dependencies) + 1)
        if (not install_project_package(python_exe, total_items, total_items)):
            print_failure_details()
            return 1

        write_ok("PHOTO-CAT package installed successfully.")

    print()
    write_title_rule(Style.GREEN)
    print(color(tr("PHOTO-CAT setup is complete."), Style.BOLD + Style.GREEN))
    print(color(tr("The local environment is ready to use."), Style.GREEN))
    write_title_rule(Style.GREEN)
    print()
    write_info_line("Detailed install log", INSTALL_LOG_FILE)
    print()
    return 0


if (__name__ == "__main__"):
    raise SystemExit(main())
