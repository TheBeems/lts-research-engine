"""Opt-in Activity check for the Lead's locked private desk guard."""

from datetime import datetime, timezone
from html import unescape
import json
import os
from pathlib import Path
import re
import subprocess
import time

from .network import attempt, Deferred


def activity_page(handle, number):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", handle):
        raise ValueError("Invalid profile handle")
    url = f"https://lefttosolve.com/a/{handle}?tab=activity&activity={number}&check={time.time_ns()}"
    try:
        with attempt("desk","read",15) as measured:
            try:
                run = subprocess.run(["curl", "-q", "-fsS", "--max-time", "15", "--max-filesize", "2097152",
                                      "-H", "Cache-Control: no-cache", "-w", "\n%{http_code}", url],
                                     capture_output=True, check=True)
            except subprocess.CalledProcessError as exc:
                raw=exc.stdout or b""
                status=raw.rpartition(b"\n")[2]
                measured.response(int(status) if len(status)==3 and status.isdigit() else None)
                measured.result(exc)
                raise
            out=run.stdout.decode()
            status=out.rpartition("\n")[2]
            measured.response(int(status) if len(status)==3 and status.isdigit() else None)
            measured.result(run)
        page, _, status = out.rpartition("\n")
        if status != "200" or not page.rstrip().lower().endswith("</html>"):
            raise ValueError
        page = re.sub(r"(?is)<!--.*?-->|<(script|style)\b[^>]*>.*?</\1>", "", page)
        if not re.search(rf"<h1[^>]*>\s*@{handle}\s*</h1>", page, re.I):
            raise ValueError
        body = " ".join(unescape(re.sub(r"<[^>]+>", " ", page)).split())
        stamp = re.search(r"record as it was at (\d{4}-\d\d-\d\d \d\d:\d\d) UTC", body)
        if not stamp or "Recent activity" not in body or not re.search(rf"github\.com/{handle}(?![\w-])", page, re.I):
            raise ValueError
        at = datetime.fromisoformat(stamp[1]).replace(tzinfo=timezone.utc)
        pager = re.search(r"(\d+)–(\d+) of (\d+) · Page (\d+) of (\d+)", body)
        groups = re.findall(r'<details class="history-group">(.*?)</details>', page, re.S)
        if not pager or int(pager[4]) != number or not 1 <= number <= int(pager[5]) <= 50:
            raise ValueError
        if not groups or len(groups) != int(pager[2]) - int(pager[1]) + 1:
            raise ValueError
        records = {}
        for group in groups:
            problem = re.search(r'href="/p/([^"]+)"', group)
            events = re.findall(r"<li><span>([^<]+)</span>", group)
            if not problem or not events or problem[1] in records:
                raise ValueError
            records[problem[1]] = next((e for e in events if e in ("Taken", "Handed back")), None)
    except Deferred:
        raise
    except (OSError, subprocess.CalledProcessError, ValueError):
        raise ValueError("Profile unknown. No reset or request.") from None
    # Ignore only explicit empty indicators. Treat ambiguous lease mentions as a hold.
    body = re.sub(r"\b(?:no|0) (?:active )?leases?\b|\bactive leases?\s*:?\s*0\b", "", body, flags=re.I)
    visible = bool(re.search(
        r"\bleases?\b|\b(?:working on|working now|currently working|active (?:assignments?|"
        r"problems?|claims?)|in progress|currently held)\b", body, re.I))
    return at, visible, int(pager[5]), int(pager[3]), records


def profile(handle, *, full=True):
    at, visible, pages, total, records = activity_page(handle, 1)
    if full:
        for number in range(2, pages + 1):
            stamp, flag, count, size, more = activity_page(handle, number)
            if (stamp, count, size) != (at, pages, total) or records.keys() & more.keys():
                raise ValueError("Activity changed during check. Counter unchanged.")
            visible |= flag
            records.update(more)
        if len(records) != total:
            raise ValueError("Incomplete activity. Counter unchanged.")
    # Taken is history, not a live lease indicator. Report it independently.
    return dict(asOf=at.isoformat(), visibleLease=visible, problemsChecked=len(records), complete=full,
                takenWithoutReturn=sum(e == "Taken" for e in records.values()))


def reset_once(snapshot, marker: Path, ids, latest_response, wait_seconds, save_streak):
    """Caller verifies authorization, account, pending state and holds the desk lock."""
    if snapshot["visibleLease"] or snapshot["localLeases"] or not snapshot["complete"]:
        raise ValueError("Possible active lease or incomplete check. Counter unchanged.")
    if marker.exists():
        return
    if ids:
        at = datetime.fromisoformat(snapshot["asOf"]).timestamp()
        if at <= latest_response or at > time.time() or wait_seconds:
            raise ValueError("Ineligible snapshot or wait still active. Counter unchanged.")
    # Record intent first. A crash may leave the hold in place but cannot clear
    # a later incident when the same round is resumed.
    marker.parent.mkdir(mode=0o700, exist_ok=True)
    with marker.open("x") as file:
        json.dump(dict(snapshot, previous=ids, checked=int(time.time())), file)
        file.flush()
        os.fsync(file.fileno())
    if ids:
        save_streak([])
    snapshot.update(previousCount=len(ids), consecutive=0)
