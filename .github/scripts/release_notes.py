"""Release notes for an upstream merge: release_notes.py BASE NEW SHORT_SHA.

Lists the upstream pull requests and direct commits between BASE and NEW,
following upstream's first-parent history. Reads PR titles with `gh api`.
"""
import json
import os
import re
import subprocess
import sys

base, new, short = sys.argv[1:4]
repo = os.environ["UPSTREAM_REPO"]
image = f"ghcr.io/{os.environ['GITHUB_REPOSITORY'].lower()}"


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def pr(number):
    try:
        out = subprocess.run(["gh", "api", f"repos/{repo}/pulls/{number}"],
                             check=True, capture_output=True, text=True).stdout
        d = json.loads(out)
        return d["title"], d["user"]["login"]
    except (subprocess.CalledProcessError, KeyError, ValueError):
        return None, None


prs, direct = [], []
for line in git("log", "--first-parent", "--reverse", "--format=%h%x09%s", f"{base}..{new}").splitlines():
    sha, subject = line.split("\t", 1)
    m = re.match(r"Merge pull request #(\d+)", subject)
    if m:
        title, author = pr(m.group(1))
        prs.append((m.group(1), title or subject, author))
    else:
        direct.append((sha, subject))

def flags(rev):
    """Server options and engine environment variables defined at rev."""
    text = ""
    files = git("ls-tree", "-r", "--name-only", rev, "src", "shifter_serve").split()
    for path in ("serve.py", "compaction.py", *files):
        if path.endswith((".py", ".cpp", ".hpp")):
            text += git("show", f"{rev}:{path}")
    opts = set(re.findall(r'add_argument\(\s*"(--[a-z0-9-]+)"', text))
    # Any ENGINE_*/QWEN*_ string literal: variables are read through getenv() and helpers.
    envs = set(re.findall(r'"((?:ENGINE|QWEN[0-9]*)_[A-Z0-9_]+)"', text))
    return opts, envs


old_opts, old_envs = flags(base)
new_opts, new_envs = flags(new)
build_files = [f for f in git("diff", "--name-only", base, new).split()
               if f in ("Makefile", "pyproject.toml", "uv.lock", "Dockerfile", ".dockerignore") or f.startswith(("third_party/", "src/shaders/build"))]

day = git("log", "-1", "--format=%cd", "--date=format:%d/%m/%Y", new).strip()
print(f"**Image :** `{image}:sha-{short}` (aussi `latest`)")
print(f"**Source :** `{repo}` `master` jusqu'à `{new[:7]}` ({day}), "
      f"{len(prs)} PR et {len(direct)} commit(s) direct(s).")
print()
if prs:
    print("## PR intégrées")
    for n, title, author in prs:
        who = f" (@{author})" if author else ""
        print(f"- [#{n}](https://github.com/{repo}/pull/{n}) {title}{who}")
    print()
if direct:
    print("## Commits directs")
    for sha, subject in direct:
        print(f"- [`{sha}`](https://github.com/{repo}/commit/{sha}) {subject}")
    print()
changes = [
    ("Nouvelles options du serveur", sorted(new_opts - old_opts)),
    ("Options du serveur supprimées (à retirer de la config llama-swap)", sorted(old_opts - new_opts)),
    ("Nouvelles variables d'environnement du moteur (à passer avec `-e`)", sorted(new_envs - old_envs)),
    ("Variables d'environnement supprimées", sorted(old_envs - new_envs)),
    ("Fichiers de construction modifiés (le build a réussi, mais à surveiller)", build_files),
]
if any(items for _, items in changes):
    print("## À vérifier")
    for label, items in changes:
        if items:
            print(f"- **{label} :** " + ", ".join(f"`{i}`" for i in items))
    print()
print("## Vérifications")
print("- Fusion sans conflit, construction de l'image et tests unitaires du projet : réussis.")
print("- Inférence sur GPU : non testée.")
