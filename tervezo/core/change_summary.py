"""Az adat-változások emberi nyelvű összefoglalója (nem kód-diff) – a szinkron commitjaihoz,
a letöltés utáni értesítéshez és a Szinkron naplóhoz.

    Teszt: új feladat „5. teszt”
    Teszt: „Első teszt” – folyamatban → kész
    Pénzügyi Napló: napló szerkesztve
    „Weboldal” projekt a kukába került

Két állapot (git-revízió, vagy None = üres / a jelenlegi index) között a Projektek/ mappa
fájljaiból olvassa ki: feladatok (új, törölt, átnevezett, állapot, kuka, leírás), projekt-adatok
(név, leírás, cél, állapot, időpontok, mérföldkövek, borítókép), napló, dokumentumok, képek,
profilok, a projekt-kuka és a bejövők.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
TASK_STATUS = {"pending": "következő", "in_progress": "folyamatban", "done": "kész"}
PROJECT_STATUS = {"not_started": "el sem kezdve", "in_progress": "folyamatban", "done": "kész"}
PROJECT_FIELDS = {"description": "leírás", "purpose": "cél"}


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["GIT_CEILING_DIRECTORIES"] = str(Path(repo).resolve().parent)
    return subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=repo, capture_output=True,
                          text=True, timeout=60, env=env, check=False)


def _changed(repo: Path, old: str | None, new: str | None) -> list[tuple[str, str]]:
    """[(állapot A/M/D, útvonal)] a két állapot között (new=None: az index, git add után)."""
    base = old or EMPTY_TREE
    args = ["diff", "--name-status", "--no-renames", "-z"]
    args += ["--cached", base] if new is None else [base, new]
    out = _git(repo, *args).stdout.split("\0")
    pairs = []
    for i in range(0, len(out) - 1, 2):
        if out[i]:
            pairs.append((out[i][0], out[i + 1]))
    return pairs


def _read(repo: Path, rev: str | None, path: str, index: bool = False) -> str | None:
    if index:
        proc = _git(repo, "show", f":{path}")
    elif rev is None:
        return None
    else:
        proc = _git(repo, "show", f"{rev}:{path}")
    return proc.stdout if proc.returncode == 0 else None


def _json(text: str | None):
    try:
        return json.loads(text) if text else None
    except ValueError:
        return None


def _tasks(data) -> dict[str, dict]:
    items = data if isinstance(data, list) else (data or {}).get("tasks", []) if isinstance(data, dict) else []
    return {str(t.get("id")): t for t in items if isinstance(t, dict) and t.get("id") is not None}


def _q(text) -> str:
    text = str(text or "").strip() or "?"
    return f"„{text[:60]}{'…' if len(text) > 60 else ''}”"


def _task_lines(old_data, new_data) -> list[str]:
    old, new = _tasks(old_data), _tasks(new_data)
    lines = []
    for tid, t in new.items():
        if tid not in old:
            status = TASK_STATUS.get(t.get("status"), "")
            lines.append(f"új feladat {_q(t.get('title'))}" + (f" ({status})" if status and status != "következő" else ""))
    for tid, t in old.items():
        if tid not in new:
            lines.append(f"feladat törölve {_q(t.get('title'))}")
    for tid in new.keys() & old.keys():
        a, b = old[tid], new[tid]
        title = b.get("title")
        if (a.get("title") or "") != (b.get("title") or ""):
            lines.append(f"feladat átnevezve {_q(a.get('title'))} → {_q(b.get('title'))}")
        if not a.get("deleted_at") and b.get("deleted_at"):
            lines.append(f"{_q(title)} a kukába került")
        elif a.get("deleted_at") and not b.get("deleted_at"):
            lines.append(f"{_q(title)} visszaállítva a kukából")
        elif a.get("status") != b.get("status"):
            lines.append(f"{_q(title)}: {TASK_STATUS.get(a.get('status'), a.get('status'))} → "
                         f"{TASK_STATUS.get(b.get('status'), b.get('status'))}")
        if (a.get("html") or "") != (b.get("html") or ""):
            lines.append(f"{_q(title)}: leírás szerkesztve")
    return lines


def _project_lines(old: dict | None, new: dict | None) -> list[str]:
    if not isinstance(old, dict) or not isinstance(new, dict):
        return []
    lines = []
    if old.get("name") != new.get("name"):
        lines.append(f"projekt átnevezve {_q(old.get('name'))} → {_q(new.get('name'))}")
    for key, label in PROJECT_FIELDS.items():
        if (old.get(key) or "") != (new.get(key) or ""):
            lines.append(f"{label} módosítva")
    if old.get("status") != new.get("status"):
        lines.append(f"állapot: {PROJECT_STATUS.get(old.get('status'), old.get('status'))} → "
                     f"{PROJECT_STATUS.get(new.get('status'), new.get('status'))}")
    if (old.get("start_date"), old.get("end_date")) != (new.get("start_date"), new.get("end_date")):
        lines.append("időpontok módosítva")
    old_ms = {m.get("title") for m in old.get("milestones") or [] if isinstance(m, dict)}
    new_ms = {m.get("title") for m in new.get("milestones") or [] if isinstance(m, dict)}
    lines += [f"új mérföldkő {_q(t)}" for t in sorted(new_ms - old_ms, key=str)]
    lines += [f"mérföldkő törölve {_q(t)}" for t in sorted(old_ms - new_ms, key=str)]
    if (old.get("milestones") != new.get("milestones")) and old_ms == new_ms:
        lines.append("mérföldkövek módosítva")
    if old.get("photo") != new.get("photo"):
        lines.append("borítókép cserélve")
    if old.get("profiles_enabled") != new.get("profiles_enabled"):
        lines.append("profilok " + ("bekapcsolva" if new.get("profiles_enabled") else "kikapcsolva"))
    return lines


def _base_name(folder: str) -> str:
    """„Teszt projekt__20261202103815” → „Teszt projekt” (a kuka-mappák neve)."""
    return re.sub(r"__\d{14}$", "", folder)


def summarize(repo: Path, old: str | None, new: str | None = None) -> list[str]:
    """Az old → new változások ember nyelvű sorai. new=None: a jelenlegi index (git add után)."""
    index = new is None
    changes = _changed(repo, old, new)
    groups: dict[tuple[str, str], list[tuple[str, str]]] = {}
    other: list[tuple[str, str]] = []
    for status, path in changes:
        parts = path.split("/")
        if len(parts) >= 3 and parts[0] in ("projects", "trash"):
            groups.setdefault((parts[0], parts[1]), []).append((status, "/".join(parts[2:])))
        else:
            other.append((status, path))

    def read_old(p):
        return _read(repo, old, p)

    def read_new(p):
        return _read(repo, new, p, index=index)

    lines: list[str] = []
    trashed = {(_base_name(f)) for (kind, f), items in groups.items()
               if kind == "trash" and any(s == "A" and r == "project.json" for s, r in items)}
    restored = {(_base_name(f)) for (kind, f), items in groups.items()
                if kind == "trash" and any(s == "D" and r == "project.json" for s, r in items)}

    for (kind, folder), items in sorted(groups.items()):
        files = {r: s for s, r in items}
        base = f"{kind}/{folder}"
        if kind == "trash":
            name = _base_name(folder)
            meta = _json(read_new(f"{base}/project.json")) or _json(read_old(f"{base}/project.json")) or {}
            title = _q(meta.get("name") or name)
            if files.get("project.json") == "A" and name not in {f for (k, f) in groups if k == "projects"}:
                lines.append(f"{title} projekt a kukába került")
            elif files.get("project.json") == "D" and name not in {f for (k, f) in groups if k == "projects"}:
                lines.append(f"{title} projekt végleg törölve a kukából")
            continue

        new_meta = _json(read_new(f"{base}/project.json"))
        old_meta = _json(read_old(f"{base}/project.json"))
        pname = (new_meta or old_meta or {}).get("name") or folder
        if files.get("project.json") == "A":
            lines.append(f"{'visszaállítva a kukából' if folder in restored else 'új projekt'}: {_q(pname)}")
            continue
        if files.get("project.json") == "D":
            lines.append(f"{_q(pname)} projekt a kukába került" if folder in trashed
                         else f"projekt törölve: {_q(pname)}")
            continue
        sub: list[str] = []
        if files.get("project.json") == "M":
            sub += _project_lines(old_meta, new_meta)
        photo_changed = bool(old_meta and new_meta and old_meta.get("photo") != new_meta.get("photo"))
        for rel, status in sorted(files.items()):
            if rel == "project.json":
                continue
            name = rel.rsplit("/", 1)[-1]
            profile = ""
            if rel.startswith("profiles/"):
                bits = rel.split("/")
                profile = f" (profil: {bits[1]})" if len(bits) > 2 else ""
            if name == "feladatok.json":
                sub += [line + profile for line in _task_lines(_json(read_old(f"{base}/{rel}")),
                                                               _json(read_new(f"{base}/{rel}")))]
            elif name == "naplo.html":
                sub.append("napló " + {"A": "létrehozva", "D": "törölve"}.get(status, "szerkesztve") + profile)
            elif rel.startswith("docs/"):
                sub.append({"A": "dokumentum hozzáadva", "D": "dokumentum törölve"}.get(status, "dokumentum módosítva")
                           + f" {_q(name)}")
            elif rel.startswith("assets/"):
                if not photo_changed:
                    sub.append({"A": "kép hozzáadva", "D": "kép törölve"}.get(status, "kép cserélve") + f" {_q(name)}")
            elif name == "profile_meta.json" or rel.startswith("profiles/"):
                sub.append("profilok módosítva")
            elif not name.startswith("."):
                sub.append({"A": "új fájl", "D": "fájl törölve"}.get(status, "fájl módosítva") + f" {_q(rel)}")
        for line in dict.fromkeys(sub):  # sorrendtartó, ismétlés nélkül
            lines.append(f"{pname}: {line}")

    inbox = [p for s, p in other if p.startswith("inbox/")]
    if inbox:
        lines.append(f"Bejövők: {len(inbox)} fájl változott")
    rest = [p for s, p in other if not p.startswith("inbox/") and not p.startswith(".")]
    if rest:
        lines.append(f"egyéb: {len(rest)} fájl")
    return lines


def title_for(lines: list[str], limit: int = 72) -> str:
    """Egysoros cím: az első változás (+ hány további)."""
    if not lines:
        return "Adatok mentése"
    title = lines[0] + (f" (+{len(lines) - 1} további)" if len(lines) > 1 else "")
    return title if len(title) <= limit else title[: limit - 1] + "…"


def commit_message(lines: list[str], host: str, stamp: str) -> str:
    """Commit-üzenet: „cím – gép”, üres sor, pontokba szedett változások, gép és idő."""
    body = "\n".join(f"- {line}" for line in lines[:60])
    if len(lines) > 60:
        body += f"\n- … és még {len(lines) - 60}"
    return f"{title_for(lines)} – {host}\n\n{body}\n\nGép: {host} · {stamp}\n".replace("\n\n\n", "\n\n")


def host_of(message: str) -> str:
    """A commitüzenetből a gép neve („Gép: X · …”, vagy a régi „… – X – 2026-…” formából)."""
    found = re.search(r"^Gép: (.+?) ·", message, re.MULTILINE) or \
        re.search(r"– ([^–\n]+?) – \d{4}-\d{2}-\d{2}", message) or \
        re.search(r"^Összefésülés.* – ([^–\n]+)$", message, re.MULTILINE)
    return found.group(1).strip() if found else ""


def last_upload(repo: Path, ref: str) -> tuple[str, str]:
    """(gép, idő) – ki és mikor töltötte fel a ref (pl. origin/main) legutóbbi commitját."""
    out = _git(repo, "log", "-1", "--format=%B%x1f%cd", "--date=format:%Y-%m-%d %H:%M:%S", ref)
    if out.returncode != 0 or "\x1f" not in out.stdout:
        return "", ""
    message, when = out.stdout.rsplit("\x1f", 1)
    return host_of(message), when.strip()


def hosts_between(repo: Path, old: str | None, new: str) -> list[str]:
    """A beérkezett commitok gépei (a „Gép: …” sorból, vagy a régi „… – gép – idő” címből)."""
    rng = f"{old}..{new}" if old else new
    out = _git(repo, "log", "--format=%B%x1e", rng).stdout
    hosts = []
    for message in out.split("\x1e"):
        host = host_of(message) if not message.strip().startswith("Összefésülés") else ""
        if host and host not in hosts:
            hosts.append(host)
    return hosts
