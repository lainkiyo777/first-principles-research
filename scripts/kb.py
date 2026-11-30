#!/usr/bin/env python3
"""Research knowledge base helper for the first-principles-research skill.

The knowledge base lives OUTSIDE the skill directory (default: ./research-kb).
Each entry is a Markdown file with YAML frontmatter; the file name is the ID.

Commands:
  init                       copy kb-template/ into the knowledge base (never overwrites)
  new TYPE --title ...       create an entry with the next free ID
                             TYPE: question | claim | experiment | tool | paper
                             extra fields: --set key=value (value parsed as YAML)
  search "keywords"          find possible duplicates before creating an entry
  validate                   check fields, IDs, links and legal status transitions
  view NAME                  refuted | mechanisms | contradictions | stopped | stale | open

Examples:
  python kb.py --kb research-kb init
  python kb.py --kb research-kb new claim --title "Long windows hurt via drift" --question Q-0001
  python kb.py --kb research-kb new experiment --title "Drift dose" --set design_type=dose-response
  python kb.py --kb research-kb validate
  python kb.py --kb research-kb view stale --days 60

Requires PyYAML (pip install pyyaml).
"""
import argparse
import datetime as dt
import re
import shutil
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # explicit, so Claude can tell the user what to install
    sys.stderr.write("kb.py 需要 PyYAML：pip install pyyaml\n")
    sys.exit(2)

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = SKILL_DIR / "kb-template"

TYPES = {
    "question": ("Q", "questions"),
    "claim": ("C", "claims"),
    "experiment": ("X", "experiments"),
    "tool": ("T", "tools"),
    "paper": ("P", "papers"),
}
PREFIX_TO_TYPE = {prefix: name for name, (prefix, _) in TYPES.items()}
ID_RE = re.compile(r"^([QCXTP])-(\d{4,})$")
REF_RE = re.compile(r"\b([QCXTP])-(\d{4,})\b")

STATUS = {
    "question": {"open", "active", "stopped"},
    "claim": {"open", "supported", "refuted", "inconclusive"},
    "experiment": {"open", "planned", "running", "done"},
    "tool": {"open", "active", "deprecated"},
    "paper": {"open", "read"},
}
CLAIM_KINDS = {"observation", "hypothesis", "derivation", "mechanism"}
T_LEVELS = ["T0", "T1", "T2", "T3"]
E_LEVELS = ["E0", "E1", "E2", "E3", "E4"]
DESIGN_TYPES = {"", "observation", "on-off", "intervention", "dose-response", "counterfactual"}
STRONG_DESIGNS = {"intervention", "dose-response", "counterfactual"}
VERDICTS = {"pending", "supports", "refutes", "inconclusive"}
POSITIVE_CONTROL = {"none", "passed", "failed"}
CONTRIBUTION_TYPES = {
    "", "understanding", "method", "evaluation", "theory", "problem",
    "新认识", "新方法", "新评测", "新理论", "新问题",
}
COMMON_REQUIRED = ["id", "type", "title", "created", "updated", "status"]
LINK_FIELDS = ["question", "sources", "related", "competing"]


# ---------------------------------------------------------------- helpers
def today():
    return dt.date.today().isoformat()


def as_text(value):
    if value is None:
        return ""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()[:10]
    return str(value).strip()


def as_list(value):
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return [as_text(v) for v in value if as_text(v)]
    return [as_text(value)]


def read_entry(path):
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.DOTALL)
    if not match:
        raise ValueError("缺少 YAML 头（文件必须以 --- 开头）")
    meta = yaml.safe_load(match.group(1)) or {}
    if not isinstance(meta, dict):
        raise ValueError("YAML 头必须是键值映射")
    return meta, match.group(2)


def write_entry(path, meta, body):
    head = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, default_flow_style=None)
    path.write_text(f"---\n{head}---\n{body}", encoding="utf-8")


def load_entries(kb):
    """Return (entries, load_errors). entries: id -> dict(path, meta, body)."""
    entries, errors = {}, []
    for _, (_, folder) in TYPES.items():
        directory = kb / folder
        if not directory.is_dir():
            continue
        for path in sorted(directory.glob("*.md")):
            if path.name.startswith("_"):
                continue
            try:
                meta, body = read_entry(path)
            except Exception as exc:  # report and keep going
                errors.append(f"{path}: {exc}")
                continue
            entry_id = as_text(meta.get("id")) or path.stem
            if entry_id in entries:
                errors.append(f"{path}: ID {entry_id} 与 {entries[entry_id]['path']} 重复")
                continue
            entries[entry_id] = {"path": path, "meta": meta, "body": body}
    return entries, errors


def require_kb(kb):
    if not kb.is_dir():
        sys.stderr.write(f"知识库目录不存在：{kb}\n先运行：python {Path(__file__).name} --kb {kb} init\n")
        sys.exit(2)


def e_index(level):
    level = as_text(level)
    return E_LEVELS.index(level) if level in E_LEVELS else -1


# ---------------------------------------------------------------- commands
def cmd_init(kb, _args):
    if not TEMPLATE_DIR.is_dir():
        sys.stderr.write(f"找不到模板目录：{TEMPLATE_DIR}\n")
        return 2
    created = 0
    for src in TEMPLATE_DIR.rglob("*"):
        if src.is_dir():
            continue
        dst = kb / src.relative_to(TEMPLATE_DIR)
        if dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        created += 1
    print(f"知识库就绪：{kb.resolve()}（新复制 {created} 个文件，已有文件未改动）")
    print(f"下一步：填写 {kb / 'profile.md'}")
    return 0


def next_id(ids, prefix):
    numbers = [int(m.group(2)) for eid in ids if (m := ID_RE.match(eid)) and m.group(1) == prefix]
    return f"{prefix}-{(max(numbers) + 1 if numbers else 1):04d}"


def cmd_new(kb, args):
    require_kb(kb)
    if args.type not in TYPES:
        sys.stderr.write(f"未知类型：{args.type}；可选 {', '.join(TYPES)}\n")
        return 2
    prefix, folder = TYPES[args.type]
    template = kb / folder / "_template.md"
    if not template.exists():
        template = TEMPLATE_DIR / folder / "_template.md"
    meta, body = read_entry(template)
    entries, _ = load_entries(kb)
    # also count file names: an entry that failed to parse or has a duplicate id must not be overwritten
    taken = set(entries) | {p.stem for p in (kb / folder).glob("*.md")}
    new_id = next_id(taken, prefix)
    date = today()
    meta.update({"id": new_id, "type": args.type, "title": args.title, "created": date, "updated": date})
    if args.question:
        meta["question"] = args.question
    for item in args.set or []:
        if "=" not in item:
            sys.stderr.write(f"--set 需要 key=value 形式：{item}\n")
            return 2
        key, raw = item.split("=", 1)
        meta[key.strip()] = yaml.safe_load(raw) if raw.strip() else ""
    path = kb / folder / f"{new_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    write_entry(path, meta, body.replace("{date}", date))
    print(f"已创建 {path}")
    print("写入内容后运行 validate。")
    return 0


def tokens(text):
    text = text.lower()
    words = set(re.findall(r"[a-z0-9_]+", text))
    for chunk in re.findall(r"[一-鿿]+", text):
        if len(chunk) == 1:
            words.add(chunk)
        words.update(chunk[i:i + 2] for i in range(len(chunk) - 1))
    return words


def cmd_search(kb, args):
    require_kb(kb)
    entries, _ = load_entries(kb)
    query = tokens(args.query)
    if not query:
        sys.stderr.write("检索词为空\n")
        return 2
    scored = []
    for eid, entry in entries.items():
        meta = entry["meta"]
        text = " ".join(as_text(meta.get(k)) for k in ("title", "statement", "structure_signature", "citation", "claims", "ingredients"))
        hits = len(query & tokens(text + " " + entry["body"]))
        if hits:
            scored.append((hits / len(query), eid, as_text(meta.get("title"))))
    if not scored:
        print("没有找到相似条目。")
        return 0
    for score, eid, title in sorted(scored, reverse=True)[:10]:
        print(f"{score:.2f}  {eid}  {title}")
    print("得分接近 1 的条目很可能重复：优先更新它，而不是新建。")
    return 0


def linked_ids(meta):
    found = set()
    for field in LINK_FIELDS:
        for value in as_list(meta.get(field)):
            found.update(f"{m.group(1)}-{m.group(2)}" for m in REF_RE.finditer(value))
    return found


def strong_supporting_experiments(meta, entries):
    result = []
    for xid in linked_ids(meta):
        x = entries.get(xid)
        if not x or as_text(x["meta"].get("type")) != "experiment":
            continue
        xm = x["meta"]
        if (as_text(xm.get("design_type")) in STRONG_DESIGNS
                and as_text(xm.get("positive_control")) == "passed"
                and as_text(xm.get("verdict")) == "supports"):
            result.append(xm)
    return result


def validate_entry(eid, entry, entries):
    errors, warnings = [], []
    meta, path = entry["meta"], entry["path"]
    kind = as_text(meta.get("type"))

    for field in COMMON_REQUIRED:
        if not as_text(meta.get(field)):
            errors.append(f"缺少字段 {field}")
    match = ID_RE.match(eid)
    if not match:
        errors.append(f"ID 格式应为 Q/C/X/T/P-四位数字：{eid}")
    elif PREFIX_TO_TYPE.get(match.group(1)) != kind:
        errors.append(f"ID 前缀与 type={kind} 不一致")
    if path.stem != eid:
        errors.append(f"文件名 {path.name} 应为 {eid}.md")
    if kind not in TYPES:
        errors.append(f"未知 type：{kind}")
        return errors, warnings
    status = as_text(meta.get("status"))
    if status and status not in STATUS[kind]:
        errors.append(f"status={status} 不合法，可选：{', '.join(sorted(STATUS[kind]))}")
    for ref in linked_ids(meta):
        if ref not in entries:
            errors.append(f"引用了不存在的条目 {ref}")

    if kind == "question" and status == "stopped":
        if not as_text(meta.get("stop_reason")):
            errors.append("status=stopped 必须写 stop_reason")
        if not as_text(meta.get("restart_condition")):
            errors.append("status=stopped 必须写 restart_condition")

    if kind == "claim":
        claim_kind = as_text(meta.get("kind"))
        if claim_kind not in CLAIM_KINDS:
            errors.append(f"kind={claim_kind} 不合法，可选：{', '.join(sorted(CLAIM_KINDS))}")
        if as_text(meta.get("T")) not in T_LEVELS:
            errors.append("T 必须是 T0–T3")
        level = e_index(meta.get("E"))
        if level < 0:
            errors.append("E 必须是 E0–E4")
        if as_text(meta.get("contribution_type")) not in CONTRIBUTION_TYPES:
            warnings.append("contribution_type 建议取 新认识/新方法/新评测/新理论/新问题")
        sources = as_list(meta.get("sources"))
        linked_x = [entries[i]["meta"] for i in linked_ids(meta)
                    if i in entries and as_text(entries[i]["meta"].get("type")) == "experiment"]
        if level >= 1 and not sources:
            errors.append("E≥E1 需要 sources（实验、文献条目或链接）")
        if level >= 2 and not any(as_text(x.get("verdict")) == "supports" for x in linked_x):
            errors.append("E≥E2 需要关联一个 verdict=supports 的实验")
        strong = strong_supporting_experiments(meta, entries)
        if level >= 3 and not strong:
            errors.append("E≥E3 需要关联干预 / 剂量-响应 / 反事实实验，且阳性对照通过、verdict=supports")
        if level >= 4:
            settings = {as_text(x.get("setting")) for x in strong if as_text(x.get("setting"))}
            if len(settings) < 2:
                errors.append("E4 需要在两个不同 setting 下复现的强实验")
            warnings.append("E4 还要求一次完整审稿攻击记录，请在 basis 或 sources 中注明")
        if status == "supported" and level < 2:
            errors.append("status=supported 至少需要 E2")
        if status == "refuted":
            ok = any(as_text(x.get("verdict")) == "refutes"
                     and as_text(x.get("positive_control")) == "passed"
                     and as_text(x.get("prediction")) for x in linked_x)
            if not ok:
                errors.append("status=refuted 需要关联一个有事前预测、阳性对照通过、verdict=refutes 的实验；否则应为 inconclusive")
            if not as_text(meta.get("scope")):
                errors.append("status=refuted 必须写 scope（适用边界）")
        if claim_kind == "hypothesis" and not as_text(meta.get("falsifier")):
            warnings.append("假设没有 falsifier（什么结果会推翻它）")
        if claim_kind == "mechanism" and 0 <= level < 3:
            warnings.append("机制命题尚未达到 E3，只能视为假设")

    if kind == "experiment":
        verdict = as_text(meta.get("verdict")) or "pending"
        if verdict not in VERDICTS:
            errors.append(f"verdict={verdict} 不合法")
        if as_text(meta.get("positive_control")) not in POSITIVE_CONTROL:
            errors.append("positive_control 必须是 none / passed / failed")
        if as_text(meta.get("design_type")) not in DESIGN_TYPES:
            errors.append(f"design_type 可选：{', '.join(sorted(DESIGN_TYPES - {''}))}")
        if verdict != "pending":
            if not as_text(meta.get("result")):
                errors.append("已有 verdict 但 result 为空（result 只写实际数据）")
            if not as_text(meta.get("prediction")):
                warnings.append("没有事前预测：结果只能记为 [观察]，不能用于证伪或支持命题")
        if verdict == "refutes" and as_text(meta.get("positive_control")) != "passed":
            errors.append("阳性对照未通过时不能判为 refutes，应为 inconclusive")

    if kind == "paper" and meta.get("verified") is True and not as_text(meta.get("url")):
        errors.append("verified=true 的文献必须有 url")
    if kind == "tool" and not as_text(meta.get("basis")):
        warnings.append("工具卡没写 basis：说明满足哪条建卡条件（跨篇重合，或与某个问题结构相同）")
    return errors, warnings


def cmd_validate(kb, _args):
    require_kb(kb)
    entries, load_errors = load_entries(kb)
    total_errors = len(load_errors)
    for message in load_errors:
        print(f"错误  {message}")
    for eid, entry in sorted(entries.items()):
        errors, warnings = validate_entry(eid, entry, entries)
        for message in errors:
            print(f"错误  {eid}: {message}")
        for message in warnings:
            print(f"提醒  {eid}: {message}")
        total_errors += len(errors)
    print(f"\n共 {len(entries)} 个条目，{total_errors} 个错误。")
    return 1 if total_errors else 0


def cmd_view(kb, args):
    require_kb(kb)
    entries, _ = load_entries(kb)
    rows = []
    cutoff = dt.date.today() - dt.timedelta(days=args.days)
    for eid, entry in sorted(entries.items()):
        m = entry["meta"]
        kind, status = as_text(m.get("type")), as_text(m.get("status"))
        if args.name == "refuted" and kind == "claim" and status == "refuted":
            rows.append(f"{eid}  {as_text(m.get('title'))}  | 适用边界：{as_text(m.get('scope'))}")
        elif args.name == "mechanisms" and kind == "claim" and as_text(m.get("kind")) == "mechanism" and e_index(m.get("E")) >= 3:
            rows.append(f"{eid}  {as_text(m.get('E'))}  {as_text(m.get('title'))}")
        elif args.name == "contradictions" and as_text(m.get("contradiction_type")):
            rows.append(f"{eid}  [{as_text(m.get('contradiction_type'))}]  {as_text(m.get('title'))}")
        elif args.name == "stopped" and kind == "question" and status == "stopped":
            rows.append(f"{eid}  {as_text(m.get('title'))}  | 理由：{as_text(m.get('stop_reason'))}  | 重启条件：{as_text(m.get('restart_condition'))}")
        elif args.name == "open" and kind == "question" and status in {"open", "active"}:
            rows.append(f"{eid}  [{status}]  {as_text(m.get('title'))}")
        elif args.name == "stale" and kind == "claim" and status in {"open", "inconclusive"} and e_index(m.get("E")) <= 1:
            try:
                updated = dt.date.fromisoformat(as_text(m.get("updated")))
            except ValueError:
                updated = None
            if updated is None or updated < cutoff:
                rows.append(f"{eid}  更新于 {as_text(m.get('updated')) or '未知'}  {as_text(m.get('title'))}")
    print("\n".join(rows) if rows else "（空）")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--kb", default="research-kb", help="知识库目录（默认 ./research-kb）")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    p_new = sub.add_parser("new")
    p_new.add_argument("type", choices=sorted(TYPES))
    p_new.add_argument("--title", required=True)
    p_new.add_argument("--question", default="")
    p_new.add_argument("--set", action="append", help="额外字段 key=value，可重复")
    p_search = sub.add_parser("search")
    p_search.add_argument("query")
    sub.add_parser("validate")
    p_view = sub.add_parser("view")
    p_view.add_argument("name", choices=["refuted", "mechanisms", "contradictions", "stopped", "stale", "open"])
    p_view.add_argument("--days", type=int, default=60, help="stale 视图的天数阈值")
    args = parser.parse_args()
    kb = Path(args.kb)
    handlers = {"init": cmd_init, "new": cmd_new, "search": cmd_search, "validate": cmd_validate, "view": cmd_view}
    sys.exit(handlers[args.command](kb, args))


if __name__ == "__main__":
    main()
