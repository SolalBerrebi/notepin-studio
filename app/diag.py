"""Diagnostic Plaud : affiche les outils exposés et les réponses brutes.

Lancer :  .venv/bin/python -m app.diag
Le résultat est aussi écrit dans data/diag.txt.
"""

from __future__ import annotations

import asyncio
import json
import time
import traceback

from . import plaud, settings

OUT: list[str] = []


def say(*parts) -> None:
    line = " ".join(str(p) for p in parts)
    print(line, flush=True)
    OUT.append(line)


async def raw(c, tool: str, args: dict) -> None:
    say(f"\n=== {tool} {json.dumps(args)}")
    try:
        res = await c.s.call_tool(tool, args)
        say("isError:", getattr(res, "isError", None))
        sc = getattr(res, "structuredContent", None)
        if sc is not None:
            say("structuredContent:", json.dumps(sc, ensure_ascii=False)[:2500])
        for item in getattr(res, "content", []) or []:
            say(f"content[{getattr(item, 'type', '?')}]:", (getattr(item, "text", "") or "")[:2500])
    except Exception:
        say("EXCEPTION:", traceback.format_exc()[-1500:])


async def main() -> None:
    try:
        import mcp
        say("mcp sdk:", getattr(mcp, "__version__", "?"))
    except Exception:
        pass
    t = time.time()
    async with plaud.session() as c:
        say("tools:", sorted(c.tools), "| v2:", c.v2)
        await raw(c, "get_current_user", {})
        since = int((time.time() - 30 * 86400) * 1000)
        if "list_recordings" in c.tools:
            await raw(c, "list_recordings", {"limit": 10})
            await raw(c, "list_recordings", {"limit": 10, "start_date": since})
        if "list_files" in c.tools:
            await raw(c, "list_files", {"page": 1, "page_size": 10})
            await raw(c, "list_files", {"page": 1, "page_size": 10,
                                        "date_from": time.strftime("%Y-%m-%d", time.localtime(since / 1000))})
        say("\n=== parsed by Notepin Studio")
        try:
            recs = await c.list_recordings(since_ms=since)
            say(f"{len(recs)} enregistrement(s):", json.dumps(recs[:3], ensure_ascii=False))
        except Exception as e:
            say("ERREUR:", repr(e))
    say(f"\n({time.time() - t:.1f} s)")
    (settings.DATA / "diag.txt").write_text("\n".join(OUT), "utf-8")
    print(f"\nÉcrit dans {settings.DATA / 'diag.txt'}")


if __name__ == "__main__":
    asyncio.run(main())
