# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Versioned English assets shared by build creation and match analysis."""

from contextlib import contextmanager
import hashlib
import json
import re
import stat
import time

import deadlock_api as api


def unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate field")
    return fields


def invalid_number(_):
    raise ValueError("non-standard number")


def decode(data):
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique, parse_constant=invalid_number)


def read(path, limit):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise OSError("expected a regular file")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("input too large")
    return data


def positive(value):
    return type(value) is int and 0 < value < 0xffffffff


def versions(doc):
    if not isinstance(doc, list) or not doc or not all(map(positive, doc)):
        raise ValueError("invalid client versions")
    return doc


def snapshot(path, url, limit, age):
    digest, stamp, endpoint, data = read(path, limit + 512).split(b"\n", 3)
    content = b"\n".join((stamp, endpoint, data))
    if (len(data) > limit or endpoint != url.encode() or not stamp.isdigit()
            or hashlib.sha256(content).hexdigest().encode() != digest
            or not 0 <= int(time.time()) - int(stamp) < age):
        raise ValueError("expired or inconsistent snapshot")
    return int(stamp), data


def load(folder, report, online, query, limit, parse, *, age=900, reusable=None):
    """Read a valid snapshot or fetch one bounded response for the fixed URL."""
    url = "https://" + api.HOST + query
    path = folder / (hashlib.sha256(url.encode()).hexdigest() + ".snapshot")
    record = {"endpoint": url}
    report["sources"].append(record)
    if path.is_symlink():
        raise OSError("linked snapshot")
    try:
        stamp, data = snapshot(path, url, limit, age)
        result = parse(decode(data))
        if online and reusable is not None and not reusable(result):
            raise ValueError("requested revision missing from cached data")
        record["source"] = "cache"
    except (FileNotFoundError, ValueError, KeyError, TypeError, RecursionError):
        if not online:
            raise api.Failure("offline_miss") from None
        api.check_environment()
        report["requests"] += 1
        data = api.get_json(query, limit)
        try:
            result = parse(decode(data))
        except (ValueError, KeyError, TypeError, RecursionError):
            raise api.Failure("invalid_public_data") from None
        stamp = int(time.time())
        content = f"{stamp}\n{url}\n".encode() + data
        api.atomic_write_bytes(path, hashlib.sha256(content).hexdigest().encode() + b"\n" + content)
        record["source"] = "api"
    record["fetched_at"] = stamp
    return result


def catalog(doc):
    if not isinstance(doc, list) or not doc or not all(
            isinstance(row, dict) and positive(row.get("id")) for row in doc):
        raise ValueError("invalid catalog")
    return doc


def names(doc):
    result = {}
    seen = set()
    for hero in catalog(doc):
        key, name = hero["id"], hero.get("name")
        if (not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 &'._-]{0,99}", name)
                or name.endswith(" ") or key in result or name.casefold() in seen):
            raise ValueError("invalid or ambiguous hero catalog")
        result[key] = name
        seen.add(name.casefold())
    return result


def assets(folder, report, online, client, kind, parse=catalog):
    query = f"/v1/assets/{kind}?client_version={client}&language=english"
    return load(folder, report, online, query, 16 << 20, parse, age=86400)


@contextmanager
def catalogs(topic, online, report, client=None, *, parse_heroes=catalog):
    """Hold one lock across version selection and all reads for that version."""
    folder = topic / "build-v1"
    if topic.is_relative_to(api.SKILL) or folder.is_symlink() or folder.is_junction():
        raise ValueError("use a private topic outside the skill without a linked cache")
    if not online and not folder.is_dir():
        raise api.Failure("offline_miss")
    topic.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder.mkdir(mode=0o700, exist_ok=True)
    with api.topic_lock(folder / ".lock", timeout=2):
        supported = load(folder, report, online, "/v1/assets/client-versions", 512 << 10, versions,
                         reusable=lambda versions: client is None or client in versions)
        if client is None:
            client = max(supported)
        if client not in supported:
            raise ValueError("unsupported client version")
        report["client"] = client

        heroes = assets(folder, report, online, client, "heroes", parse_heroes)
        yield folder, client, heroes


def hero_names(topic, online, report):
    """Include historical heroes regardless of their current selection status."""
    with catalogs(topic, online, report, parse_heroes=names) as (_, _, heroes):
        return heroes
