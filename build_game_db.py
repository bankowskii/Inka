"""Compile the versioned INKA game catalog into SQLite and a static read API."""
import argparse
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))
def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

def build(out):
    out.mkdir(parents=True, exist_ok=True)
    rules = read("game-rules.json")
    research = read("research.json")
    catalog = {str(k): dict(v) for k,v in rules.pop("itemSeed").items()}
    for k,v in read("items.json").items():
        catalog.setdefault(str(k), {}).update({a:b for a,b in v.items() if b is not None})
    bis = rules.pop("bis")
    db = out / "game-db.sqlite"
    if db.exists(): db.unlink()
    with sqlite3.connect(db) as con:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript("""
        CREATE TABLE vendors(key TEXT PRIMARY KEY, payload TEXT NOT NULL CHECK(json_valid(payload)));
        CREATE TABLE battlegrounds(key TEXT PRIMARY KEY, payload TEXT NOT NULL CHECK(json_valid(payload)));
        CREATE TABLE items(key TEXT PRIMARY KEY, item_id INTEGER UNIQUE NOT NULL, vendor_key TEXT REFERENCES vendors(key), bg_key TEXT REFERENCES battlegrounds(key), payload TEXT NOT NULL CHECK(json_valid(payload)));
        CREATE TABLE item_metadata(item_id INTEGER PRIMARY KEY, payload TEXT NOT NULL CHECK(json_valid(payload)));
        CREATE TABLE rules(key TEXT PRIMARY KEY, payload TEXT NOT NULL CHECK(json_valid(payload)));
        CREATE TABLE bis_items(item_id INTEGER PRIMARY KEY, payload TEXT NOT NULL CHECK(json_valid(payload)));
        CREATE TABLE sources(key TEXT PRIMARY KEY, payload TEXT NOT NULL CHECK(json_valid(payload)));
        """)
        con.executemany("INSERT INTO vendors VALUES (?,?)", [(k,dump(v)) for k,v in research["vendors"].items()])
        con.executemany("INSERT INTO battlegrounds VALUES (?,?)", [(b["id"],dump(b)) for b in research["bgs"]])
        con.executemany("INSERT INTO items VALUES (?,?,?,?,?)", [(x["key"],x["id"],x.get("vendor"),x.get("bg"),dump(x)) for x in research["items"]])
        con.executemany("INSERT INTO item_metadata VALUES (?,?)", [(int(k),dump(v)) for k,v in catalog.items()])
        con.executemany("INSERT INTO rules VALUES (?,?)", [(k,dump(v)) for k,v in rules.items()])
        con.executemany("INSERT INTO bis_items VALUES (?,?)", [(x["id"],dump(x)) for x in bis["items"]])
        con.execute("INSERT INTO sources VALUES (?,?)", ("research",dump(research.get("sources",[]))))
        con.execute("INSERT INTO sources VALUES (?,?)", ("bis",dump({k:v for k,v in bis.items() if k!="items"})))
        assert con.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        def obj(table):
            return {str(k):json.loads(v) for k,v in con.execute(f"SELECT key,payload FROM {table} ORDER BY rowid")}
        def rows(table):
            return [json.loads(v) for v, in con.execute(f"SELECT payload FROM {table} ORDER BY rowid")]
        game = {"schema":1,"research":{"items":rows("items"),"vendors":obj("vendors"),"bgs":rows("battlegrounds"),"sources":obj("sources")["research"]},"rules":obj("rules"),"catalog":{str(k):json.loads(v) for k,v in con.execute("SELECT item_id,payload FROM item_metadata")},"bis":{**obj("sources")["bis"],"items":rows("bis_items")}}
        assert len(game["research"]["items"])==len(research["items"])
        assert set(game["rules"]["farm"]["battlegrounds"])=={b["id"] for b in research["bgs"]}
    payload=dump(game)
    (out/"game-db.json").write_text(payload,encoding="utf-8")
    (out/"game-db.js").write_text("window.INKA_DB="+payload.replace("</","<\\/")+";\n",encoding="utf-8")
    print(f"INKA database: {len(game['research']['items'])} purchase items, {len(game['catalog'])} metadata rows, {len(game['bis']['items'])} BiS entries")
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=ROOT/"public")
    build(parser.parse_args().output)
