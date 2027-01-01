"""Read one local Git commit without checkout, filters or hooks."""
import subprocess
from .archive_remote import MAIN, OversizedBlob, oid
from lts_research.config import check


class Pinned:
    offline = True

    def __init__(self, repository, commit):
        self.commit = oid(commit)
        self.git = ["git", "--no-replace-objects", "--git-dir="+str(repository)]
        self.process = None

    def __enter__(self):
        self.process = subprocess.Popen([*self.git, "cat-file", "--batch"],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        return self

    def __exit__(self, *args):
        self.process.stdin.close()
        self.process.stdout.close()
        self.process.wait()

    def head(self, branch):
        check(branch == MAIN, "Use the pinned main snapshot.")
        return self.commit

    def tree(self, commit):
        check(commit == self.commit, "Mixed snapshots.")
        raw = subprocess.check_output([*self.git, "ls-tree", "-rz", commit])
        result = {}
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            meta, path = entry.decode().split("\t", 1)
            mode, kind, sha = meta.split()
            check(kind == "blob" and mode in ("100644","100755") and path not in result,
                  "Unsupported Git object.")
            result[path] = oid(sha)
        return result

    def blob(self, sha, limit=4194304):
        proc = self.process
        proc.stdin.write((oid(sha)+"\n").encode())
        proc.stdin.flush()
        key, kind, size = proc.stdout.readline().decode().split()
        check(key == sha and kind == "blob", "Wrong Git object.")
        n = int(size)
        data = proc.stdout.read(min(n, limit))
        n -= len(data)
        while n > 0:
            part = proc.stdout.read(min(n,65536))
            check(part, "Incomplete Git object.")
            n -= len(part)
        check(proc.stdout.read(1) == b"\n", "Incomplete Git response.")
        if int(size)>limit:
            raise OversizedBlob("Large attachment.")
        return data
