"""Collect the two packages and their original workbook test from one upstream run."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import zipfile


REPO = "conda-forge/excelcsvparsehelper-feedstock"
API = f"repos/{REPO}/actions"
PACKAGE = "excelcsvparsehelper"


def api(path):
    return json.loads(subprocess.check_output(["gh", "api", f"{API}/{path}"]))


def unpack(bundle, destination):
    packages = []
    with tarfile.open(bundle, "r|zst") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if path.parent == PurePosixPath("noarch") and path.match(f"{PACKAGE}-*.conda") and member.isfile():
                packages.append(destination / path.name)
                with packages[-1].open("xb") as out:
                    shutil.copyfileobj(archive.extractfile(member), out)
    package, = packages
    with zipfile.ZipFile(package) as archive:
        info_name, = [name for name in archive.namelist() if name.startswith("info-") and name.endswith(".tar.zst")]
        with archive.open(info_name) as info, tarfile.open(fileobj=info, mode="r|zst") as metadata:
            files = {m.name: metadata.extractfile(m).read() for m in metadata
                     if m.isfile() and m.name in {"info/index.json", "info/recipe/run_test.py"}}
    return json.loads(files["info/index.json"]), files["info/recipe/run_test.py"]


def main():
    run_id = int(sys.argv[1])
    run = api(f"runs/{run_id}")
    # PR #22's original comparison used the standard feedstock build as a reusable workflow.
    original_matrix = (run_id == 48179618892 and run["path"] == ".github/workflows/test-candidates.yml"
                       and run["head_sha"] == "7ea62188f04cf9193751b50dd55047f3474a9a34")
    if (run["repository"]["full_name"] != REPO or run["event"] not in {"push", "pull_request"}
            or run["conclusion"] != "success"
            or not (original_matrix or run["path"] == ".github/workflows/conda-build.yml")):
        raise SystemExit("Select a completed, successful upstream package build.")
    print(f"{run['html_url']} attempt {run['run_attempt']} at {run['head_sha']}", flush=True)
    destination = Path("channel/noarch")
    destination.mkdir(parents=True)
    tests = []
    with TemporaryDirectory() as tmp:
        for platform, constraint in [("linux_64_", "__unix"), ("win_64_", "__win")]:
            name = f"excelcsvparsehelper-feedstock_conda_pkgs_{run_id}_{platform}.tar.zst"
            artifacts = api(f"runs/{run_id}/artifacts?name={name}")["artifacts"]
            candidates = [a for a in artifacts if not a["expired"] and a["name"] == name
                          and a["workflow_run"]["id"] == run_id
                          and a["workflow_run"]["head_sha"] == run["head_sha"]]
            if len(candidates) != 1:
                raise SystemExit(f"Expected one available {name} from the selected commit.")
            artifact = candidates[0]
            archive = Path(tmp) / name
            with archive.open("wb") as out:
                subprocess.run(["gh", "api", f"{API}/artifacts/{artifact['id']}/zip"], stdout=out, check=True)
            with archive.open("rb") as source:
                digest = hashlib.file_digest(source, "sha256").hexdigest()
            if artifact["digest"] != f"sha256:{digest}":
                raise SystemExit(f"Digest mismatch for {name}")
            info, workbook = unpack(archive, destination)
            if info["name"] != PACKAGE or info["subdir"] != "noarch" or constraint not in info["depends"]:
                raise SystemExit(f"Unexpected package in {name}: {info}")
            tests.append(workbook.replace(b"\r\n", b"\n"))
            print(f"{platform} {info['name']} {info['version']} {info['build']} from artifact {artifact['id']}")
    if tests[0] != tests[1]:
        raise SystemExit("The packages contain different workbook tests.")
    Path("channel/run_test.py").write_bytes(tests[0])
    print("Packaged recipe/run_test.py SHA-256:", hashlib.sha256(tests[0]).hexdigest())


if __name__ == "__main__":
    main()
