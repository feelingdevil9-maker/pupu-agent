"""Capture genuine live backend snapshots into frontend/src/data/staticDemoBundle.json.

Runs the full 5-layer agent pipeline in an isolated in-memory sandbox (zero
mutations to user_memory.json / session_state.json on disk) so the static GitHub
Pages & standalone HTML builds render authentic, verifiable product & strategy
outputs across triggers, example scenarios, and gift modes.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend.config import llm_config  # noqa: E402
from backend.engine import agent_pipeline  # noqa: E402
from backend.schemas import ChatRequest, ProductSKU, SessionState  # noqa: E402
from backend.storage.memory_store import default_memory  # noqa: E402


async def capture_one(
    key: str,
    message: str,
    mode: str,
    trigger_type: str | None,
    catalog: list[ProductSKU],
    config: dict,
) -> tuple[str, dict, dict]:
    mem = default_memory()
    req = ChatRequest(
        message=message,
        mode=mode,
        trigger_type=trigger_type,
        session_id=f"static-{key.replace(':', '-')}",
    )
    raw = await agent_pipeline.run_turn(req, mem, catalog, config)
    mem_dump = mem.model_dump()
    return key, raw.model_dump(), mem_dump


async def main() -> None:
    catalog_raw = json.loads((ROOT / "backend/data/catalog.json").read_text(encoding="utf-8"))
    catalog = [ProductSKU.model_validate(p) for p in catalog_raw]
    scenarios = json.loads((ROOT / "backend/data/scenarios.json").read_text(encoding="utf-8"))
    config = llm_config()

    # Isolate all state writes in memory so disk user_memory / session_state stay untouched.
    mem_sessions: dict[str, SessionState] = {}

    def fake_read_session(sid: str) -> SessionState:
        return mem_sessions.setdefault(sid, SessionState(session_id=sid)).model_copy(deep=True)

    def fake_write_session(s: SessionState) -> None:
        mem_sessions[s.session_id] = s.model_copy(deep=True)

    agent_pipeline.write_memory = lambda m: m  # type: ignore[assignment]
    agent_pipeline.read_session = fake_read_session  # type: ignore[assignment]
    agent_pipeline.write_session = fake_write_session  # type: ignore[assignment]
    agent_pipeline.remember_turn = lambda *args, **kwargs: False  # type: ignore[assignment]

    cases: list[dict] = []
    for t in scenarios["triggers"]:
        mode = "gift:mom" if t["id"] == "birthday" else "self"
        cases.append({
            "key": f"trigger:{t['id']}",
            "mode": mode,
            "trigger_type": t["id"],
            "message": t["message"],
            "keywords": [t["title"], t["subtitle"], *(
                ["换季", "紧绷", "不花钱"] if t["id"] == "season" else
                ["视黄醇", "水杨酸", "早C晚A", "叠加"] if t["id"] == "seeding" else
                ["妈妈", "生日", "600", "抗老", "礼盒"] if t["id"] == "birthday" else
                ["会员节", "常购", "专柜", "官旗"]
            )],
        })

    for idx, (label, msg) in enumerate(zip(scenarios["example_labels"], scenarios["examples"])):
        cases.append({
            "key": f"example:{idx}",
            "mode": "self",
            "trigger_type": None,
            "message": msg,
            "keywords": [label, *(
                ["猛药", "水军", "直播", "焕肤"] if "猛药" in label else
                ["整套", "500", "洁面", "精华", "面霜", "配齐"] if "整套" in label else
                ["300", "面霜", "混油", "修护", "国货", "闷痘"] if "面霜" in label else
                ["防晒", "粉底", "搓泥", "安热沙"] if "搓泥" in label else
                ["娇韵诗", "弹簧霜", "月光宝瓶", "买一送一", "尊享"] if "尊享" in label else
                ["光子嫩肤", "医美", "200", "修护", "干敏"]
            )],
        })

    bonus = [
        {
            "key": "extra:budget500_antiaging",
            "mode": "self",
            "trigger_type": None,
            "message": "预算500以内想买一瓶抗老面霜，帮我挑挑靠谱不踩雷的。",
            "keywords": ["500", "抗老", "面霜", "预算", "娇兰"],
        },
        {
            "key": "extra:gift_bestie",
            "mode": "gift:bestie",
            "trigger_type": None,
            "message": "给闺蜜选个400元左右的贴心礼物，她平时用菌菇水、DW粉底液和蒂普提克谭道。",
            "keywords": ["闺蜜", "400", "礼物", "送礼", "谭道", "菌菇水"],
        },
        {
            "key": "extra:feedback_negative",
            "mode": "self",
            "trigger_type": None,
            "message": "模拟收货3天反馈：理肤泉 B5积雪草舒缓乳（编号 SKU-019），有点不舒服：护肤闷痘/底妆搓泥/香水晕香，请按产品类别先教我补救并记入黑榜。",
            "keywords": ["模拟收货3天反馈", "有点不舒服", "黑榜", "补救"],
        },
        {
            "key": "extra:feedback_positive",
            "mode": "self",
            "trigger_type": None,
            "message": "模拟收货3天反馈：理肤泉 B5积雪草舒缓乳（编号 SKU-019），很服帖，想记入红榜。",
            "keywords": ["模拟收货3天反馈", "很服帖", "红榜"],
        },
    ]
    cases.extend(bonus)

    sem = asyncio.Semaphore(4)

    async def bounded_run(c: dict) -> dict:
        async with sem:
            key, resp, mem_dump = await capture_one(
                c["key"], c["message"], c["mode"], c["trigger_type"], catalog, config
            )
            print(f"Captured {key} (degraded={resp['strategy_telemetry']['eval_metrics']['degraded_fallback_used']}, tokens={resp['strategy_telemetry']['token_usage']['total_tokens']})")
            return {**c, "response": resp, "updated_memory": mem_dump}

    captured = await asyncio.gather(*(bounded_run(c) for c in cases))

    # Keep catalog compact yet complete for SidebarMemory dropdown + every referenced SKU
    referenced_ids: set[str] = set()
    base_mem = default_memory().model_dump()
    for v in base_mem.get("vanity_items", []):
        if v.get("sku_id"):
            referenced_ids.add(v["sku_id"])
    for gp in base_mem.get("gift_profiles", []):
        for v in gp.get("vanity_items", []):
            if v.get("sku_id"):
                referenced_ids.add(v["sku_id"])
    for item in captured:
        resp = item["response"]
        for p in resp.get("recommended_items") or []:
            referenced_ids.add(p["id"])
        if resp.get("companion_item"):
            referenced_ids.add(resp["companion_item"]["id"])
        if resp.get("budget_bundle_card"):
            for p in resp["budget_bundle_card"].get("items") or []:
                referenced_ids.add(p["id"])

    curated_catalog = []
    seen: set[str] = set()
    for p in catalog_raw:
        if p["id"] in referenced_ids or p.get("is_hero_sku") or (
            any("\u4e00" <= ch <= "\u9fff" for ch in p["name"]) and len(curated_catalog) < 90
        ):
            if p["id"] not in seen:
                # Trim bulky review_samples inside sidebar catalog choices to keep static HTML lean
                compact = {**p, "review_samples": p.get("review_samples", [])[:2]}
                curated_catalog.append(compact)
                seen.add(p["id"])

    bundle = {
        "state": {
            "memory": base_mem,
            "feed_signals": {"stop_feed_signal": False, "reason": "静态演示初始化状态"},
            "catalog": curated_catalog,
            "scenarios": scenarios,
            "llm_defaults": {k: v for k, v in config.items() if k != "api_key"},
            "llm_configured": True,
            "data_notice": "纯静态演示版（内含真实系统运行抓包快照 · 1,500款策略沙盘档案；如需自由提问实时大模型推理请拉取仓库运行 ./start.sh）。",
        },
        "turns": captured,
    }

    out_path = ROOT / "frontend/src/data/staticDemoBundle.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_kb = out_path.stat().st_size // 1024
    print(f"Wrote {out_path} ({size_kb} KB, {len(captured)} scenarios, {len(curated_catalog)} catalog SKUs)")


if __name__ == "__main__":
    asyncio.run(main())
