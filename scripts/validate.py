#!/usr/bin/env python3
"""Zero-dependency shared validator for PeacekeeperMCP wrapper repositories."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent

VERSIONED_MANIFESTS = [
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    ".devin-plugin/plugin.json",
    ".grok-plugin/plugin.json",
    ".kimi-plugin/plugin.json",
    "gemini-extension.json",
    "lhm.plugin.json",
    "openclaw/openclaw.plugin.json",
    "openclaw/package.json",
    "package.json",
    "plugin.json",
    "server.json",
    "vscode/package.json",
]

LOGO_RE = re.compile(r"^[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*\.(svg|png|jpg|jpeg|webp)$")
EXPECTED_MARKETPLACE_SCHEMA = "https://json.schemastore.org/claude-code-marketplace.json"
EXPECTED_AUTHOR = "Peacekeeper Enterprises, LLC"
EXPECTED_AUTHOR_URL = "https://www.peacekeeper.com/"


def reject_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    seen: set[str] = set()
    obj: dict[str, object] = {}
    for key, val in pairs:
        if key in seen:
            raise ValueError(f"Duplicate JSON key: {key!r}")
        seen.add(key)
        obj[key] = val
    return obj


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_json_files(errors: list[str]) -> dict[str, dict[str, object]]:
    parsed: dict[str, dict[str, object]] = {}
    for path in sorted(ROOT.rglob("*.json")):
        if ".git" in path.parts or "node_modules" in path.parts:
            continue
        rel = path.relative_to(ROOT).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=reject_duplicates)
        except Exception as exc:
            errors.append(f"JSON error in {rel}: {exc}")
            continue
        if isinstance(data, dict):
            parsed[rel] = data
    return parsed


def check_versions(parsed: dict[str, dict[str, object]], errors: list[str]) -> None:
    versions: dict[str, object] = {}
    for rel in VERSIONED_MANIFESTS:
        if rel not in parsed:
            errors.append(f"Missing versioned manifest: {rel}")
            continue
        versions[rel] = parsed[rel].get("version")
    unique = set(versions.values())
    if len(unique) != 1 or None in unique:
        errors.append(f"Version mismatch across manifests: {versions}")
    expected = os.environ.get("EXPECTED_VERSION")
    if expected and unique != {expected}:
        errors.append(f"Manifest version {unique} does not match EXPECTED_VERSION={expected!r}")


def check_portfolio_invariants(parsed: dict[str, dict[str, object]], errors: list[str]) -> tuple[str, str, set[str]]:
    if (ROOT / ".dsh").exists() or (ROOT / ".dsh/mcp.json").exists():
        errors.append(".dsh/ must not exist (superseded by cordis.patch.yml)")

    mp = parsed.get(".claude-plugin/marketplace.json", {})
    if mp.get("$schema") != EXPECTED_MARKETPLACE_SCHEMA:
        errors.append(f".claude-plugin/marketplace.json bad $schema: {mp.get('$schema')!r}")
    if set(mp.keys()) != {"$schema", "name", "description", "owner", "plugins"}:
        errors.append(f".claude-plugin/marketplace.json unexpected keys: {sorted(mp.keys())}")
    plugins = mp.get("plugins")
    if isinstance(plugins, list) and plugins and isinstance(plugins[0], dict):
        if set(plugins[0].keys()) != {"name", "source", "description", "category", "tags"}:
            errors.append(f".claude-plugin/marketplace.json plugins[0] unexpected keys: {sorted(plugins[0].keys())}")

    cl = parsed.get(".claude-plugin/plugin.json", {})
    net = cl.get("network")
    hosts = net.get("hosts", []) if isinstance(net, dict) else []
    if not (isinstance(hosts, list) and len(hosts) >= 2 and any(isinstance(h, str) and h.endswith(".supabase.co") for h in hosts)):
        errors.append(f".claude-plugin/plugin.json network.hosts missing Supabase OAuth host: {hosts}")
    doc_url = cl.get("documentationUrl")
    if cl.get("homepage") != doc_url or cl.get("supportUrl") != doc_url:
        errors.append(f".claude-plugin/plugin.json homepage/supportUrl must match documentationUrl ({doc_url!r})")

    cur = parsed.get(".cursor-plugin/plugin.json", {})
    if cur.get("logo") != "assets/icon.svg" or cur.get("skills") != "./skills/" or cur.get("mcpServers") != "./mcp.json":
        errors.append(".cursor-plugin/plugin.json must set logo='assets/icon.svg', skills='./skills/', mcpServers='./mcp.json'")

    dev = parsed.get(".devin-plugin/plugin.json", {})
    dev_logo = dev.get("logo", "")
    if not isinstance(dev_logo, str) or not LOGO_RE.match(dev_logo):
        errors.append(f".devin-plugin/plugin.json logo fails Devin LOGO_RE: {dev_logo!r}")
    if dev.get("skills") != "skills" or dev.get("mcpServers") != "./.mcp.json":
        errors.append(".devin-plugin/plugin.json must set skills='skills' and mcpServers='./.mcp.json'")

    grk = parsed.get(".grok-plugin/plugin.json", {})
    for key in ("repository", "skills", "mcpServers"):
        if key not in grk:
            errors.append(f".grok-plugin/plugin.json missing {key!r}")
    if grk.get("logo") != "assets/icon.svg" or grk.get("skills") != "./skills/" or grk.get("mcpServers") != "./.mcp.json":
        errors.append(".grok-plugin/plugin.json must set logo='assets/icon.svg', skills='./skills/', mcpServers='./.mcp.json'")

    kimi = parsed.get(".kimi-plugin/plugin.json", {})
    author = kimi.get("author")
    if not isinstance(author, dict) or set(author.keys()) != {"name", "email"}:
        errors.append(f".kimi-plugin/plugin.json author must contain only name and email: {author!r}")
    if "repository" in kimi:
        errors.append(".kimi-plugin/plugin.json must not include unsupported repository key")
    kimi_srvs = kimi.get("mcpServers")
    if isinstance(kimi_srvs, dict):
        for sname, scfg in kimi_srvs.items():
            if isinstance(scfg, dict) and "transport" in scfg:
                errors.append(f".kimi-plugin/plugin.json mcpServers.{sname} must omit unsupported transport key")

    pkg = parsed.get("package.json", {})
    dsh_bundle = pkg.get("dsh", {}).get("bundle", {}) if isinstance(pkg.get("dsh"), dict) else {}
    if not isinstance(dsh_bundle, dict) or "patch" not in dsh_bundle or "mode" in dsh_bundle:
        errors.append(f"package.json dsh.bundle invalid: {dsh_bundle!r}")

    ocp = parsed.get("openclaw/package.json", {})
    if ocp.get("main") != "./index.js" or ocp.get("exports") != "./index.js":
        errors.append("openclaw/package.json must set main and exports to './index.js'")
    if "publishConfig" in ocp:
        errors.append("openclaw/package.json must not include publishConfig")
    if not (isinstance(ocp.get("files"), list) and "skills" in ocp["files"]):
        errors.append("openclaw/package.json files[] must include 'skills'")

    oc = parsed.get("openclaw/openclaw.plugin.json", {})
    slug = str(oc.get("id", ""))
    display_name = str(oc.get("name", ""))
    if not slug or not display_name:
        errors.append("openclaw/openclaw.plugin.json must define id and name")
    if oc.get("skills") != ["./skills"]:
        errors.append(f"openclaw/openclaw.plugin.json skills must be ['./skills'], got {oc.get('skills')!r}")
    if oc.get("homepage") != doc_url:
        errors.append(f"openclaw/openclaw.plugin.json homepage must match {doc_url!r}")

    prompts = oc.get("recommendedPrompts", [])
    if not isinstance(prompts, list) or not (1 <= len(prompts) <= 3):
        errors.append("openclaw/openclaw.plugin.json recommendedPrompts must have 1-3 items")
    else:
        forbidden = {slug.lower(), display_name.lower()}
        first_word = display_name.lower().split()[0] if display_name.strip() else ""
        if len(first_word) >= 4:
            forbidden.add(first_word)
        for p in prompts:
            if not isinstance(p, str) or not p.strip() or len(p) > 128:
                errors.append(f"Invalid recommendedPrompt: {p!r}")
                continue
            pl = p.lower()
            for token in sorted(forbidden):
                if token and token in pl:
                    errors.append(f"recommendedPrompt must not name the plugin ({token!r}): {p!r}")

    lhm = parsed.get("lhm.plugin.json", {})
    expected_lhm_keys = {
        "identifier", "name", "version", "description", "author", "authorUrl",
        "homepage", "icon", "category", "tags", "cloudEndpoint", "tools",
    }
    if set(lhm.keys()) != expected_lhm_keys:
        errors.append(f"lhm.plugin.json unexpected keys: {sorted(lhm.keys())}")
    if lhm.get("author") != EXPECTED_AUTHOR or lhm.get("authorUrl") != EXPECTED_AUTHOR_URL:
        errors.append("lhm.plugin.json author/authorUrl mismatch")
    if lhm.get("homepage") != doc_url:
        errors.append(f"lhm.plugin.json homepage must match {doc_url!r}")

    expected_tools: set[str] = set()
    lhm_tools = lhm.get("tools", [])
    if not isinstance(lhm_tools, list) or not lhm_tools:
        errors.append("lhm.plugin.json tools must be a non-empty list")
    else:
        seen_names: set[str] = set()
        for t in lhm_tools:
            if not isinstance(t, dict) or set(t.keys()) != {"name", "description", "inputSchema"}:
                errors.append(f"lhm.plugin.json tool entry has unexpected keys: {t!r}")
                continue
            name = t["name"]
            if not isinstance(name, str) or not name or name in seen_names:
                errors.append(f"lhm.plugin.json duplicate or invalid tool name: {name!r}")
            else:
                seen_names.add(name)
                expected_tools.add(name)

    return slug, display_name, expected_tools


def check_manifest_paths(parsed: dict[str, dict[str, object]], errors: list[str]) -> None:
    def verify_rel(owner: str, ref: object, base: pathlib.Path) -> None:
        if isinstance(ref, str) and (ref.startswith("./") or ref.startswith("assets/") or ref == "skills"):
            if not (base / ref).exists():
                errors.append(f"Missing path {ref!r} referenced by {owner}")

    for rel, data in parsed.items():
        if rel.startswith("openclaw/"):
            base = ROOT / "openclaw"
        elif rel.startswith("vscode/"):
            base = ROOT / "vscode"
        else:
            base = ROOT
        for key in ("icon", "logo", "skills", "mcpServers", "main", "exports", "browser"):
            val = data.get(key)
            if isinstance(val, str):
                verify_rel(rel, val, base)
            elif isinstance(val, list):
                for item in val:
                    verify_rel(rel, item, base)
        iface = data.get("interface")
        if isinstance(iface, dict):
            for key in ("composerIcon", "logo"):
                verify_rel(rel, iface.get(key), base)
        ext = data.get("extensions")
        if isinstance(ext, dict):
            oai = ext.get("com.openai")
            if isinstance(oai, dict) and isinstance(oai.get("interface"), dict):
                for key in ("composerIcon", "logo"):
                    verify_rel(rel, oai["interface"].get(key), base)
        dsh = data.get("dsh")
        if isinstance(dsh, dict) and isinstance(dsh.get("bundle"), dict):
            verify_rel(rel, dsh["bundle"].get("patch"), base)
        files = data.get("files")
        if isinstance(files, list):
            for item in files:
                if isinstance(item, str) and not (base / item).exists():
                    errors.append(f"Missing files[] entry {item!r} in {rel}")


def check_svg(errors: list[str]) -> None:
    for path in sorted(ROOT.rglob("*.svg")):
        if ".git" in path.parts or "node_modules" in path.parts:
            continue
        rel = path.relative_to(ROOT).as_posix()
        try:
            ET.fromstring(path.read_text(encoding="utf-8"))
        except ET.ParseError as exc:
            errors.append(f"SVG XML error in {rel}: {exc}")


def check_duplicates(slug: str, errors: list[str]) -> None:
    pairs = [
        ("LICENSE", "openclaw/LICENSE"),
        ("LICENSE", "vscode/LICENSE"),
        ("assets/icon.png", "openclaw/assets/icon.png"),
        ("assets/icon.png", "vscode/assets/icon.png"),
        (f"skills/{slug}/SKILL.md", f"openclaw/skills/{slug}/SKILL.md"),
    ]
    for left, right in pairs:
        lp, rp = ROOT / left, ROOT / right
        if not lp.exists() or not rp.exists():
            errors.append(f"Missing duplicate-pair file: {left} or {right}")
        elif sha256(lp) != sha256(rp):
            errors.append(f"File drift between {left} and {right}")


def check_tools(parsed: dict[str, dict[str, object]], slug: str, expected_tools: set[str], errors: list[str]) -> None:
    if not expected_tools:
        return
    readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_tools = set(re.findall(r"^\| `([a-z_]+)` \|", readme_text, flags=re.MULTILINE))
    mcp_servers = parsed.get("mcp.json", {}).get("mcpServers", {})
    extra_slugs = sorted(s for s in mcp_servers if s != slug) if isinstance(mcp_servers, dict) else []
    if not extra_slugs:
        if readme_tools != expected_tools:
            errors.append(
                f"README.md table drift: missing={sorted(expected_tools - readme_tools)}, "
                f"extra={sorted(readme_tools - expected_tools)}"
            )
    else:
        missing_primary = sorted(expected_tools - readme_tools)
        if missing_primary:
            errors.append(f"README.md table missing primary tools: {missing_primary}")
        extra_skill_text = ""
        for es in extra_slugs:
            ep = ROOT / "skills" / es / "SKILL.md"
            if not ep.exists():
                errors.append(f"Missing bundled server skill: skills/{es}/SKILL.md")
            else:
                extra_skill_text += "\n" + ep.read_text(encoding="utf-8")
        unexplained = sorted(t for t in (readme_tools - expected_tools) if f"`{t}`" not in extra_skill_text)
        if unexplained:
            errors.append(f"README.md table has extra tools not in bundled skills: {unexplained}")

    for rel in (
        f"skills/{slug}/SKILL.md",
        f"openclaw/skills/{slug}/SKILL.md",
        "openclaw/README.md",
        "dev.kiro/INSTRUCTIONS.md",
        "GEMINI.md",
        "vscode/README.md",
    ):
        path = ROOT / rel
        if not path.exists():
            errors.append(f"Missing doc file for tool parity: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        missing = sorted(t for t in expected_tools if f"`{t}`" not in text)
        if missing:
            errors.append(f"{rel} missing tools: {missing}")


def check_vscode_extension(parsed: dict[str, dict[str, object]], errors: list[str]) -> None:
    vpkg = parsed.get("vscode/package.json")
    sj = parsed.get("server.json")
    ext_js_path = ROOT / "vscode" / "extension.js"
    if not vpkg or not sj:
        return
    if vpkg.get("publisher") != "peacekeeper":
        errors.append(f"vscode/package.json publisher must be 'peacekeeper', got {vpkg.get('publisher')!r}")
    desc = vpkg.get("description", "")
    if not isinstance(desc, str) or len(desc) > 200:
        errors.append(f"vscode/package.json description must be <= 200 chars, got {len(desc) if isinstance(desc, str) else 'non-str'}")
    keywords = vpkg.get("keywords", [])
    if not isinstance(keywords, list) or len(keywords) > 30:
        errors.append(f"vscode/package.json keywords must be <= 30 items, got {len(keywords) if isinstance(keywords, list) else 'non-list'}")
    icon = vpkg.get("icon", "")
    if not isinstance(icon, str) or not icon.lower().endswith(".png"):
        errors.append(f"vscode/package.json icon must be a PNG path, got {icon!r}")
    if not ext_js_path.exists():
        errors.append("Missing vscode/extension.js")
        return
    providers = vpkg.get("contributes", {}).get("mcpServerDefinitionProviders", []) if isinstance(vpkg.get("contributes"), dict) else []
    remotes = sj.get("remotes", [])
    if not (isinstance(providers, list) and len(providers) == 1 and isinstance(providers[0], dict)):
        errors.append("vscode/package.json contributes.mcpServerDefinitionProviders must have exactly 1 entry")
        return
    if not (isinstance(remotes, list) and remotes and isinstance(remotes[0], dict)):
        errors.append("server.json remotes[0] missing")
        return
    expected_consts = {
        "PROVIDER_ID": providers[0].get("id"),
        "SERVER_LABEL": providers[0].get("label"),
        "SERVER_URL": remotes[0].get("url"),
        "SERVER_VERSION": vpkg.get("version"),
    }
    ext_src = ext_js_path.read_text(encoding="utf-8")
    for cname, expected_val in expected_consts.items():
        m = re.search(rf'^const {cname} = ("[^"]*");$', ext_src, flags=re.MULTILINE)
        if not m:
            errors.append(f"vscode/extension.js missing string literal constant {cname}")
            continue
        actual_val = json.loads(m.group(1))
        if actual_val != expected_val:
            errors.append(f"vscode/extension.js {cname}={actual_val!r} != expected {expected_val!r}")


def main() -> int:
    errors: list[str] = []
    parsed = check_json_files(errors)
    check_versions(parsed, errors)
    slug, _, expected_tools = check_portfolio_invariants(parsed, errors)
    check_manifest_paths(parsed, errors)
    check_svg(errors)
    if slug:
        check_duplicates(slug, errors)
        check_tools(parsed, slug, expected_tools, errors)
    check_vscode_extension(parsed, errors)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(f"OK: {len(parsed)} JSON files, {len(VERSIONED_MANIFESTS)} versions, {len(expected_tools)} tools validated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
