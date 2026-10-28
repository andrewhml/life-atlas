"""Deterministic triage rules for unfiled bookmarks (tab dumps, inbox).

Rules only ever propose `discard`; anything they don't match is left for an
agent or the user to decide.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional
from urllib.parse import SplitResult, parse_qs, urlsplit

from scripts.bookmarks.model import Node, normalize_url


@dataclass
class RuleHit:
    action: str
    reason: str


def _host(p: SplitResult) -> str:
    h = p.netloc.lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def _not_web(p: SplitResult) -> bool:
    return p.scheme.lower() not in ("http", "https")


def _search(p: SplitResult) -> bool:
    h, path, q = _host(p), p.path.rstrip("/"), parse_qs(p.query)
    return ((re.match(r"^google\.[a-z.]+$", h) and path == "/search")
            or (h == "bing.com" and path == "/search")
            or (h == "duckduckgo.com" and "q" in q)
            or (h == "search.brave.com" and path == "/search")
            or (h in ("youtube.com", "m.youtube.com") and path == "/results")
            or (re.match(r"^amazon\.[a-z.]+$", h) and path == "/s" and "k" in q))


AUTH_SEGMENT = re.compile(r"^(login|signin|sign-in|logout|auth|oauth|sso|checkout|cart|verify)$")
AUTH_HOSTS = {"accounts.google.com", "appleid.apple.com"}


def _auth(p: SplitResult) -> bool:
    h = _host(p)
    if h in AUTH_HOSTS or h.startswith("login."):
        return True
    return any(AUTH_SEGMENT.match(seg.lower()) for seg in p.path.split("/") if seg)


FEED_HOSTS = {"x.com", "twitter.com", "instagram.com", "facebook.com", "reddit.com", "old.reddit.com",
              "tiktok.com", "threads.net", "news.ycombinator.com"}


def _feed(p: SplitResult) -> bool:
    h, path = _host(p), p.path.rstrip("/")
    return (h in FEED_HOSTS and path == "") or (h == "linkedin.com" and path in ("", "/feed"))


REDIRECT_HOSTS = {"t.co", "l.facebook.com", "lm.facebook.com", "out.reddit.com"}


def _redirect(p: SplitResult) -> bool:
    h = _host(p)
    return h in REDIRECT_HOSTS or h.startswith("click.") or h.startswith("links.")


URL_RULES: List[tuple] = [
    (_search, "search results"),
    (_auth, "sign-in or checkout page"),
    (_feed, "feed, not a page"),
    (_redirect, "redirect link"),
]


def triage(candidates: List[Node], existing: List[Node]) -> Dict[str, RuleHit]:
    known = {normalize_url(n.url) for n in existing if n.url}
    seen = set()
    hits: Dict[str, RuleHit] = {}
    for node in candidates:
        raw = node.url or ""
        try:
            parts = urlsplit(raw)
            parts.port  # raises ValueError on a malformed host or port
        except ValueError:
            parts = None
        reason: Optional[str] = None
        if parts is None or _not_web(parts):
            reason = "not a web page"
        else:
            norm = normalize_url(raw)
            if norm in known:
                reason = "already bookmarked"
            elif norm in seen:
                reason = "duplicate tab"
            else:
                for predicate, why in URL_RULES:
                    if predicate(parts):
                        reason = why
                        break
            seen.add(norm)
        if reason:
            hits[node.guid] = RuleHit("discard", reason)
    return hits
