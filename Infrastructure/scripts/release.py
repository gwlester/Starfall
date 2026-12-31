#!/usr/bin/env python3
"""Put Sun Barons on AWS: first on the test site, then, once you have tried it there, on the live site (Docs/aws-setup.md).

    release.py test      build everything as it is here and use it on the test site
    release.py live      give the live site the very code and pages that the test site uses. They are put beside those in use and checked;
                         then the site switches over
    release.py back      the live site goes back to what it used before. --before-engine: to the server from before the game engine; the
                         games it began stand again as they were when the engine took them over
    release.py status    what is in use
    release.py announce  tell search engines about every public page (`live` and `back` tell them about those that changed)
    release.py sample    copy maps, themes, and games from before the game engine, from the live site to the test site. Nothing about people
                         but the names in those games
    release.py build     only build the packages, which Terraform needs the first time
    release.py prepare   once, before Terraform first makes the two sites: put the pages in use where the live site will look for them

Every part has a version, YYYYMMDD.nnnn: the day, and how many times that part was put on the test site that day (from 0001). A part that has not
changed keeps its version. It is in the package (version.txt), so the live site has the versions that were tested. The help page shows them as
F (pages), H (housekeeping), E (engine) and P (plugin).

The game engine is released by itself, from its own repository. Needs the AWS command line, signed in (`aws login`), and boto3:
Server/.venv/bin/python Infrastructure/scripts/release.py ...
"""
from __future__ import annotations

import html
import io
import json
import mimetypes
import os
import re
import subprocess
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "Infrastructure" / "build"
ENGINE = Path(os.environ.get("KNG_ENGINE_DIR") or next(ROOT.parent.glob("*GameEngine"), "no-engine"))
NEVER = "_app/immutable/"                                  # files with a hash in their names: shared by all, and never taken away, for pages that are open
FOLDERS = ("live/", "test/", "before/", "next/")
INDEXNOW = "https://api.indexnow.org/indexnow"              # passes it on to Bing and the others that take part (not Google)
CHECKS = {"plugin": {"call": "about"}, "housekeeping": {"starfall": "check"}}


# -- building ----------------------------------------------------------------------------------------------------------
def next_version(old: str | None, today: str | None = None) -> str:
    today = today or time.strftime("%Y%m%d")
    return f"{today}.{int(old[9:]) + 1 if old and old[:8] == today else 1:04}"


def version_in(code: bytes) -> str | None:
    with zipfile.ZipFile(io.BytesIO(code)) as z:
        return z.read("version.txt").decode() if "version.txt" in z.namelist() else None


def stamped(old: str | None, build, same):
    """What is here, built with the version in use if that gives the same, else with the next one."""
    if old and same(made := build(old)):
        return made
    return build(next_version(old))


def zipped(parts: list[tuple[Path, str]], version: str) -> bytes:
    """(folder, name in the package). The same files always give the same bytes."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for folder, name in parts:
            for f in sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
                info = zipfile.ZipInfo(str(Path(name) / f.relative_to(folder)), (2026, 1, 1, 0, 0, 0))
                info.external_attr = 0o644 << 16           # (Lambda must be able to read it)
                z.writestr(info, f.read_bytes(), zipfile.ZIP_DEFLATED)
        info = zipfile.ZipInfo("version.txt", (2026, 1, 1, 0, 0, 0))
        info.external_attr = 0o644 << 16
        z.writestr(info, version)
    return out.getvalue()


def build_plugin(version: str) -> bytes:
    """Sun Barons' plugin with the part of the game engine that a plugin runs on."""
    if not (ENGINE / "gamekit").is_dir():
        raise SystemExit(f"no game engine at {ENGINE}: set KNG_ENGINE_DIR")
    return zipped([(ENGINE / "gamekit", "gamekit"), (ROOT / "Plugin" / "starfall", "starfall")], version)


def build_housekeeping(version: str) -> bytes:
    """The server, its data, and the one library Lambda's Python lacks (cryptography, for ARM64)."""
    lib = OUT / "lib"
    if not (lib / "cryptography").is_dir():
        subprocess.run(["pip", "install", "--quiet", "--target", lib, *(x for n in ("manylinux_2_28", "manylinux_2_17", "manylinux2014") for x in ("--platform", f"{n}_aarch64")),
                        "--implementation", "cp", "--python-version", "3.14", "--only-binary=:all:", "cryptography>=46", "cffi>=2.0.0"], check=True)
    return zipped([(lib, "."), *((ROOT / "Server" / p, p) for p in ("app", "board", "aws", "data"))], version)


def build_pages(version: str) -> Path:
    subprocess.run(["bash", "-c", 'command -v npm >/dev/null || . "${NVM_DIR:-$HOME/.nvm}/nvm.sh"; npm run build'], cwd=ROOT / "Client", check=True,
                   env=os.environ | {"SF_VERSION": version}, stdout=subprocess.DEVNULL)
    (ROOT / "Client" / "build" / "version.txt").write_text(version)
    return ROOT / "Client" / "build"


# -- search engines ----------------------------------------------------------------------------------------------------
def words(page: str) -> str:
    """What a page says: its title, its description and its text. The names of its scripts, which change with every release, are not in it."""
    about = re.findall(r'<meta name="description" content="([^"]*)"', page)
    text = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->|<[^>]*>", " ", page, flags=re.S)
    return html.unescape(" ".join([*about, *text.split()]))


def announce(key: str, urls: list[str]) -> None:
    """IndexNow: these pages are new, changed or gone. The file <key>.txt on the site shows that it is ours to say. A release is done by now, so
    nothing that goes wrong here stops it."""
    host = urlsplit(urls[0]).netloc
    body = {"host": host, "key": key, "keyLocation": f"https://{host}/{key}.txt", "urlList": urls}
    ask = urllib.request.Request(INDEXNOW, json.dumps(body).encode(), {"Content-Type": "application/json; charset=utf-8", "User-Agent": "release-script"})
    try:
        with urllib.request.urlopen(ask, timeout=20) as r:
            print(f"search engines: told about {len(urls)} page(s), answer {r.status}")
    except (OSError, ValueError) as e:
        print(f"search engines: could not be told ({e}). They find the pages by themselves later; or try `release.py announce`")


# -- Lambda functions ----------------------------------------------------------------------------------------------------
class Function:
    """A Lambda function whose alias "live" says which version is in use."""

    def __init__(self, client, name: str):
        self.client, self.name = client, name

    def used(self) -> dict:
        """The alias: {"FunctionVersion", "Description"}. The description notes the version before."""
        return self.client.get_alias(FunctionName=self.name, Name="live")

    def sha(self) -> str:
        return self.client.get_function_configuration(FunctionName=self.name, Qualifier="live")["CodeSha256"]

    def code(self) -> bytes:
        """The code in use."""
        where = self.client.get_function(FunctionName=self.name, Qualifier="live")["Code"]["Location"]
        with urllib.request.urlopen(where) as r:
            return r.read()

    def add(self, code: bytes) -> str:
        """A new version, which nobody uses yet."""
        if self.used()["FunctionVersion"] == "$LATEST":    # just made by Terraform: what is in use must not change under its users
            self.use(self._publish())
        self.client.update_function_code(FunctionName=self.name, ZipFile=code)
        return self._publish()

    def _publish(self) -> str:
        self.client.get_waiter("function_updated_v2").wait(FunctionName=self.name)
        v = self.client.publish_version(FunctionName=self.name)["Version"]
        self.client.get_waiter("function_active_v2").wait(FunctionName=self.name, Qualifier=v)
        return v

    def ask(self, version: str, event: dict) -> dict:
        r = self.client.invoke(FunctionName=self.name, Qualifier=version, Payload=json.dumps(event).encode())
        out = json.loads(r["Payload"].read())
        if r.get("FunctionError") or out.get("status", 200) != 200:
            raise SystemExit(f"{self.name} version {version} does not work: {out.get('errorMessage') or out}")
        return out

    def use(self, version: str) -> None:
        now = self.used()["FunctionVersion"]
        if now != version:
            self.client.update_alias(FunctionName=self.name, Name="live", FunctionVersion=version, Description="" if now == "$LATEST" else f"before: {now}")

    def before(self) -> str:
        v = self.used().get("Description", "").removeprefix("before: ")
        if not v:
            raise SystemExit(f"{self.name}: no version before this one")
        return v


# -- pages in the bucket ---------------------------------------------------------------------------------------------------
class Pages:
    def __init__(self, s3, bucket: str):
        self.s3, self.bucket = s3, bucket

    @staticmethod
    def _all(jobs) -> None:
        with ThreadPoolExecutor(16) as pool:
            list(pool.map(lambda j: j(), jobs))

    def names(self, folder: str = "") -> set[str]:
        """What is in a folder, by its name there."""
        pages = self.s3.get_paginator("list_objects_v2").paginate(Bucket=self.bucket, Prefix=folder)
        return {o["Key"][len(folder):] for p in pages for o in p.get("Contents", [])}

    def _put(self, key: str, f: Path, cache: str) -> None:
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=f.read_bytes(), CacheControl=cache, ContentType=mimetypes.guess_type(f.name)[0] or "application/octet-stream")

    def version(self, folder: str) -> str | None:
        return self.s3.get_object(Bucket=self.bucket, Key=folder + "version.txt")["Body"].read().decode() if "version.txt" in self.names(folder) else None

    def public(self, folder: str) -> dict[str, str]:
        """What each public page says, by its address: those in the sitemap."""
        names = self.names(folder)
        if "sitemap.xml" not in names:
            return {}
        read = lambda k: self.s3.get_object(Bucket=self.bucket, Key=folder + k)["Body"].read().decode()           # noqa: E731
        files = {u: (urlsplit(u).path.strip("/") or "index") + ".html" for u in re.findall(r"<loc>([^<]+)</loc>", read("sitemap.xml"))}
        return {u: words(read(k)) for u, k in files.items() if k in names}

    def key(self, folder: str) -> str | None:
        """IndexNow's: the name of the file that has it (Client/static/)."""
        return next((n[:-4] for n in sorted(self.names(folder)) if re.fullmatch(r"[0-9a-f]{32}\.txt", n)), None)

    def same(self, build: Path, folder: str) -> bool:
        """Is this what the folder has?"""
        files = {str(f.relative_to(build)): f for f in build.rglob("*") if f.is_file()}
        rest = {k: f for k, f in files.items() if not k.startswith(NEVER)}
        if set(rest) != self.names(folder) or not {k[len(NEVER):] for k in files if k not in rest} <= self.names(NEVER):
            return False
        return all(self.s3.get_object(Bucket=self.bucket, Key=folder + k)["Body"].read() == f.read_bytes() for k, f in rest.items())

    def upload(self, build: Path, folder: str) -> None:
        files, have = {str(f.relative_to(build)): f for f in build.rglob("*") if f.is_file()}, self.names(NEVER)
        fixed = {k: f for k, f in files.items() if k.startswith(NEVER)}
        self._all([lambda k=k, f=f: self._put(k, f, "public,max-age=31536000,immutable") for k, f in fixed.items() if k[len(NEVER):] not in have])
        self._fill(folder, {k: lambda k=k, f=f: self._put(folder + k, f, "no-cache") for k, f in files.items() if k not in fixed})

    def copy(self, frm: str, to: str, names: set[str] | None = None) -> None:
        def one(k):
            self.s3.copy_object(Bucket=self.bucket, Key=to + k, CopySource={"Bucket": self.bucket, "Key": frm + k})
        self._fill(to, {k: lambda k=k: one(k) for k in (self.names(frm) if names is None else names)})

    def _fill(self, folder: str, jobs: dict) -> None:
        """The pages themselves come last, so they never ask for what is not there yet; then what no longer belongs there goes."""
        if "200.html" not in jobs:
            raise SystemExit(f"no 200.html for {folder}: that is not a built client")
        old = self.names(folder) - set(jobs)
        self._all([j for k, j in jobs.items() if not k.endswith(".html")])
        self._all([j for k, j in jobs.items() if k.endswith(".html")])
        self._all([lambda k=k: self.s3.delete_object(Bucket=self.bucket, Key=folder + k) for k in old])


# -- the commands ------------------------------------------------------------------------------------------------------------
class Release:
    def __init__(self, aws, made: dict):
        """`made`: Terraform's outputs."""
        self.aws, self.made = aws, made
        lam = aws.client("lambda")
        self.f = {s: {"plugin": Function(lam, f"{n}-plugin"), "housekeeping": Function(lam, n)} for s, n in (("live", "starfall"), ("test", "starfall-test"))}
        self.pages = Pages(aws.client("s3"), made["site_bucket"])

    def _fresh(self, stage: str) -> None:
        """CloudFront forgets the pages it has kept."""
        self.aws.client("cloudfront").create_invalidation(DistributionId=self.made["distribution_id" if stage == "live" else "test_distribution_id"],
                                                          InvalidationBatch={"Paths": {"Quantity": 1, "Items": ["/*"]}, "CallerReference": str(time.time_ns())})

    def _add(self, stage: str, code: dict) -> dict:
        """New versions of both functions, checked, and not in use yet."""
        new = {k: self.f[stage][k].add(c) for k, c in code.items()}
        for k, v in new.items():
            print(f"{self.f[stage][k].name}: version {v} works: {json.dumps(self.f[stage][k].ask(v, CHECKS[k]))[:200]}")
        return new

    def _switch(self, stage: str, versions: dict, pages) -> None:
        t0 = time.time()
        for k, v in versions.items():
            self.f[stage][k].use(v)
        pages()
        self._fresh(stage)
        print(f"{stage}: switched over in {time.time() - t0:.0f} s")

    def announce(self, was: dict[str, str] | None = None) -> None:
        """Tell search engines about the live site's public pages: those that say something else than they did (`was`), or all of them."""
        key, now = self.pages.key("live/"), self.pages.public("live/")
        here = {urlsplit(u).netloc for u in now}
        urls = sorted(u for u in now | (was or {}) if urlsplit(u).netloc in here and (was is None or was.get(u) != now.get(u)))
        if key and urls:
            announce(key, urls)
        else:
            print("search engines: " + ("no public page has changed" if key else "nothing to tell: the live pages have no IndexNow key"))

    def test(self) -> None:
        code = {}
        for k, make in (("plugin", build_plugin), ("housekeeping", build_housekeeping)):
            used = self.f["test"][k].code()
            code[k] = stamped(version_in(used), make, lambda made, used=used: made == used)
        build = stamped(self.pages.version("test/"), build_pages, lambda made: self.pages.same(made, "test/"))
        self._switch("test", self._add("test", code), lambda: self.pages.upload(build, "test/"))
        print(f"Try it: {self.made['test_site']}")

    def live(self) -> None:
        new, was = self._add("live", {k: f.code() for k, f in self.f["test"].items()}), self.pages.public("live/")
        self.pages.copy("live/", "before/")
        self._switch("live", new, lambda: self.pages.copy("test/", "live/"))
        bad = [k for k in CHECKS if self.f["live"][k].sha() != self.f["test"][k].sha()]
        if bad:
            raise SystemExit(f"the live site does not run what was tested: {bad}")
        self.announce(was)

    def back(self, before_engine: bool = False) -> None:
        f, pages = self.f["live"], self.pages
        now, old = f["housekeeping"].used()["FunctionVersion"], {k: x.before() for k, x in f.items()}
        was = pages.public("live/")
        pages.copy("live/", "next/")
        self._switch("live", old, lambda: pages.copy("before/", "live/"))
        pages.copy("next/", "before/")                     # so that `back` again goes forward again
        self.announce(was)
        if before_engine:
            print(json.dumps(f["housekeeping"].ask(now, {"starfall": "put_back_old"})))

    def status(self) -> None:
        for stage, fs in self.f.items():
            print(f"{stage}: pages {self.pages.version(stage + '/') or 'no release'}")
            for f in fs.values():
                a = f.used()
                print(f"{f.name}: version {a['FunctionVersion']} in use, {version_in(f.code()) or 'no release'}, {f.sha()[:10]}; {a.get('Description') or 'none before it'}")

    def prepare(self) -> None:
        names = {n for n in self.pages.names() if not n.startswith((NEVER, *FOLDERS))}
        self.pages.copy("", "live/", names)
        print(f"{len(names)} files copied to live/")

    def sample(self) -> None:
        db, live, test = self.aws.client("dynamodb"), self.made["table"], self.made["test_table"]
        done = 0
        for kind in ("game", "map", "theme"):
            pages = db.get_paginator("query").paginate(TableName=live, IndexName="by_kind", KeyConditionExpression="kind = :k", ExpressionAttributeValues={":k": {"S": kind}})
            for item in (i for p in pages for i in p["Items"]):
                body = db.get_item(TableName=live, Key={"pk": {"S": f"{kind}body#{item['pk']['S'].partition('#')[2]}"}}).get("Item")
                for x in filter(None, (item, body)):
                    db.put_item(TableName=test, Item=x)
                done += 1
        print(f"{done} games, maps and themes copied to the test site")


def session():
    """The command line's own sign-in, which boto3 alone cannot always read."""
    import boto3
    c = json.loads(subprocess.check_output(["aws", "configure", "export-credentials", "--profile", os.environ.get("AWS_PROFILE", "default")]))
    return boto3.Session(c["AccessKeyId"], c["SecretAccessKey"], c.get("SessionToken"), region_name=os.environ.get("AWS_REGION", "us-east-1"))


def main(what: str, *more: str) -> None:
    if what == "build":
        OUT.mkdir(exist_ok=True)
        (OUT / "plugin.zip").write_bytes(build_plugin(next_version(None)))
        (OUT / "housekeeping.zip").write_bytes(build_housekeeping(next_version(None)))
        return
    made = {k: v["value"] for k, v in json.loads(subprocess.check_output(["terraform", "output", "-json"], cwd=ROOT / "Infrastructure" / "envs" / "prod")).items()}
    r = Release(session(), made)
    if what == "back":
        r.back("--before-engine" in more)
    else:
        getattr(r, what)()
    if what in ("test", "live", "back"):
        r.status()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("build", "test", "live", "back", "status", "announce", "sample", "prepare") or sys.argv[2:] not in ([], ["--before-engine"]):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
