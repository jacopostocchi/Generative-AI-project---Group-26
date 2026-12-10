"""Block 2, first half: call the memory tools over MCP. TODO 6.

    python mcp_server.py &          # in one terminal
    PORT=8001 python mcp_server.py & # and a second instance
    python 01_mcp_client.py

Three things happen here and the third is the one to watch.
"""

from __future__ import annotations

import asyncio

from mcp.client import Client

SUBJECT = "A. Muller"


def text_of(result) -> str:
    content = getattr(result, "content", result)
    if isinstance(content, list) and content:
        return getattr(content[0], "text", str(content[0]))
    return str(content)


async def call(port: int, tool: str, **args):
    async with Client(f"http://127.0.0.1:{port}/mcp") as client:
        return await client.call_tool(tool, args)


async def main() -> int:
    # 1. Connect to :8000 and print the tool catalog
    print("--- Step 1: Tool Catalog (Port 8000) ---")
    async with Client("http://127.0.0.1:8000/mcp") as client:
        # A seconda della versione esatta dell'SDK v2, il metodo potrebbe chiamarsi list_tools()
        catalog = await client.list_tools()
        print(catalog)

    # 2. Call open_case and then remember on :8000
    print("\n--- Step 2: Open case and remember (Port 8000) ---")
    
    # Apriamo il caso e otteniamo l'handle
    case_res = await call(8000, "open_case", subject=SUBJECT)
    handle = text_of(case_res)
    print(f"Minted handle: {handle}")
    
    # Salviamo un fatto
    fact_text = "The subject attended Université du Luxembourg."
    fact_res = await call(8000, "remember", subject=SUBJECT, kind="semantic", fact=fact_text)
    print(f"Fact stored with ID: {text_of(fact_res)}")

    # 3. Redeem the SAME handle on :8001, the second instance, and recall from it
    print("\n--- Step 3: Redeem handle and recall (Port 8001) ---")
    
    # Verifichiamo a chi appartiene l'handle sul SECONDO server
    subject_res = await call(8001, "case_subject", handle=handle)
    recovered_subject = text_of(subject_res)
    print(f"Server 8001 confirms handle belongs to: {recovered_subject}")
    
    # Effettuiamo una ricerca sul SECONDO server
    recall_res = await call(8001, "recall", subject=recovered_subject, query="Université", k=3)
    print(f"Server 8001 recall results: {text_of(recall_res)}")

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
