"""Read-only Mogo-Lab integration. Run from the MIGI checkout with
PYTHONPATH=. python tools/mogo_lab.py --refresh
Omit --refresh to replay the reviewed revisions. Use --car PATH for offline IPFS.
Outputs are local only. No checkout, wallet access, deployment or domain writes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile
from urllib.request import urlopen

from migi.genesis import GenesisNode

PROFILE = "https://ud.me/mogo-lab.unstoppable"
CID = "QmTLzZhPvNF27yb3YWDE1E6SSKMb1yg1tnF1KbJ4qDQySL"
# Exact previously verified CAR serialization, including the redirect and directory.
CAR_HASH = "03139f12bbed307b1df3f4675f02c930e268b3b8a4b4bfd99b38e48a7cc76004"
REPOS = {
    "MIGI": (759591574, "core", "6ed2645ac15d3199be4054cae3e661d22e228906"),
    "Alchemy-IDE": (928032494, "experimental IDE", "513d821bc9cc345fac11b3676379c0dda7edbb38"),
    "MIGI3": (933763853, "experimental workspace", "6ee63dd29aecd70dec5c2e0c8eeabd33a6a16382"),
    "migi-project": (1205500058, "llama.cpp integration", "61be38eb8262a032ce08e1ab6cc701d51514df49"),
    "Assistant-migi": (761146992, "planned client", "e64e8db21a0bcf4a866f6c9563f8ff59d795cd36"),
}


def fetch(url):
    with urlopen(url, timeout=20) as response:
        return response.read(2_000_000)


def snapshot(refresh, car, get=fetch):
    if hashlib.sha256(car).hexdigest() != CAR_HASH:
        raise ValueError("Unexpected archive bytes. Review the CID and CAR encoding.")
    projects = []
    for name, (repo_id, role, sha) in REPOS.items():
        full = "QSTARMIGI/" + name
        api = "https://api.github.com/repos/" + full
        if refresh:
            info = json.loads(get(api))
            if (info["id"], info["full_name"], info["private"], info["default_branch"]) != (
                repo_id, full, False, "main"
            ):
                raise ValueError("Repository identity, visibility or branch changed: " + full)
            sha = json.loads(get(api + "/commits/main"))["sha"]
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Invalid revision for " + full)
        projects.append(dict(repository=full, id=repo_id, role=role, revision=sha,
                             url=f"https://github.com/{full}/commit/{sha}"))
    return dict(profile=PROFILE, archived_cid=CID, car_sha256=CAR_HASH,
                revisions="refreshed" if refresh else "pinned", projects=projects)


def record(folder, manifest, car):
    folder.mkdir(parents=True, exist_ok=False)
    node = GenesisNode(folder / "genesis.db", allowed_roots=[folder])
    for name, data in (("mogo-lab.car", car),
                       ("repositories.json", json.dumps(manifest, indent=2).encode())):
        path = folder / name
        path.write_bytes(data)
        result = node.inspect_artifact(path)
        if not result.get("execution", {}).get("success"):
            raise RuntimeError("Inspection failed: " + name)
    check = node.store.verify_chain()
    if not check["valid"] or check["checked"] != 2:
        raise RuntimeError(check)
    (folder / "verification.json").write_text(json.dumps(check, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Read current public main revisions")
    parser.add_argument("--car", type=Path)
    args = parser.parse_args()
    data = args.car.read_bytes() if args.car else fetch(
        f"https://gateway.pinata.cloud/ipfs/{CID}?format=car")
    manifest = snapshot(args.refresh, data)
    root = Path(".migi")
    root.mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="mogo-", dir=root)) / "snapshot"
    record(output, manifest, data)
    print(output)
