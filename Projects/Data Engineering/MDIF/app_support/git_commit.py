"""MDIF metadata committer (serverless job task).

Used by the mdif-console app: after the wizard writes metadata JSONs into the
sailesh-portfolio git folder, this task commits exactly those files and pushes.
It NEVER stages unrelated changes (the folder routinely carries other dirty
files) and reports every step as a parseable 'STEP' line for the app's live log.

SAFETY: this script NEVER rebases and never rewrites the working tree beyond
what a fast-forward requires. A `pull --rebase --autostash` in an earlier
version dropped the autostash on this workspace-FS-backed repo and reverted
uncommitted work — do not reintroduce rebases here. Integration protocol:
fetch, then `merge --ff-only origin/<branch>` BEFORE committing; if that is
not possible (diverged histories or would touch dirty files) git refuses
without any tree changes, we still commit locally, and the push is deferred.

Job parameters (all templated into the task argv):
  mdif_message  commit message
  mdif_files    comma-separated repo-relative paths ("" = nothing to do)
  mdif_repo     absolute workspace path of the git folder
"""
import argparse
import os
import subprocess
import sys

DEFAULT_REPO = "/Workspace/Users/saileshbattlenet@gmail.com/sailesh-portfolio"


def log(txt):
    print(txt, flush=True)


def git(repo, *args, check=True):
    log(f"STEP git {' '.join(args)}")
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if r.returncode != 0 and check:
        log("ERROR " + (r.stderr or r.stdout).strip()[:800])
        sys.exit(f"git {' '.join(args)} failed")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--message", required=True)
    ap.add_argument("--files", default="")
    ap.add_argument("--repo", default=DEFAULT_REPO)
    a = ap.parse_args()

    files = [f.strip() for f in a.files.split(",") if f.strip()]
    for f in files:
        if not os.path.exists(os.path.join(a.repo, f)):
            log(f"ERROR file missing on compute: {f}")
            sys.exit(f"FILE_MISSING {f}")
    if not files:
        log("STEP nothing to commit (no files given)")
        log("COMMIT_SKIPPED")
        return

    branch = git(a.repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    log(f"STEP branch {branch}, {len(files)} file(s)")

    # commit identity: prefer the repo/compute git config, else a stable bot identity
    name = git(a.repo, "config", "user.name", check=False).stdout.strip() or "MDIF Console"
    email = git(a.repo, "config", "user.email", check=False).stdout.strip() or "mdif-console@users.noreply.github.com"

    # integrate remote work BEFORE committing, fast-forward only. If HEAD and
    # the remote have diverged, or the incoming files carry local uncommitted
    # changes, git refuses with no working-tree changes at all — that is the
    # designed safety valve: we still commit below, but defer the push.
    ff = git(a.repo, "fetch", "origin", branch, check=False)
    if ff.returncode != 0:
        log("WARN fetch failed, continuing without remote integration. " + ff.stderr.strip()[:300])
    else:
        fm = git(a.repo, "merge", "--ff-only", f"origin/{branch}", check=False)
        if fm.returncode == 0:
            behind = git(a.repo, "rev-list", "--count", f"HEAD..origin/{branch}").stdout.strip()
            if behind == "0":
                log("STEP remote already up to date")
            else:
                log(f"STEP fast-forwarded onto origin/{branch}")
        else:
            log("WARN cannot fast-forward onto origin/" + branch + " (diverged). "
                + fm.stderr.strip()[:300])
            log("PUSH_DEFERRED expected — integrate the branch from the Git UI, then push.")

    git(a.repo, "add", "--", *files)
    staged = git(a.repo, "diff", "--cached", "--name-only").stdout.strip()
    if not staged:
        log("STEP nothing staged — files already committed")
        log("COMMIT_SKIPPED")
        return

    git(a.repo, "-c", f"user.name={name}", "-c", f"user.email={email}",
        "commit", "-m", a.message)
    sha = git(a.repo, "rev-parse", "HEAD").stdout.strip()
    log(f"COMMITTED {sha[:10]} on {branch}")

    p = git(a.repo, "push", "origin", branch, check=False)
    if p.returncode == 0:
        log(f"PUSHED {branch} {sha[:10]}")
    else:
        log("PUSH_FAILED commit is local only — push from the Git UI. " + p.stderr.strip()[:400])


if __name__ == "__main__":
    main()
