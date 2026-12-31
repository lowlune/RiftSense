#!/usr/bin/env python3
"""Compile manually curated champion-role notes into LeagueHelper packs.

This is an offline compiler/validator only. It never fetches the web, scrapes
sites, or builds datasets. Research is performed separately and recorded as
source URLs in knowledge/matchups/curated_role_exploits.json.
"""
import argparse
import copy
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK_DIR = os.path.join(ROOT, "knowledge", "packs")
SOURCE_FILE = os.path.join(ROOT, "knowledge", "matchups", "curated_role_exploits.json")
LINE_RE = re.compile(r"^\*\*[A-Z][A-Z0-9 -]*\*\* .+ — .+$")


def words(line):
    return re.findall(r"\S+", line.strip())


def validate_source(source):
    errors = []
    if source.get("schema") != "leaguehelper.curated-role-exploits.v1":
        errors.append("unsupported curated source schema")
    for pack_id, record in source.get("packs", {}).items():
        entries = record.get("entries")
        if not isinstance(entries, list) or len(entries) != 3:
            errors.append("%s: exactly three matchup entries required" % pack_id)
            continue
        sources = record.get("sources")
        if not isinstance(sources, list) or len(set(sources)) < 2:
            errors.append("%s: at least two distinct research sources required" % pack_id)
        elif any(not isinstance(url, str) or not url.startswith("https://") for url in sources):
            errors.append("%s: sources must be HTTPS URLs" % pack_id)
        for index, entry in enumerate(entries, 1):
            if not isinstance(entry, list) or len(entry) != 2:
                errors.append("%s entry %d: expected [matchup, bullet]" % (pack_id, index))
                continue
            matchup, line = entry
            if not isinstance(matchup, str) or not matchup.strip():
                errors.append("%s entry %d: matchup label missing" % (pack_id, index))
            if not isinstance(line, str) or not LINE_RE.match(line):
                errors.append("%s entry %d: required **ACTION** target — payoff syntax" % (pack_id, index))
            elif len(words(line)) > 12:
                errors.append("%s entry %d: %d words (maximum 12)" % (pack_id, index, len(words(line))))
        runtime = record.get("runtimeSections", {})
        if not isinstance(runtime, dict):
            errors.append("%s: runtimeSections must be an object" % pack_id)
            runtime = {}
        runtime_specs = {
            "Mechanics": ("name", "value", "source"),
            "Decision_Rules": ("rule", "preconditions", "source"),
            "Heuristics": ("name", "note", "source"),
            "Statistics": ("name", "note", "source", "sample"),
            "Derived_Maths": ("name", "value", "source"),
            "Abstentions": ("when", "missing", "reason"),
        }
        for category, fields in runtime_specs.items():
            entries = runtime.get(category, [])
            if not isinstance(entries, list):
                errors.append("%s: runtimeSections.%s must be a list" % (pack_id, category))
                continue
            for index, entry in enumerate(entries, 1):
                if not isinstance(entry, dict):
                    errors.append("%s runtimeSections.%s[%d]: expected object" % (pack_id, category, index))
                    continue
                for field in fields:
                    if field not in entry:
                        errors.append("%s runtimeSections.%s[%d]: missing %s" % (pack_id, category, index, field))
                if "source" in fields and (not isinstance(entry.get("source"), str) or not entry.get("source", "").startswith("https://")):
                    errors.append("%s runtimeSections.%s[%d]: source must be HTTPS" % (pack_id, category, index))
                if category == "Decision_Rules" and not isinstance(entry.get("preconditions"), list):
                    errors.append("%s runtimeSections.Decision_Rules[%d]: preconditions must be a list" % (pack_id, index))
                if entry.get("verified") is True:
                    errors.append("%s runtimeSections.%s[%d]: new research must remain unverified until reviewed" % (pack_id, category, index))
    return errors


def read_json(path):
    with open(path, "r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def write_json(path, value):
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(temp, path)


def find_template(champion):
    for name in sorted(os.listdir(PACK_DIR)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(PACK_DIR, name)
        try:
            pack = read_json(path)
        except (OSError, ValueError):
            continue
        if str(pack.get("champion", "")).casefold() == champion.casefold():
            return pack
    return None


def compile_all(check_only=False):
    source = read_json(SOURCE_FILE)
    errors = validate_source(source)
    if errors:
        for error in errors:
            print("ERROR:", error)
        return 1
    changed = 0
    for pack_id, record in source["packs"].items():
        path = os.path.join(PACK_DIR, pack_id + ".json")
        if os.path.isfile(path):
            pack = read_json(path)
        else:
            template = find_template(record["champion"])
            if template is None:
                print("ERROR: no template for", pack_id)
                return 1
            pack = copy.deepcopy(template)
        pack["schema"] = "leaguehelper.pack.v2"
        pack["authoringSchema"] = "leaguehelper.champion-role.v1"
        pack["packId"] = pack_id
        pack["champion"] = record["champion"]
        pack["roles"] = [record["role"]]
        pack["retrieved"] = source.get("retrieved", "")
        pack["sources"] = sorted(set(record.get("sources", [])))
        pack["review"] = {
            "status": "RESEARCHED_CONDITIONAL_UNVERIFIED",
            "scope": record.get("reviewScope", "Three role-specific conditional exploits; no player habits or live ability observations.")
        }
        pack["counters"] = [
            {"name": matchup, "note": line, "source": record["sources"][0], "verified": False}
            for matchup, line in record["entries"]
        ]
        # Remove inherited generic filler so the curated notes are the only
        # champion-specific matchup advice injected by this section.
        runtime_sections = record.get("runtimeSections") or {}
        canonical_runtime = {
            "Mechanics": "mechanics",
            "Decision_Rules": "decisionRules",
            "Heuristics": "heuristics",
            "Statistics": "statistics",
            "Derived_Maths": "derived",
            "Abstentions": "abstentions",
        }
        for canonical, runtime_name in canonical_runtime.items():
            entries = copy.deepcopy(runtime_sections.get(canonical, pack.get(canonical, [])))
            pack[canonical] = entries
            pack[runtime_name] = entries
        pack["Patch_Validation"] = [{
            "status": "NOT_VALIDATED",
            "scope": "Patch-sensitive mechanics, numeric breakpoints, matchup rates and exact timings.",
            "checkedOn": source.get("retrieved", ""),
            "notes": record.get("patchValidationNotes", "Conditional strategy only; validate patch-sensitive claims before promoting.")
        }]
        if record.get("experimental"):
            pack["roleStatus"] = "EXPERIMENTAL_OFF_META"
            abstentions = pack.get("Abstentions") or []
            marker = "the role's early clear, gank or duel is unsupported by live evidence"
            if not any(isinstance(item, dict) and item.get("when") == marker for item in abstentions):
                abstentions.append({
                    "when": marker,
                    "missing": "reliable lane setup and safe clear state",
                    "reason": "Treat this pick as experimental; do not imply its off-meta route is proven."
                })
            pack["Abstentions"] = abstentions
            pack["abstentions"] = abstentions
        if check_only:
            if not os.path.isfile(path):
                print("ERROR: missing compiled pack", pack_id)
                return 1
            existing = read_json(path)
            if existing.get("schema") != "leaguehelper.pack.v2" or existing.get("packId") != pack_id:
                print("ERROR: schema or packId mismatch in", pack_id)
                return 1
            if existing.get("roles") != [record["role"]]:
                print("ERROR: role mismatch in", pack_id)
                return 1
            if sorted(set(existing.get("sources", []))) != sorted(set(record.get("sources", []))):
                print("ERROR: source provenance mismatch in", pack_id)
                return 1
            actual = existing.get("counters")
            expected = [(name, line) for name, line in record["entries"]]
            if not isinstance(actual, list) or [(item.get("name"), item.get("note")) for item in actual if isinstance(item, dict)] != expected:
                print("ERROR: compiled matchup bullets differ in", pack_id)
                return 1
            if len(actual) != 3 or any(len(words(item.get("note", ""))) > 12 for item in actual):
                print("ERROR: compiled pack violates three-bullet/twelve-word rule:", pack_id)
                return 1
            runtime_sections = record.get("runtimeSections") or {}
            for canonical in runtime_sections:
                if existing.get(canonical) != runtime_sections[canonical]:
                    print("ERROR: compiled runtime section differs in", pack_id, canonical)
                    return 1
            changed += 1
        else:
            write_json(path, pack)
            changed += 1
    print(("Validated" if check_only else "Compiled"), changed, "champion-role packs.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate only; do not write packs")
    args = parser.parse_args()
    sys.exit(compile_all(check_only=args.check))
