"""Check the TLA+ models of our design, and that each protection in them is needed."""

import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import partial
from pathlib import Path

log = logging.getLogger(__name__)

ROOT = Path(__file__).parents[4]
MODELS = ROOT / "docs/design-models"
CHECKER = ROOT / ".tools/tla2tools.jar"
CHECKER_URL = "https://github.com/tlaplus/tlaplus/releases/download/v1.8.0/tla2tools.jar"
CHECKER_SHA256 = "31fe0a81bb10c68f42b1a3fbfb9b3134122e866bfe6191869291b4d41a55191c"

AT_ONCE = 3
TIME_LIMIT = 600  # seconds for one check, which normally takes under 30

# A protection in a .cfg file, with the rule that must break without it.
PROTECTION = re.compile(r"^ *(\w+) = TRUE +\\\* without it: (\w+)$", re.MULTILINE)
BROKEN_RULE = re.compile(r"(?:Invariant|property) (\w+) (?:is|was) violated")
ALL_HOLD = "No error has been found"


class CheckerError(Exception):
    """The TLA+ checker could not be fetched or started."""


@dataclass(frozen=True)
class Check:
    """One run of a model: as designed, or with one protection turned off."""

    model: str
    without: str | None = None
    must_break: str | None = None

    def __str__(self) -> str:
        """Describe the run in a few words."""
        return (
            f"{self.model}, without {self.without}"
            if self.without
            else f"{self.model}, as designed"
        )


def find_checks(models: Path = MODELS) -> Iterator[Check]:
    """List every model as designed, then once without each of its protections."""
    for settings in sorted(models.glob("*.cfg")):
        yield Check(settings.stem)
        for protection, rule in PROTECTION.findall(settings.read_text()):
            yield Check(settings.stem, protection, rule)


def problem_with(check: Check, output: str) -> str | None:
    """Say what is wrong with a finished check, or return None when it went as it should."""
    broken = BROKEN_RULE.search(output)
    if broken is None and ALL_HOLD not in output:
        return "TLC could not finish"
    rule = broken[1] if broken else None
    if rule == check.must_break:
        return None
    if check.must_break is None:
        return f"the design breaks {rule}"
    return f"{check.must_break} should break, but {rule or 'nothing'} did"


def fetch_checker(checker: Path = CHECKER) -> Path:
    """Download TLC the first time, and refuse any file that isn't the version we chose."""
    if not checker.is_file():
        checker.parent.mkdir(exist_ok=True)
        log.info("Downloading TLC, the TLA+ checker (4.5 MB, only this once)")
        unchecked = checker.with_suffix(".unchecked")
        urllib.request.urlretrieve(CHECKER_URL, unchecked)
        unchecked.rename(checker)
    if hashlib.sha256(checker.read_bytes()).hexdigest() != CHECKER_SHA256:
        checker.unlink()
        raise CheckerError("The downloaded TLC isn't the version we chose, so it was deleted")
    return checker


def run(check: Check, java: str, checker: Path) -> str:
    """Run TLC on a copy of the model, and return everything it said."""
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder)
        shutil.copy(MODELS / f"{check.model}.tla", copy)
        settings = (MODELS / f"{check.model}.cfg").read_text()
        if check.without:
            settings = settings.replace(f"{check.without} = TRUE", f"{check.without} = FALSE")
        (copy / f"{check.model}.cfg").write_text(settings)
        workers = max(1, (os.cpu_count() or AT_ONCE) // AT_ONCE)
        command = [java, "-XX:+UseParallelGC", "-cp", str(checker), "tlc2.TLC"]
        # "final" looks at the "always goes" rules once, at the end, which is much faster.
        options = ["-workers", str(workers), "-lncheck", "final", "-noGenerateSpecTE"]
        finished = subprocess.run(  # noqa: S603 (fixed command, and the checker's fingerprint matched)
            [*command, *options, check.model],
            cwd=copy,
            capture_output=True,
            text=True,
            timeout=TIME_LIMIT,
            check=False,
        )
    return finished.stdout + finished.stderr


def main() -> int:
    """Run every check, and show TLC's explanation for any that went wrong."""
    java = shutil.which("java")
    if java is None:
        log.error("The design models need Java 11 or newer. Install it, then try again.")
        return 1
    try:
        checker = fetch_checker()
    except (CheckerError, OSError) as error:
        log.error("The models were not checked. %s", error)  # noqa: TRY400 (a traceback would hide the reason)
        return 1
    checks = list(find_checks())
    with ThreadPoolExecutor(AT_ONCE) as pool:
        outputs = list(pool.map(partial(run, java=java, checker=checker), checks))
    wrong = 0
    for check, output in zip(checks, outputs, strict=True):
        if problem := problem_with(check, output):
            wrong += 1
            log.error("WRONG  %s: %s\n%s", check, problem, output)
        else:
            log.info(
                "ok     %s: %s",
                check,
                f"{check.must_break} breaks" if check.without else "every rule holds",
            )
    log.info("%d of %d checks went as they should", len(checks) - wrong, len(checks))
    return 1 if wrong else 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sys.exit(main())
