"""Az adatok (Projektek/ mappa) szinkronizálása egy privát GitHub adat-repóval – két gép között.

A Projektek/ mappa maga lesz egy git-repó (a Szoftver-Tervező kódjától független, privát
tárolóval). Egy szinkron lépései:

  1. mentés      – a helyi változások commitja (az üzenetben a gép neve és az időpont)
  2. letöltés    – git fetch; ha a másik gép feltöltött valamit, beolvasztás (merge)
  3. ellenőrzés  – beolvasztás után minden megváltozott .json-nak érvényesnek kell lennie
  4. feltöltés   – git push

Első bekötésnél, ha mindkét gépen vannak már adatok, a két (független) történet
összefésülődik. Ha ugyanazt a fájlt mindkét gépen másképp módosították, ütközés van:
a felület megkérdezi, melyik változat maradjon (resolve), vagy későbbre hagyja (abort).
A nem választott változat sem vész el: a git-történetben megmarad.

Jelszót / felhasználónevet nem kér (a program nem tudna válaszolni): SSH-kulccsal megy
(git@github.com:… cím), különben érthető hibát ad.
"""

from __future__ import annotations

import json
import logging
import os
import socket
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

REMOTE = "origin"


@dataclass
class SyncResult:
    ok: bool
    message: str = ""
    uploaded: bool = False  # ment fel valami
    downloaded: bool = False  # jött le valami (a felületnek újra kell olvasnia az adatokat)
    conflicts: list[str] = field(default_factory=list)  # ütköző fájlok (beolvasztás félbe)
    changes: list[str] = field(default_factory=list)  # mi jött le, emberi nyelven (change_summary)
    sources: list[str] = field(default_factory=list)  # melyik gép(ek)ről jött
    sent: list[str] = field(default_factory=list)  # mi ment fel (a helyi mentés összefoglalója)


def _git(repo: Path, *args: str, timeout: int = 120, input_text: str | None = None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    # Ne várjon jelszóra / igen-nemre a háttérben (lefagyna) – inkább hibával álljon meg.
    # Új gépen a GitHub gépkulcsát első alkalommal elfogadja és megjegyzi (accept-new).
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=accept-new"
    # A git ne lépjen feljebb egy szülő-tárolóba: a fejlesztői adatmappa (Projektek/) a
    # kódtároló mappáján belül van – bekötés előtt különben a KÓD tárolóját látná.
    env["GIT_CEILING_DIRECTORIES"] = str(Path(repo).resolve().parent)
    return subprocess.run(
        # quotePath=false: az ékezetes fájlnevek (pl. „Pénzügyi Napló”) ne kódolva jöjjenek vissza
        ["git", "-c", "core.quotePath=false", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
        check=False,
        input=input_text,
    )


def _out(proc: subprocess.CompletedProcess) -> str:
    return (proc.stderr or proc.stdout or "").strip()


def explain(error: str) -> str:
    """A git hibaüzenetéből érthető magyar tanács (ha felismerhető)."""
    text = error.lower()
    if "permission denied (publickey)" in text or "could not read username" in text \
            or "authentication failed" in text:
        return ("A GitHub nem engedte be a gépet. SSH-kulcs kell, és a cím legyen "
                "git@github.com:felhasznalo/tarolo.git formájú.\n\n" + error)
    if "repository not found" in text:
        return ("A GitHubon nincs ilyen tároló (vagy ez a kulcs nem fér hozzá). Előbb hozd létre "
                "PRIVÁT tárolóként a github.com/new oldalon (README nélkül).\n\n" + error)
    if "could not resolve host" in text or "timed out" in text or "network is unreachable" in text:
        return "Nincs kapcsolat a GitHubbal (hálózat?).\n\n" + error
    return error


# ------------------------------------------------------------------ állapot


def is_initialized(repo: Path) -> bool:
    return (repo / ".git").exists()


def remote_url(repo: Path) -> str:
    if not is_initialized(repo):
        return ""
    proc = _git(repo, "remote", "get-url", REMOTE)
    return proc.stdout.strip() if proc.returncode == 0 else ""


def _merging(repo: Path) -> bool:
    return (repo / ".git" / "MERGE_HEAD").exists()


def in_conflict(repo: Path) -> list[str]:
    """A valóban ütköző fájlok (üres, ha nincs beolvasztás, vagy az ütközésmentes)."""
    if not _merging(repo):
        return []
    proc = _git(repo, "diff", "--name-only", "--diff-filter=U")
    return [f for f in proc.stdout.splitlines() if f]


def _has_commits(repo: Path) -> bool:
    return _git(repo, "rev-parse", "--verify", "-q", "HEAD").returncode == 0


def _remote_ref(branch: str) -> str:
    return f"refs/remotes/{REMOTE}/{branch}"


def _remote_has(repo: Path, branch: str) -> bool:
    return _git(repo, "rev-parse", "--verify", "-q", _remote_ref(branch)).returncode == 0


# ------------------------------------------------------------------ műveletek


GITIGNORE = ".vscode/\n.idea/\n__pycache__/\n"


def _repo_key(url: str) -> str:
    """„felhasználó/tároló” kisbetűvel, bármilyen github-címből (összehasonlításhoz)."""
    import re

    found = re.search(r"github\.com[:/]([^/]+)/([^/]+?)(?:\.git)?/?$", url.strip())
    return f"{found.group(1)}/{found.group(2)}".lower() if found else url.strip().lower()


def is_code_repo(url: str, code_dir: Path | None) -> bool:
    """A cím a program SAJÁT kódtárolójára mutat-e (oda adatot tenni hiba lenne)."""
    if _repo_key(url).endswith("/szoftver-tervezo"):
        return True
    if code_dir is None or not (code_dir / ".git").exists():
        return False
    own = _git(code_dir, "remote", "get-url", REMOTE, timeout=10).stdout.strip()
    return bool(own) and _repo_key(own) == _repo_key(url)


def setup(repo: Path, url: str, branch: str, code_dir: Path | None = None) -> SyncResult:
    """Az adatmappa saját git-repóvá alakítása (ha még nem az) és a távoli cím beállítása."""
    if is_code_repo(url, code_dir):
        return SyncResult(False, "Ez a Szoftver-Tervező KÓDJÁNAK a tárolója – oda nem kerülhetnek "
                                 "az adatok. A külön, PRIVÁT adat-tároló címe kell (pl. "
                                 "git@github.com:felhasznalo/szoftvertervezo-adat.git).")
    try:
        repo.mkdir(parents=True, exist_ok=True)
        if not is_initialized(repo):
            proc = _git(repo, "init", "-b", branch)
            if proc.returncode != 0:
                return SyncResult(False, _out(proc))
        ignore = repo / ".gitignore"
        if not ignore.exists():
            ignore.write_text(GITIGNORE, encoding="utf-8")
        if remote_url(repo):
            proc = _git(repo, "remote", "set-url", REMOTE, url)
        else:
            proc = _git(repo, "remote", "add", REMOTE, url)
        if proc.returncode != 0:
            return SyncResult(False, _out(proc))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return SyncResult(False, str(exc))
    return SyncResult(True)


def _commit_local(repo: Path, label: str = "") -> tuple[bool, str, list[str]]:
    """A helyi változások commitja, emberi nyelvű üzenettel (change_summary):
    „Teszt: új feladat „X” (+1 további) – gép”, alatta a pontokba szedett változások.
    (siker, hibaüzenet, a változások sorai)."""
    from .change_summary import commit_message, summarize

    proc = _git(repo, "add", "-A")
    if proc.returncode != 0:
        return False, _out(proc), []
    if not _git(repo, "status", "--porcelain").stdout.strip():
        return True, "", []
    head = "HEAD" if _has_commits(repo) else None
    try:
        lines = summarize(repo, head, None)
    except Exception:  # noqa: BLE001 – az összefoglaló hibája ne akassza meg a mentést
        lines = []
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")  # helyi idő kell, nem UTC
    message = commit_message(lines, socket.gethostname(), stamp) if lines else \
        f"{label or 'Adatok mentése'} – {socket.gethostname()} – {stamp}"
    proc = _git(repo, "commit", "-F", "-", input_text=message)
    if proc.returncode != 0:
        return False, _out(proc), []
    return True, "", lines


def _is_json(text: str | None) -> bool:
    try:
        json.loads(text or "")
    except ValueError:
        return False
    return True


def _invalid_json(repo: Path, files: list[str]) -> list[str]:
    """A beolvasztás után érvénytelenné vált adat-.json-ok. Kimarad: ami rejtett mappában van
    (pl. .vscode – megjegyzéseket is enged), és ami már előtte (a helyi változatban) sem volt
    szigorú JSON – így csak a beolvasztás által elrontott adatfájl számít hibának."""
    bad = []
    for name in files:
        path = repo / name
        if path.suffix.lower() != ".json" or not path.is_file():
            continue
        if any(part.startswith(".") for part in Path(name).parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if _is_json(text):
            continue
        before = _git(repo, "show", f"HEAD:{name}")
        if before.returncode != 0 or _is_json(before.stdout):
            bad.append(name)  # új fájl, vagy előtte érvényes volt: a beolvasztás rontotta el
    return bad


def sync(repo: Path, branch: str) -> SyncResult:
    """Mentés → letöltés és beolvasztás → ellenőrzés → feltöltés. Ütközésnél megáll
    (result.conflicts), és a beolvasztás félbe marad: resolve() vagy abort() folytatja."""
    try:
        if in_conflict(repo):
            return SyncResult(False, conflicts=in_conflict(repo))
        if _merging(repo):
            # Ütközés nélkül félbemaradt beolvasztás (pl. a program közben bezárult): elölről
            _git(repo, "merge", "--abort")
        ok, err, sent = _commit_local(repo, "Adatok mentése")
        if not ok:
            return SyncResult(False, err)
        before = _head(repo)

        fetch = _git(repo, "fetch", "--prune", REMOTE)
        if fetch.returncode != 0:
            return SyncResult(False, explain(_out(fetch)))

        downloaded = False
        if _remote_has(repo, branch):
            if not _has_commits(repo):
                # Ezen a gépen még nincs semmi: egyszerűen átvesszük a GitHubos állapotot
                proc = _git(repo, "checkout", "-B", branch, _remote_ref(branch))
                if proc.returncode != 0:
                    return SyncResult(False, _out(proc))
                result = SyncResult(True, downloaded=True)
                _describe_download(repo, None, result)
                return result
            incoming = _git(repo, "rev-list", "--count", f"HEAD..{_remote_ref(branch)}").stdout.strip()
            if incoming and incoming != "0":
                result = _merge(repo, branch)
                if not result.ok:
                    return result
                downloaded = True

        uploaded = False
        if _has_commits(repo):
            ahead = (_git(repo, "rev-list", "--count", f"{_remote_ref(branch)}..HEAD").stdout.strip()
                     if _remote_has(repo, branch) else "1")
            if ahead and ahead != "0":
                push = _git(repo, "push", "-u", REMOTE, f"HEAD:refs/heads/{branch}")
                if push.returncode != 0:
                    failed = SyncResult(False, explain(_out(push)), downloaded=downloaded)
                    if downloaded:
                        _describe_download(repo, before, failed)
                    return failed
                uploaded = True
    except FileNotFoundError:
        return SyncResult(False, "A git nincs telepítve.")
    except (OSError, subprocess.TimeoutExpired) as exc:
        return SyncResult(False, str(exc))
    result = SyncResult(True, uploaded=uploaded, downloaded=downloaded, sent=sent)
    if downloaded:
        _describe_download(repo, before, result)
    return result


def _head(repo: Path) -> str | None:
    proc = _git(repo, "rev-parse", "-q", "--verify", "HEAD")
    return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None


def _describe_download(repo: Path, before: str | None, result: SyncResult) -> None:
    """Mi jött le (before → HEAD), emberi nyelven, és melyik gépről – a felületnek / naplónak."""
    from .change_summary import hosts_between, summarize

    after = _head(repo)
    if after is None:
        return
    try:
        if before is None:
            projects = _git(repo, "ls-tree", "--name-only", "HEAD", "projects/").stdout.split()
            result.changes = [f"első letöltés: {len(projects)} projekt"]
        else:
            result.changes = summarize(repo, before, after)
        result.sources = hosts_between(repo, before, after)
    except Exception:  # noqa: BLE001 – az összefoglaló hibája ne rontsa el a szinkront
        result.changes = []


def _merge(repo: Path, branch: str) -> SyncResult:
    """A GitHubos (másik gépről jött) változat beolvasztása – commit előtt ellenőrizve.
    Ha itt nincs új munka, csak előrelép (fast-forward) – nincs fölösleges összefésülő commit."""
    ahead = _git(repo, "rev-list", "--count", f"{_remote_ref(branch)}..HEAD").stdout.strip()
    if ahead == "0":
        proc = _git(repo, "merge", "--ff-only", _remote_ref(branch))
        return SyncResult(True, downloaded=True) if proc.returncode == 0 else SyncResult(False, _out(proc))
    proc = _git(repo, "merge", "--no-ff", "--no-commit", "--allow-unrelated-histories",
                _remote_ref(branch))
    conflicts = in_conflict(repo)
    if conflicts:
        return SyncResult(False, conflicts=conflicts)
    if proc.returncode != 0 and "Already up to date" not in proc.stdout:
        return SyncResult(False, _out(proc))
    changed = _git(repo, "diff", "--cached", "--name-only", "HEAD").stdout.split("\n")
    bad = _invalid_json(repo, [f for f in changed if f])
    if bad:
        _git(repo, "merge", "--abort")
        return SyncResult(False, "Az összefésülés után érvénytelen lett: " + ", ".join(bad)
                          + "\nA beolvasztást visszavontam – a helyi adatok változatlanok.")
    if _merging(repo):
        proc = _git(repo, "commit", "--no-edit", "-m",
                    f"Összefésülés a másik gép adataival – {socket.gethostname()}")
        if proc.returncode != 0:
            return SyncResult(False, _out(proc))
    return SyncResult(True, downloaded=True)


def resolve(repo: Path, branch: str, keep_local: bool) -> SyncResult:
    """Ütközés feloldása: minden ütköző fájlnál az itteni (keep_local) vagy a másik gép
    változata marad; utána a szinkron folytatódik (commit + feltöltés)."""
    side = "--ours" if keep_local else "--theirs"
    before = _head(repo)  # a helyi mentés (a beolvasztás előtti állapot)
    try:
        for name in in_conflict(repo):
            proc = _git(repo, "checkout", side, "--", name)
            if proc.returncode != 0:
                # Az egyik oldalon törölték: a választott oldal szerint törlés vagy megtartás
                _git(repo, "rm", "-q", "--", name)
            else:
                _git(repo, "add", "--", name)
        proc = _git(repo, "commit", "--no-edit", "-m",
                    f"Összefésülés (ütközésnél: {'az itteni' if keep_local else 'a másik gép'} "
                    f"változata) – {socket.gethostname()}")
        if proc.returncode != 0 and _merging(repo):
            return SyncResult(False, _out(proc))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return SyncResult(False, str(exc))
    result = sync(repo, branch)
    result.downloaded = True
    _describe_download(repo, before, result)
    return result


def local_status(repo: Path, branch: str) -> tuple[int, int]:
    """(nem mentett fájlok, mentett, de fel nem töltött commitok) – hálózat nélkül,
    a legutóbbi letöltés szerint. Nincs távoli párja: minden commit „fel nem töltött”."""
    if not is_initialized(repo):
        return 0, 0
    dirty = len([line for line in _git(repo, "status", "--porcelain").stdout.splitlines() if line])
    if not _has_commits(repo):
        return dirty, 0
    if _remote_has(repo, branch):
        ahead = _git(repo, "rev-list", "--count", f"{_remote_ref(branch)}..HEAD").stdout.strip()
    else:
        ahead = _git(repo, "rev-list", "--count", "HEAD").stdout.strip()
    return dirty, int(ahead or 0)


def local_signature(repo: Path) -> str:
    """A nem mentett változások ujjlenyomata (fájlnév + méret + időbélyeg) – ha nem változik,
    a felhasználó befejezte a szerkesztést, mehet a feltöltés."""
    if not is_initialized(repo):
        return ""
    lines = []
    for line in _git(repo, "status", "--porcelain", "--untracked-files=all").stdout.splitlines():
        name = line[3:].strip().strip('"')
        path = repo / name
        try:
            stat = path.stat()
            lines.append(f"{line[:2]} {name} {stat.st_size} {stat.st_mtime_ns}")
        except OSError:
            lines.append(line)
    return "\n".join(sorted(lines))


def check_online(repo: Path) -> SyncResult:
    """Elérhető-e a GitHub (és a tároló): könnyű lekérdezés, nem tölt le adatot."""
    try:
        proc = _git(repo, "ls-remote", "--heads", REMOTE, timeout=25)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return SyncResult(False, str(exc))
    return SyncResult(True) if proc.returncode == 0 else SyncResult(False, explain(_out(proc)))


def check_url(url: str) -> SyncResult:
    """Elérhető-e a megadott adat-repó (a Beállítások „Kapcsolat ellenőrzése” gombja)."""
    try:
        proc = _git(Path.home(), "ls-remote", "--heads", url, timeout=25)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return SyncResult(False, str(exc))
    return SyncResult(True) if proc.returncode == 0 else SyncResult(False, explain(_out(proc)))


def is_network_error(message: str) -> bool:
    text = message.lower()
    return any(k in text for k in ("could not resolve host", "timed out", "network is unreachable",
                                   "connection refused", "nincs kapcsolat", "temporary failure"))


def upload_only(repo: Path, branch: str) -> SyncResult:
    """Kilépéskor: csak mentés és feltöltés, rövid időkorláttal, beolvasztás nélkül. Ha a
    GitHubon újabb van (a másik gép közben feltöltött), a helyi mentés megmarad, és a
    következő indításkori szinkron összefésüli."""
    try:
        if in_conflict(repo):
            return SyncResult(False, "Félbemaradt ütközés – a következő szinkronnál kell dönteni.")
        ok, err, sent = _commit_local(repo, "Adatok mentése")
        if not ok:
            return SyncResult(False, err)
        if not _has_commits(repo):
            return SyncResult(True)
        _dirty, ahead = local_status(repo, branch)
        if ahead == 0:
            return SyncResult(True)
        push = _git(repo, "push", "-u", REMOTE, f"HEAD:refs/heads/{branch}", timeout=25)
        if push.returncode != 0:
            return SyncResult(False, explain(_out(push)))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return SyncResult(False, str(exc))
    return SyncResult(True, uploaded=True, sent=sent)


def default_url(code_dir: Path | None = None) -> str:
    """Javasolt adat-repó cím: git@github.com:<felhasználó>/szoftvertervezo-adat.git.
    A felhasználónév a program saját tárolójának címéből (forrásból futtatva), különben
    a GitHub SSH-üdvözléséből („Hi <név>!”); ha egyik sem megy: üres."""
    import re

    owner = ""
    if code_dir is not None and (code_dir / ".git").exists():
        url = _git(code_dir, "remote", "get-url", REMOTE, timeout=10).stdout.strip()
        found = re.search(r"github\.com[:/]([^/]+)/", url)
        owner = found.group(1) if found else ""
    if not owner:
        try:
            proc = subprocess.run(
                ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                 "-o", "StrictHostKeyChecking=accept-new", "-T", "git@github.com"],
                capture_output=True, text=True, timeout=20, check=False,
            )
            found = re.search(r"Hi ([A-Za-z0-9-]+)!", proc.stdout + proc.stderr)
            owner = found.group(1) if found else ""
        except (OSError, subprocess.TimeoutExpired):
            owner = ""
    return f"git@github.com:{owner}/szoftvertervezo-adat.git" if owner else ""


def abort(repo: Path) -> None:
    """Ütközés esetén „később”: a beolvasztás visszavonása (a helyi adatok maradnak)."""
    if _merging(repo):
        _git(repo, "merge", "--abort")
