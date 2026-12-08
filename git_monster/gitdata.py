"""Read commits from git: this is where "your git activity" comes from."""
import subprocess
from datetime import datetime, timezone

from . import config as C


def commits_between(repo, since, until):
    """Commits in repo with since < committer time <= until, as [(datetime, subject)].

    Returns [] if `repo` isn't a git repo or has no commits yet.
    """
    cmd = ["git", "-C", repo, "log", "--all", "--no-merges",
           "--since", str(int(since.timestamp())), "--until", str(int(until.timestamp())),
           "--format=%ct%x09%s"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    commits = []
    for line in out.splitlines():
        ts, _, subject = line.partition("\t")
        when = datetime.fromtimestamp(int(ts), tz=timezone.utc)
        if when <= since or when > until:
            continue
        if any(subject.startswith(p) for p in C.IGNORE_SUBJECTS):
            continue                      # the monster's own bot commits don't count
        commits.append((when, subject))
    return commits
