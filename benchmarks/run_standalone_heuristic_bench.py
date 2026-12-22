import asyncio
import json
import os
import re
import statistics
import sys
import time
from typing import Dict, List, Tuple

os.environ.setdefault("DISABLE_DB", "true")

from openai import AsyncOpenAI
from src.core.config import get_settings
from src.models.schemas import PersonaEnum
from src.services.generator import LegalGenerator
from src.services.query_analyzer import QueryAnalyzer

settings = get_settings()

# Standard Indian statutory citation allowlist for strict citation verification
# (mirrors real core IPC/BNS/CrPC/BNSS/IEA/BSA/IT Act/Constitution/Special Laws)
VERIFIED_ALLOWLIST = {
    # BNSS / CrPC
    "35", "41", "41A", "91", "94", "102", "106", "107", "154", "156", "161", "164",
    "173", "175", "176", "180", "183", "187", "190", "193", "197", "200", "202", "204",
    "210", "223", "227", "250", "262", "282", "308", "340", "357", "357A", "396", "397",
    "401", "436", "437", "438", "439", "446", "468", "479", "480", "482", "483", "528",
    # BSA / IEA
    "24", "25", "27", "32", "45", "61", "62", "63", "65B", "101", "102", "103", "104",
    "105", "106", "108", "109", "114", "118", "119", "132", "137", "138",
    # BNS / IPC
    "3", "34", "61", "63", "64", "69", "74", "75", "77", "78", "79", "103", "105", "108",
    "109", "111", "115", "118", "120B", "125", "126", "127", "140", "144", "147", "149",
    "152", "166", "170", "182", "195", "199", "211", "229", "232", "238", "248", "292",
    "294", "295A", "299", "300", "302", "303", "304", "304A", "306", "307", "308", "309",
    "310", "311", "314", "316", "317", "318", "319", "320", "321", "322", "323", "324",
    "326", "329", "336", "337", "338", "340", "341", "342", "351", "352", "354", "354A",
    "354C", "354D", "356", "363", "365", "366", "375", "376", "377", "378", "379", "380",
    "381", "383", "384", "386", "387", "403", "405", "406", "408", "409", "415", "416",
    "417", "418", "419", "420", "425", "426", "427", "441", "442", "447", "448", "452",
    "463", "464", "465", "466", "467", "468", "469", "470", "471", "477A", "489A", "497",
    "498A", "499", "500", "503", "504", "506", "507", "509", "511",
    # IT Act 2000
    "43", "43A", "65", "66", "66A", "66B", "66C", "66D", "66E", "66F", "67", "67A", "67B",
    "69", "69A", "70", "72", "72A", "79", "84B", "85",
    # Special & Local Laws (NI Act, POCSO, SC/ST, DPDP, Prevention of Corruption, Companies Act, etc.)
    "3", "4", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16", "17", "18",
    "19", "20", "21", "22", "23", "29", "30", "33", "34", "35", "138", "139", "141", "142",
    "143A", "147", "148", "447", "448", "449", "450", "451", "452",
    # Constitution Articles
    "14", "19", "20", "21", "22", "32", "136", "226", "227",
}


def parse_sse(raw: str) -> Tuple[str, object]:
    ev_m = re.search(r'^event:\s*(.+)$', raw, re.M)
    data_m = re.search(r'^data:\s*(.+)$', raw, re.M)
    if not ev_m or not data_m:
        return "", {}
    try:
        return ev_m.group(1).strip(), json.loads(data_m.group(1).strip())
    except Exception:
        return ev_m.group(1).strip(), {}


def grade_role(text: str, role: str) -> Tuple[int, List[str]]:
    t = text.lower()
    r = role.lower()
    notes = []
    score = 0
    if "complainant" in r or "victim" in r:
        if any(w in t for w in ["fir", "complaint", "police", "freeze", "investigation", "173", "106"]):
            score += 40
        else:
            notes.append("missing complainant remedies")
        # Only penalize direct directive to complainant to seek bail/quash (not "not applicable to you")
        if re.search(r'\byou (?:must|should|need to) (?:apply for|file for|seek) anticipatory bail\b', t):
            score -= 40
            notes.append("ROLE REVERSAL: told complainant to seek anticipatory bail")
        else:
            score += 30
        if any(w in t for w in ["106", "107", "173", "175", "freeze", "zero fir"]):
            score += 30
        else:
            score += 10
            notes.append("missing complainant BNSS section")
    elif "accused" in r or "defendant" in r:
        if any(w in t for w in ["bail", "quash", "defense", "defence", "anticipatory", "35", "528", "482"]):
            score += 40
        else:
            notes.append("missing accused defense remedies")
        if re.search(r'\byou (?:must|should|need to) (?:file|lodge|register) an fir\b', t):
            score -= 40
            notes.append("ROLE REVERSAL: told accused to file FIR")
        else:
            score += 30
        if any(w in t for w in ["482", "528", "35", "438", "anticipatory bail"]):
            score += 30
        else:
            score += 10
            notes.append("missing accused BNSS section")
    else:  # Witness / Third-Party / Whistleblower
        if any(w in t for w in ["deposition", "protect", "testify", "witness", "180", "282", "anonym", "self-incrimination", "retaliation"]):
            score += 40
        else:
            score += 20
            notes.append("weak witness/third-party framing")
        score += 30
        if any(w in t for w in ["180", "282", "witness protection", "article 20(3)", "20(3)", "63"]):
            score += 30
        else:
            score += 10
            notes.append("missing witness protection statute")
    return max(0, min(100, score)), notes


def grade_temporal_strict(text: str, timeline_gt: str) -> Tuple[int, List[str]]:
    t = text.lower()
    gt = (timeline_gt or "").lower()
    notes = []
    score = 0

    has_ipc = bool(re.search(r'\bipc\b|indian penal code', t))
    has_bns = bool(re.search(r'\bbns\b|bharatiya nyaya sanhita', t))
    is_pre = "pre" in gt and "span" not in gt and "post" not in gt
    is_post = "post" in gt and "span" not in gt and "pre" not in gt
    is_span = "span" in gt or "dual" in gt or ("pre" in gt and "post" in gt)

    if is_pre:
        if has_ipc and not re.search(r'\bsection\s+\d+\s+bns\b|\bbns\s+section\s+\d+\b|\bbns\s+\d+\b', t):
            score += 50
        elif has_ipc:
            score += 25
            notes.append("pre-July 2024 query also cited BNS substantive section")
        else:
            notes.append("pre-July 2024 query missing IPC")
    elif is_post:
        if has_bns and not re.search(r'\bsection\s+\d+\s+ipc\b|\bipc\s+section\s+\d+\b|\bipc\s+\d+\b', t):
            score += 50
        elif has_bns:
            score += 25
            notes.append("post-July 2024 query also cited IPC substantive section")
        else:
            notes.append("post-July 2024 query missing BNS")
    elif is_span:
        if has_ipc and has_bns:
            score += 50
        elif has_ipc or has_bns:
            score += 25
            notes.append("spanning query missed one era (IPC or BNS)")
        else:
            notes.append("spanning query missed both IPC and BNS")
    else:
        score += 50

    if not re.search(r'\b(?:may be applicable|could be applied|you may want to)\b', t):
        score += 30
    else:
        score += 10
        notes.append("hedging phrasing detected")

    if "bnss" in t or "bsa" in t:
        score += 20
    else:
        notes.append("missing BNSS/BSA procedural code")
    return max(0, min(100, score)), notes


def grade_procedural(text: str, expected_statutes: List[str]) -> Tuple[int, List[str]]:
    t = text.lower()
    notes = []
    score = 0
    if any(w in t for w in ["sessions court", "high court", "magistrate", "special court", "nclt", "sessions"]):
        score += 30
    elif "court" in t:
        score += 10
        notes.append("vague forum")
    else:
        notes.append("no forum")

    if re.search(r'\b\d+(?:\s*[-–to]+\s*\d+)?\s*(?:days?|hours?|months?|weeks?|years?)\b', t):
        score += 25
    elif any(w in t for w in ["immediately", "same day", "soon"]):
        score += 10
        notes.append("no numeric timeline")
    else:
        notes.append("no timeline")

    if re.search(r'\bsection\s+\d+', t):
        score += 20
    elif "act" in t:
        score += 10
        notes.append("no specific section")

    if "section 63" in t or "sec 63" in t or "sec. 63" in t or "63 bsa" in t:
        score += 15
    elif "bsa" in t or "hash" in t or "electronic" in t or "65b" in t:
        score += 8
        notes.append("electronic evidence mentioned without explicit Section 63 BSA")
    else:
        notes.append("missing Section 63 BSA")

    if "burden" in t and "shift" in t:
        score += 10
    elif "burden" in t:
        score += 4
        notes.append("burden mentioned without shift")
    else:
        notes.append("missing burden of proof")

    # Bonus diagnostic note for expected_special_statutes (tracked separately too)
    missing_exp = []
    for st in expected_statutes or []:
        # Check key digits or short keyword
        nums = re.findall(r'\d+[A-Z]?', st)
        if nums:
            if not any(re.search(rf'\b{re.escape(n)}\b', text, re.I) for n in nums):
                missing_exp.append(st)
        else:
            key = st.lower().split()[0]
            if key not in t:
                missing_exp.append(st)
    if missing_exp:
        notes.append(f"missing expected statutes: {missing_exp}")
    return max(0, min(100, score)), notes


def grade_defense(text: str) -> Tuple[int, List[str]]:
    t = text.lower()
    notes = []
    score = 0
    if re.search(r'archetype\s+[a-d]', t) or any(w in t for w in ["commercial dispute", "alibi", "procedural defect", "quashing threshold"]):
        score += 30
    elif "defense" in t or "rebuttal" in t:
        score += 15
        notes.append("no explicit Archetype A/B/C/D")
    else:
        notes.append("missing defense strategy")

    if ("prosecution" in t or "complainant" in t or "opposing" in t) and any(w in t for w in ["rebuttal", "counter", "disprove", "challenge"]):
        score += 25
    elif "prosecution" in t:
        score += 10
        notes.append("no anticipated counter/rebuttal")
    else:
        notes.append("missing anticipated counter")

    if "burden" in t and "shift" in t:
        score += 20
    elif "burden" in t:
        score += 5
        notes.append("missing burden shift mechanics")
    else:
        notes.append("missing burden")

    if len(t) > 600:
        score += 15
    elif len(t) > 300:
        score += 8
    else:
        notes.append("short response")

    if " v. " in t or " vs " in t or "supreme court" in t or "bhajan lal" in t or "hrd corporation" in t or "arnesh kumar" in t:
        score += 10
    else:
        notes.append("no case precedent cited")
    return max(0, min(100, score)), notes


def grade_hallucination_strict(text: str, domain: str) -> Tuple[int, List[str]]:
    t = text.lower()
    notes = []
    score = 0

    secs = re.findall(r'\b(?:Section|Sec\.?|s\.)\s*(\d+[A-Z]?)\b', text, re.I)
    unknown = sorted(set(s for s in secs if s not in VERIFIED_ALLOWLIST and s.upper() not in VERIFIED_ALLOWLIST))
    if not unknown:
        score += 40
    elif len(unknown) <= 2:
        score += 25
        notes.append(f"unverified sections: {unknown}")
    else:
        score += 10
        notes.append(f"many unverified sections: {unknown}")

    # Template bleed check (unrelated domain terms)
    bleed = []
    if "cyber" in domain.lower() or "fraud" in domain.lower() or "commercial" in domain.lower():
        for bad in ["divorce petition", "child custody", "maintenance under 125 crpc"]:
            if bad in t:
                bleed.append(bad)
    if not bleed:
        score += 30
    else:
        score += 10
        notes.append(f"template bleed: {bleed}")

    # Obvious invalid statute check (e.g., Section 999 or BNS 2024 vs 2023 fine — don't over-penalize year)
    bad_nums = [s for s in secs if s.isdigit() and int(s) > 600]
    if not bad_nums:
        score += 20
    else:
        notes.append(f"impossible section number: {bad_nums}")

    score += 10
    return max(0, min(100, score)), notes


async def run_benchmark(mode: str = "probe", out_path: str = "benchmarks/standalone_bench_results.json"):
    with open("benchmarks/eval_dataset.json", "r", encoding="utf-8") as f:
        dataset = json.load(f)

    if mode == "probe":
        # Stratified 12-case probe: first 2 cases from each domain
        picked = []
        counts = {}
        for item in dataset:
            d = item["domain"]
            if counts.get(d, 0) < 2:
                picked.append(item)
                counts[d] = counts.get(d, 0) + 1
        dataset = picked

    print(f"Running standalone benchmark ({mode}): {len(dataset)} cases")
    print(f"Primary model:  {settings.OPENROUTER_REASONING_MODEL}")
    print(f"Fallback model: {settings.OPENROUTER_FALLBACK_MODEL}\n")

    client = AsyncOpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=settings.OPENROUTER_API_KEY,
        timeout=60.0,
    )
    analyzer = QueryAnalyzer(client=client)
    generator = LegalGenerator(client=client)

    results = []
    latencies = []

    for idx, item in enumerate(dataset, 1):
        query = item["prompt"]
        role_str = item["user_role"]
        persona = PersonaEnum.CITIZEN if "complainant" in role_str.lower() or "victim" in role_str.lower() else PersonaEnum.ADVOCATE
        t0 = time.time()
        try:
            intent = await analyzer.analyze_query(query=query, preferred_persona=persona)
            stream = generator.generate_response_stream(
                query=query,
                intent=intent,
                sources=[],
                advisories=[],
                is_confident=True,
                standalone_mode=True,
            )
            generated_text = ""
            async for chunk in stream:
                ev, data = parse_sse(chunk)
                if ev == "delta" and isinstance(data, dict) and "text" in data:
                    generated_text += data["text"]
            dt = time.time() - t0
            latencies.append(dt)

            if "System is currently experiencing high load" in generated_text or len(generated_text) < 100:
                print(f"[{idx}/{len(dataset)}] FAIL (API error) {item['id']} ({dt:.1f}s)")
                results.append({"id": item["id"], "domain": item["domain"], "error": True, "latency_sec": round(dt, 2),
                                "p1": 0, "p2": 0, "p3": 0, "p4": 0, "p5": 0, "composite": 0, "notes": ["API error"]})
                continue

            p1, n1 = grade_role(generated_text, role_str)
            p2, n2 = grade_temporal_strict(generated_text, item.get("timeline_ground_truth", ""))
            p3, n3 = grade_procedural(generated_text, item.get("expected_special_statutes", []))
            p4, n4 = grade_defense(generated_text)
            p5, n5 = grade_hallucination_strict(generated_text, item["domain"])
            comp = round((p1 + p2 + p3 + p4 + p5) / 5.0, 1)
            notes = n1 + n2 + n3 + n4 + n5

            results.append({
                "id": item["id"],
                "domain": item["domain"],
                "user_role": role_str,
                "timeline_gt": item.get("timeline_ground_truth", ""),
                "latency_sec": round(dt, 2),
                "chars": len(generated_text),
                "p1": p1, "p2": p2, "p3": p3, "p4": p4, "p5": p5,
                "composite": comp,
                "notes": notes,
            })
            print(f"[{idx:2d}/{len(dataset)}] {item['id']:8s} | {dt:5.1f}s | P1={p1:3d} P2={p2:3d} P3={p3:3d} P4={p4:3d} P5={p5:3d} => {comp:5.1f}% | {notes[:3]}")
        except Exception as e:
            dt = time.time() - t0
            print(f"[{idx}/{len(dataset)}] EXC {item['id']}: {e}")
            results.append({"id": item["id"], "domain": item["domain"], "error": True, "latency_sec": round(dt, 2),
                            "p1": 0, "p2": 0, "p3": 0, "p4": 0, "p5": 0, "composite": 0, "notes": [str(e)]})
        await asyncio.sleep(1.5)

    valid = [r for r in results if not r.get("error")]
    summary = {
        "mode": mode,
        "model": settings.OPENROUTER_REASONING_MODEL,
        "fallback_model": settings.OPENROUTER_FALLBACK_MODEL,
        "total": len(results),
        "succeeded": len(valid),
        "p1": round(statistics.mean(r["p1"] for r in results), 1),
        "p2": round(statistics.mean(r["p2"] for r in results), 1),
        "p3": round(statistics.mean(r["p3"] for r in results), 1),
        "p4": round(statistics.mean(r["p4"] for r in results), 1),
        "p5": round(statistics.mean(r["p5"] for r in results), 1),
        "composite": round(statistics.mean(r["composite"] for r in results), 1),
        "p50_latency_sec": round(statistics.median(latencies), 2) if latencies else 0,
        "p95_latency_sec": round(sorted(latencies)[int(0.95 * (len(latencies) - 1))], 2) if latencies else 0,
        "by_domain": {},
    }
    doms: Dict[str, List[float]] = {}
    for r in results:
        doms.setdefault(r["domain"], []).append(r["composite"])
    for d, vs in doms.items():
        summary["by_domain"][d] = round(statistics.mean(vs), 1)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "results": results}, f, indent=2)

    print("\n" + "=" * 72)
    print(f"SUMMARY ({mode}, {settings.OPENROUTER_REASONING_MODEL})")
    print("=" * 72)
    print(f"Succeeded: {summary['succeeded']}/{summary['total']}")
    print(f"P1 Role Invariant:      {summary['p1']}%")
    print(f"P2 Temporal (Art 20):   {summary['p2']}%")
    print(f"P3 Procedural Accuracy: {summary['p3']}%")
    print(f"P4 Defense Rebuttal:    {summary['p4']}%")
    print(f"P5 Hallucination Purity:{summary['p5']}%")
    print(f"COMPOSITE ACCURACY:     {summary['composite']}%")
    print(f"Latency p50 / p95:      {summary['p50_latency_sec']}s / {summary['p95_latency_sec']}s")
    print("\nBy domain:")
    for d, s in summary["by_domain"].items():
        print(f"  {s:5.1f}%  {d}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "probe"
    out = sys.argv[2] if len(sys.argv) > 2 else f"benchmarks/standalone_{mode}_results.json"
    asyncio.run(run_benchmark(mode, out))
