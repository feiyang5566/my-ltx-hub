"""命令行入口：init / sync / serve / export / stats。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import db, export
from .config import Settings
from .sync import SyncEngine, stats_snapshot


def cmd_init(settings: Settings, args) -> int:
    conn = db.connect(settings.db_path)
    conn.close()
    print(f"DB 初始化完成: {settings.db_path}")
    return 0


def cmd_sync(settings: Settings, args) -> int:
    eng = SyncEngine(settings)

    def progress(stats, code):
        print(f"  progress processed={stats['processed']} new={stats['new']} updated={stats['updated']} "
              f"unchanged={stats['unchanged']} failed={stats['failed']} last={code}", flush=True)

    res = eng.run(args.kind, max_items=(args.max_items if args.max_items > 0 else None), progress=progress)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


def cmd_serve(settings: Settings, args) -> int:
    import threading
    from . import web
    stop = threading.Event()
    if settings.auto_sync_interval > 0 and not args.no_auto:
        threading.Thread(target=web.auto_sync_loop, args=(settings, stop), daemon=True).start()
    web.serve(settings, host=args.host, port=args.port)
    return 0


def cmd_export(settings: Settings, args) -> int:
    conn = db.connect(settings.db_path)
    try:
        if args.format == "csv":
            text = export.export_csv_text(conn, status=args.status or None, since=args.since or None,
                                          q=args.q or None, limit=args.limit or None)
        else:
            text = json.dumps(export.export_json(conn, status=args.status or None,
                                                 since=args.since or None, q=args.q or None,
                                                 limit=args.limit or None), ensure_ascii=False, indent=1)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"导出完成: {args.out} ({len(text)} chars)")
        else:
            print(text)
    finally:
        conn.close()
    return 0


def cmd_stats(settings: Settings, args) -> int:
    print(json.dumps(stats_snapshot(settings.db_path), ensure_ascii=False, indent=1))
    return 0


def cmd_claim(settings: Settings, args) -> int:
    from . import links
    conn = db.connect(settings.db_path)
    try:
        codes = [c.strip().upper() for c in (args.codes or "").split(",") if c.strip()]
        if args.code_file:
            codes += [l.strip().upper() for l in Path(args.code_file).read_text(encoding="utf-8").splitlines()
                      if l.strip() and not l.strip().startswith("#")]
        if not codes and args.limit > 0:
            order = {"score": "m.score DESC, m.code", "date": "m.date DESC, m.code", "code": "m.code"}[args.sort]
            codes = [r[0] for r in conn.execute(
                "SELECT m.code FROM movies m WHERE m.has_link=1 AND NOT EXISTS "
                "(SELECT 1 FROM movie_links l WHERE l.code=m.code) "
                f"ORDER BY {order} LIMIT ?", (args.limit,)).fetchall()]
        if not codes:
            print("没有需要领取的 code")
            return 1
        q = links.get_quota(conn)
        if q is not None and int(q.get("remaining") or 0) <= 0:
            print("站点每日领取配额已用完:", json.dumps(q, ensure_ascii=False))
            return 2
        claimer = links.Claimer(settings, conn)

        def progress(stats, code):
            print(f"  claim requested={stats['requested']} ok={stats['ok']} failed={stats['failed']} last={code}",
                  flush=True)

        res = claimer.claim_many(codes, progress=progress)
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0 if res["failed"] == 0 else 3
    finally:
        conn.close()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ltx_catalog", description="LTX 公开目录采集服务")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init"); p.set_defaults(func=cmd_init)

    p = sub.add_parser("sync")
    p.add_argument("--kind", default="incremental", choices=["incremental", "full", "queue", "api"])
    p.add_argument("--max-items", type=int, default=0, help="处理队列条数上限（0=全部）")
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("serve")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--no-auto", action="store_true")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("export")
    p.add_argument("--format", default="csv", choices=["csv", "json"])
    p.add_argument("--status", default="", choices=["", "ok", "pending"])
    p.add_argument("--since", default="")
    p.add_argument("--q", default="")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--out", default="")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("stats"); p.set_defaults(func=cmd_stats)

    p = sub.add_parser("claim", help="领取磁力/ed2k 链接（消耗站点每日配额）")
    p.add_argument("--codes", default="", help="逗号分隔的 code 列表")
    p.add_argument("--code-file", default="", help="每行一个 code 的文本文件")
    p.add_argument("--limit", type=int, default=0, help="自动挑选未领取(has_link=1)的条数")
    p.add_argument("--sort", default="score", choices=["score", "date", "code"])
    p.set_defaults(func=cmd_claim)
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings()
    return args.func(settings, args)


if __name__ == "__main__":
    raise SystemExit(main())
