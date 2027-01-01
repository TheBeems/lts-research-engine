"""Private fixture settings for projects and isolated archive adapters."""
from lts_research import document


def set_archive(root, archive):
    data = document.load(root)
    data.update(archive=archive, localOnly=False)
    (root/".lts/config.toml").write_bytes(document.encode(data))
