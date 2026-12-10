#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""design 스킬을 Claude Code 와 Codex 에 깐다.

    python3 install.py                  두 도구의 사용자 폴더에 깐다(링크로)
    python3 install.py --project DIR    그 프로젝트의 .claude/skills 와 .agents/skills 에 깐다
    python3 install.py --target DIR     그 skills 폴더에도 깐다(여러 번)
    python3 install.py --copy           링크 대신 복사한다
    python3 install.py --dry-run        무엇을 할지만 보인다
    python3 install.py --uninstall      이 스크립트가 깐 것만 걷는다
    python3 install.py --check          아무것도 바꾸지 않고, 자리마다 이 스킬과 deepdive 가 있는지 보인다

사용자 폴더는 CLAUDE_CONFIG_DIR(없으면 ~/.claude) 와 CODEX_HOME(없으면 ~/.codex) 아래의 skills 다.
스킬 폴더 안의 파일과 폴더를 하나씩 링크로 놓아, 이 리포를 고치면 바로 반영된다. CLAUDE.md · AGENTS.md 는 고치지 않는다.
표준 라이브러리만 쓴다. 파이썬 3.9 이상.
"""
import argparse
import json
import os
import re
import shutil
import sys

NAME = "design"
MARKER = ".installed-by-deepdive-design"
HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "skills", NAME)
LEAVE_OUT = ("evals", "__pycache__", ".DS_Store", MARKER)
PLUGIN_IDS = ("design@deepdive-design",)
DEEPDIVE_PLUGINS = ("deepdive", "deepdive-ko")


def entries(src):
    return sorted(e for e in os.listdir(src) if e not in LEAVE_OUT)


def same(a, b):
    return os.path.realpath(a) == os.path.realpath(b)


def is_ours(dst):
    if os.path.islink(dst):
        return same(dst, SOURCE)
    marker = os.path.join(dst, MARKER)
    return os.path.isfile(marker)


def up_to_date(dst):
    if os.path.islink(dst) or not os.path.isdir(dst):
        return False
    want = entries(SOURCE)
    have = sorted(e for e in os.listdir(dst) if e != MARKER)
    return have == want and all(os.path.islink(os.path.join(dst, e)) and same(os.path.join(dst, e), os.path.join(SOURCE, e)) for e in want)


def place(dst, copy=False, dry=False):
    exists = os.path.lexists(dst)
    if exists and not is_ours(dst):
        return False, "이미 다른 것이 있어서 손대지 않았다: %s" % dst
    if exists and not copy and up_to_date(dst):
        return True, "이미 놓여 있다: %s" % dst
    if dry:
        return True, "(미리 보기) %s: %s" % ("복사한다" if copy else "링크한다", dst)
    if exists:
        shutil.rmtree(dst) if not os.path.islink(dst) else os.unlink(dst)
    os.makedirs(dst)
    how = "복사했다" if copy else "링크했다"
    try:
        for e in entries(SOURCE):
            s, d = os.path.join(SOURCE, e), os.path.join(dst, e)
            if not copy:
                os.symlink(s, d)
            elif os.path.isdir(s):
                shutil.copytree(s, d, ignore=shutil.ignore_patterns(*LEAVE_OUT))
            else:
                shutil.copy2(s, d)
    except OSError as e:
        if copy:
            raise
        shutil.rmtree(dst)
        os.makedirs(dst)
        for e2 in entries(SOURCE):
            s, d = os.path.join(SOURCE, e2), os.path.join(dst, e2)
            (shutil.copytree(s, d, ignore=shutil.ignore_patterns(*LEAVE_OUT)) if os.path.isdir(s) else shutil.copy2(s, d))
        how = "(링크를 만들 수 없어서: %s) 복사했다" % e
    with open(os.path.join(dst, MARKER), "w", encoding="utf-8") as f:
        f.write(SOURCE + "\n")
    return True, "%s: %s" % (how, dst)


def remove(dst, dry=False):
    if not os.path.lexists(dst):
        return True, "놓인 것이 없다: %s" % dst
    if not is_ours(dst):
        return False, "이 스크립트가 놓은 것이 아니어서 손대지 않았다: %s" % dst
    if dry:
        return True, "(미리 보기) 걷는다: %s" % dst
    shutil.rmtree(dst) if not os.path.islink(dst) else os.unlink(dst)
    return True, "걷었다: %s" % dst


def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def claude_plugins(base):
    """Enabled plugins in a Claude Code config folder: {'design@deepdive-design', 'deepdive-ko@deepdive-skill', …}."""
    settings = read_json(os.path.join(base, "settings.json")) or {}
    installed = (read_json(os.path.join(base, "plugins", "installed_plugins.json")) or {}).get("plugins") or {}
    enabled = settings.get("enabledPlugins") if isinstance(settings, dict) else None
    if not isinstance(enabled, dict) or not isinstance(installed, dict):
        return set()
    return set(k for k, on in enabled.items() if on is True and installed.get(k))


def codex_plugins(base):
    found, current = set(), None
    try:
        with open(os.path.join(base, "config.toml"), encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    except OSError:
        return found
    for line in lines:
        text = line.strip()
        if text.startswith("["):
            m = re.match(r'^\[plugins\."([\w.-]+@[\w.-]+)"\]', text)
            current = m.group(1) if m else None
        elif current and re.match(r"^enabled\s*=\s*true", text):
            found.add(current)
    return found


def targets(args, env):
    found, skipped = [], []
    if args.project:
        root = os.path.abspath(os.path.expanduser(args.project))
        if not os.path.isdir(root):
            skipped.append("프로젝트 폴더가 없다: %s" % root)
        else:
            found.append(("Claude Code(프로젝트)", os.path.join(root, ".claude", "skills"), None))
            found.append(("Codex(프로젝트)", os.path.join(root, ".agents", "skills"), None))
    else:
        home = env.get("HOME") or os.path.expanduser("~")
        claude = env.get("CLAUDE_CONFIG_DIR") or os.path.join(home, ".claude")
        codex = env.get("CODEX_HOME") or os.path.join(home, ".codex")
        for label, base, kind in (("Claude Code", claude, "claude"), ("Codex", codex, "codex")):
            if os.path.isdir(base):
                found.append((label, os.path.join(base, "skills"), (kind, base)))
            else:
                skipped.append("%s: 설정 폴더가 없어서 건너뛴다(%s)" % (label, base))
    for extra in args.target or []:
        found.append(("더한 자리", os.path.abspath(os.path.expanduser(extra)), None))
    return found, skipped


def version_of(skill_md):
    try:
        with open(skill_md, encoding="utf-8") as f:
            m = re.search(r'^\s*version:\s*"?([\w.-]+)"?', f.read(4000), re.M)
            return m.group(1) if m else "?"
    except OSError:
        return None


def check(found, out):
    out("지금 상태:")
    all_on = True
    for label, skills, tool in found:
        mine = os.path.join(skills, NAME, "SKILL.md")
        deep = os.path.join(skills, "deepdive", "SKILL.md")
        plugins = set()
        if tool:
            plugins = claude_plugins(tool[1]) if tool[0] == "claude" else codex_plugins(tool[1])
        has_skill = os.path.isfile(mine) or bool(plugins & set(PLUGIN_IDS))
        has_deep = os.path.isfile(deep) or any(p.split("@")[0] in DEEPDIVE_PLUGINS for p in plugins)
        bits = ["design %s" % (("있음(%s)" % version_of(mine) if os.path.isfile(mine) else "있음(플러그인)") if has_skill else "없음"),
                "deepdive %s" % ("있음" if has_deep else "없음")]
        if os.path.isfile(mine) and plugins & set(PLUGIN_IDS):
            bits.append("스킬 폴더와 플러그인 두 길로 깔려 있다. 하나만 남긴다")
        out("  %s: %s" % (label, " · ".join(bits)))
        all_on = all_on and has_skill
        if has_skill and not has_deep:
            out("    deepdive 가 없어도 이 스킬은 돈다(같은 장부 도구를 싣고 있다). 요청마다 깊이 점검을 켜려면 deepdive 를 함께 깐다: python3 <deepdive-skill>/install.py --lang ko --hook")
    out("자리가 맞아도 세션이 스킬을 읽어 들이는지는 여기서 알 수 없다. 새 세션에서 「웹 시안 만들어 줘」처럼 시켜, 답이 design 스킬을 읽고 `design.py doctor` 부터 돌리는지 본다.")
    return all_on


def main(argv=None, env=None, out=print):
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(description="design 스킬을 Claude Code 와 Codex 에 깐다.")
    parser.add_argument("--project")
    parser.add_argument("--target", action="append")
    parser.add_argument("--copy", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    if not os.path.isfile(os.path.join(SOURCE, "SKILL.md")):
        out("스킬 폴더를 찾지 못했다: %s" % SOURCE)
        return 2
    found, skipped = targets(args, env)
    for note in skipped:
        out(note)
    if not found:
        out("놓을 자리가 없다.")
        return 1
    if args.check:
        return 0 if check(found, out) else 1
    ok_all = True
    for label, skills, tool in found:
        dst = os.path.join(skills, NAME)
        if not args.dry_run and not args.uninstall:
            os.makedirs(skills, exist_ok=True)
        ok, message = remove(dst, args.dry_run) if args.uninstall else place(dst, args.copy, args.dry_run)
        ok_all = ok_all and ok
        out("%s: %s" % (label, message))
    if not args.uninstall and not args.dry_run:
        out("")
        check(found, out)
    return 0 if ok_all else 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    sys.exit(main())
