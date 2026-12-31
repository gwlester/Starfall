"""Infrastructure/scripts/release.py on moto: the test site first, then the very same code and pages on the live site, and back again."""
import importlib.util
import io
import json
import os
import zipfile
from pathlib import Path

import pytest

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")

pytestmark = pytest.mark.skipif(os.environ.get("STARFALL_TEST_STORAGE") == "dynamo", reason="the same with every storage: once is enough")
ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location("release", ROOT / "Infrastructure" / "scripts" / "release.py")
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


def zipped(text: str, version: str | None = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr(zipfile.ZipInfo("a.py"), text)
        if version:
            z.writestr(zipfile.ZipInfo("version.txt"), version)
    return out.getvalue()


def client(folder: Path, n: int) -> Path:
    """A built client, version n."""
    for name, text in {"200.html": f"page {n}", "_app/version.json": str(n), f"_app/immutable/{n}.js": str(n), "icon.svg": "<svg/>", f"only{n}.txt": "x"}.items():
        f = folder / str(n) / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    return folder / str(n)


@pytest.fixture
def aws(monkeypatch, tmp_path):
    for k, v in {"AWS_ACCESS_KEY_ID": "x", "AWS_SECRET_ACCESS_KEY": "x", "AWS_DEFAULT_REGION": "us-east-1"}.items():
        monkeypatch.setenv(k, v)
    with moto.mock_aws():
        s = boto3.Session(region_name="us-east-1")
        role = s.client("iam").create_role(RoleName="r", AssumeRolePolicyDocument="{}")["Role"]["Arn"]
        lam, s3 = s.client("lambda"), s.client("s3")
        for name in ("starfall", "starfall-plugin", "starfall-test", "starfall-test-plugin"):                 # as Terraform makes them
            lam.create_function(FunctionName=name, Runtime="python3.13", Role=role, Handler="a.b", Code={"ZipFile": zipped("old " + name)})
            lam.create_alias(FunctionName=name, Name="live", FunctionVersion="$LATEST")
        s3.create_bucket(Bucket="site")
        for f in client(tmp_path, 1).rglob("*"):                                                             # the pages of before, at the top
            if f.is_file():
                s3.put_object(Bucket="site", Key=str(f.relative_to(tmp_path / "1")), Body=f.read_bytes())
        r = release.Release(s, {"site_bucket": "site", "distribution_id": "L", "test_distribution_id": "T", "test_site": "https://test", "table": "a", "test_table": "b"})
        r.fresh = []
        monkeypatch.setattr(r, "_fresh", r.fresh.append)
        monkeypatch.setattr(release, "build_plugin", lambda version: zipped("new plugin"))
        monkeypatch.setattr(release, "build_housekeeping", lambda version: zipped("new housekeeping"))
        monkeypatch.setattr(release, "build_pages", lambda version: client(tmp_path, 2))
        packages = {"starfall-test": "new housekeeping", "starfall-test-plugin": "new plugin"}
        monkeypatch.setattr(release.Function, "code", lambda self: zipped(packages.get(self.name, "old")))
        r.asked = []
        monkeypatch.setattr(release.Function, "ask", lambda self, v, e: r.asked.append((self.name, v, self.used()["FunctionVersion"], e)) or {})
        r.page = lambda folder: s3.get_object(Bucket="site", Key=folder + "200.html")["Body"].read().decode()
        yield r


def versions(r, stage="live"):
    return {k: f.used()["FunctionVersion"] for k, f in r.f[stage].items()}


def test_test_live_and_back(aws):
    r, old = aws, {k: f.sha() for k, f in aws.f["live"].items()}
    r.prepare()
    assert r.page("live/") == "page 1" and r.pages.names("live/") == {"200.html", "_app/version.json", "icon.svg", "only1.txt"}
    r.test()
    assert r.page("test/") == "page 2" and r.page("live/") == "page 1" and {k: f.sha() for k, f in r.f["live"].items()} == old and r.fresh == ["test"]
    r.asked.clear()
    r.live()
    assert [(n, v, used) for n, v, used, _ in r.asked] == [("starfall-plugin", "2", "1"), ("starfall", "2", "1")]             # both checked while the old ones are in use
    assert r.page("live/") == "page 2" and r.page("before/") == "page 1" and r.pages.names("live/") == {"200.html", "_app/version.json", "icon.svg", "only2.txt"}
    assert r.pages.names("_app/immutable/") == {"1.js", "2.js"}                                              # a page that is still open finds its parts
    assert [f.sha() for f in r.f["live"].values()] == [f.sha() for f in r.f["test"].values()] and versions(r) == {"plugin": "2", "housekeeping": "2"}
    r.back(before_engine=True)
    assert r.page("live/") == "page 1" and {k: f.sha() for k, f in r.f["live"].items()} == old
    assert r.asked[-1] == ("starfall", "2", "1", {"starfall": "put_back_old"})                               # done by the new version, once the old one is in use
    r.back()
    assert r.page("live/") == "page 2" and versions(r) == {"plugin": "2", "housekeeping": "2"}
    r.status()


KEY = "0123456789abcdef" * 2


def test_search_engines_hear_about_the_public_pages_that_changed(aws, monkeypatch, tmp_path, capsys):
    site, told = "https://new.example", []

    def pages(n: int, **said) -> None:
        at = client(tmp_path / "p", n)
        for name, text in said.items():
            (at / f"{name}.html").write_text(f'<title>{name}</title><meta name="description" content="About {name}"><script src="/{n}.js">x{n}</script><p class="s{n}">{text}</p>')
        (at / "sitemap.xml").write_text("".join(f"<url><loc>{site}/{'' if name == 'index' else name}</loc></url>" for name in said))
        (at / f"{KEY}.txt").write_text(KEY)
        monkeypatch.setattr(release, "build_pages", lambda version: at)
        aws.test()
    monkeypatch.setattr(release, "announce", lambda key, urls: told.append((key, urls)))
    aws.prepare()
    pages(2, index="Hello", how="Rules")
    assert told == []                                                                                        # never about the test site
    aws.live()
    assert told.pop() == (KEY, [f"{site}/", f"{site}/how"])
    pages(3, index="Hello", how="Rules")                                                                     # other scripts, the same words
    aws.live()
    assert told == [] and "no public page has changed" in capsys.readouterr().out
    pages(4, index="Hello", how="Rules, better", more="New")
    aws.live()
    assert told.pop() == (KEY, [f"{site}/how", f"{site}/more"])
    aws.back()
    assert told.pop() == (KEY, [f"{site}/how", f"{site}/more"])                                              # (one is gone: they should know that too)
    aws.announce()
    assert told.pop() == (KEY, [f"{site}/", f"{site}/how"])


def test_what_search_engines_are_told_and_that_their_answer_stops_nothing(monkeypatch, capsys):
    asked = []

    class Answer(io.BytesIO):
        status = 202
    monkeypatch.setattr(release.urllib.request, "urlopen", lambda q, timeout: asked.append(q) or Answer())
    release.announce(KEY, ["https://new.example/", "https://new.example/how"])
    assert asked[0].full_url == "https://api.indexnow.org/indexnow" and "answer 202" in capsys.readouterr().out
    assert json.loads(asked[0].data) == {"host": "new.example", "key": KEY, "keyLocation": f"https://new.example/{KEY}.txt", "urlList": ["https://new.example/", "https://new.example/how"]}

    def no(q, timeout):
        raise OSError("no network")
    monkeypatch.setattr(release.urllib.request, "urlopen", no)
    release.announce(KEY, ["https://new.example/"])
    assert "could not be told (no network)" in capsys.readouterr().out


def test_the_site_has_a_key_for_search_engines():
    keys = [f for f in (ROOT / "Client" / "static").glob("*.txt") if len(f.stem) == 32]
    assert len(keys) == 1 and keys[0].read_text() == keys[0].stem


def test_versions_count_the_releases_of_a_day(aws, monkeypatch, tmp_path):
    assert release.next_version(None, "20270101") == release.next_version("20261231.0007", "20270101") == "20270101.0001"
    assert release.next_version("20270101.0009", "20270101") == "20270101.0010"
    text, stored = {"starfall-test-plugin": "p", "starfall-test": "h", "pages": 5}, {}

    def pages(version):
        at = client(tmp_path / "v", text["pages"])
        (at / "version.txt").write_text(version)
        return at
    monkeypatch.setattr(release, "build_plugin", lambda v: zipped(text["starfall-test-plugin"], v))
    monkeypatch.setattr(release, "build_housekeeping", lambda v: zipped(text["starfall-test"], v))
    monkeypatch.setattr(release, "build_pages", pages)
    add = release.Function.add
    monkeypatch.setattr(release.Function, "code", lambda self: stored.get(self.name, zipped("before versions")))
    monkeypatch.setattr(release.Function, "add", lambda self, c: stored.update({self.name: c}) or add(self, c))

    def now():
        aws.test()
        return [int(v[9:]) for v in (aws.pages.version("test/"), *(release.version_in(stored[n]) for n in ("starfall-test", "starfall-test-plugin")))]
    assert now() == [1, 1, 1]
    text["starfall-test-plugin"] = "p2"
    assert now() == [1, 1, 2]                                                                                # only what has changed counts on
    text["pages"] = 6
    assert now() == [2, 1, 2] == now()


def test_what_fails_its_check_is_never_used(aws, monkeypatch):
    r = aws
    r.prepare(), r.test()
    old = {k: f.sha() for k, f in r.f["live"].items()}

    def ask(self, v, e):
        if self.name == "starfall":
            raise SystemExit("does not work")
        return {}
    monkeypatch.setattr(release.Function, "ask", ask)
    with pytest.raises(SystemExit):
        r.live()
    assert {k: f.sha() for k, f in r.f["live"].items()} == old and r.page("live/") == "page 1" and not r.pages.names("before/")
    with pytest.raises(SystemExit, match="no version before"):
        r.back()
    assert r.page("live/") == "page 1"


def test_pages_that_are_not_a_client_are_refused(aws, tmp_path):
    aws.prepare()
    (tmp_path / "empty").mkdir()
    with pytest.raises(SystemExit, match="not a built client"):
        aws.pages.upload(tmp_path / "empty", "live/")
    assert aws.page("live/") == "page 1"


def test_a_sample_holds_games_but_no_people(aws):
    from app.dynamo import DynamoStorage, create_table
    res = boto3.resource("dynamodb")
    create_table(res, "a"), create_table(res, "b")
    live, test = DynamoStorage("a", res), DynamoStorage("b", res)
    live.put_user({"name": "ann", "email": "ann@example.com", "last_seen": 1, "roles": []})
    live.put_game({"id": "g1", "meta": {"status": "running", "seats": []}, "body": {"state": {"turn": 3}}})
    live.add_chat("g1", {"text": "psst"})
    aws.sample()
    assert test.get_game("g1")["body"] == {"state": {"turn": 3}} and test.list_users() == [] and test.list_chat("g1") == []


def test_the_packages(tmp_path, monkeypatch):
    (tmp_path / "gamekit").mkdir()
    (tmp_path / "gamekit" / "engine.py").write_text("x = 1")
    monkeypatch.setattr(release, "ENGINE", tmp_path)
    code = release.build_plugin("20270101.0001")
    names = zipfile.ZipFile(io.BytesIO(code)).namelist()
    assert "gamekit/engine.py" in names and "starfall/plugin.py" in names and "starfall/pack/game.json" in names and release.build_plugin("20270101.0001") == code and release.version_in(code) == "20270101.0001"
    assert all(i.external_attr >> 16 == 0o644 for i in zipfile.ZipFile(io.BytesIO(code)).infolist())
    monkeypatch.setattr(release, "ENGINE", tmp_path / "none")
    with pytest.raises(SystemExit, match="KNG_ENGINE_DIR"):
        release.build_plugin("20270101.0001")


@pytest.mark.skipif(os.system("command -v node >/dev/null") != 0, reason="needs Node.js")
def test_which_file_an_address_means():
    import subprocess
    code = (ROOT / "Infrastructure/modules/site/spa.js").read_text().replace("${folder}", "test")
    known = json.loads((ROOT / "Client/src/lib/addresses.json").read_text())
    code = code.replace("${app}", json.dumps(known["app"])).replace("${guides}", json.dumps(known["guides"]))
    code = code.replace("${former}", '["old.example"]').replace("${domain}", "new.example")
    assert "${" not in code and len(code) < 10_000                               # (CloudFront takes no more)
    ask = ["/", "/games/abc", "/_app/version.json", "/_app/immutable/x.js", "/icon.svg", "/service-worker.js", "/how-to-play", "/how-to-play/battles/",
           "/nothing", "/how-to-play/nothing", "/how-to-play/battles/x"]
    out = subprocess.run(["node", "-e", code + f"\nconsole.log(JSON.stringify({json.dumps(ask)}.map(u => {{ const r = handler({{request: {{uri: u}}}}); return r.uri || r.statusCode; }})))"], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == ["/test/index.html", "/test/200.html", "/test/_app/version.json", "/_app/immutable/x.js", "/test/icon.svg", "/test/service-worker.js",
                                      "/test/how-to-play.html", "/test/how-to-play/battles.html", 404, 404, 404]
    moved = {"uri": "/games/abc", "headers": {"host": {"value": "Old.example"}}}
    out = subprocess.run(["node", "-e", code + f"\nconst r = {json.dumps(moved)}; r.rawQueryString = () => 'a=1&b=%20'; const m = handler({{request: r}}); console.log(m.statusCode, m.headers.location.value)"],
                         capture_output=True, text=True, check=True)
    assert out.stdout.split() == ["301", "https://new.example/games/abc?a=1&b=%20"]
