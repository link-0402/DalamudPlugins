"""Update the Plappy entry from its latest published package and tagged notes."""

import io
import json
import re
import subprocess
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path


def fetch(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read()


def notes_for(source, version):
    header = f'new("{version}",'
    if source.count(header) != 1:
        raise ValueError(f"Missing or ambiguous changelog for {version}")
    block, end, _ = source.split(header)[1].partition("]),")
    lines = [line.strip() for line in block.splitlines() if line.strip()]
    if not end or len(lines) < 2 or lines[0] != "[":
        raise ValueError("Unexpected changelog layout")
    notes = [f"### {version}"]
    for line in lines[1:]:
        match = re.fullmatch(r'(?:Highlight|Entry)\((".*")\),?', line)
        if not match:
            raise ValueError(f"Unexpected changelog entry {line}")
        notes.append("- " + json.loads(match[1]))
    return "\n".join(notes)


def main():
    path = Path("repo.json")
    entries = json.loads(path.read_bytes())
    entry, = [item for item in entries if item["InternalName"] == "Plappy"]
    release = json.loads(subprocess.check_output(
        ["gh", "api", "repos/link-0402/Plappy/releases/latest"]
    ))
    tag = release["tag_name"]
    if not re.fullmatch(r"v\d+\.\d+\.\d+(?:\.\d+)?", tag):
        raise ValueError(f"Invalid release tag {tag}")
    version = tag[1:]
    target = version + ".0" if version.count(".") == 2 else version
    if tuple(map(int, target.split("."))) <= tuple(map(int, entry["AssemblyVersion"].split("."))):
        print(f"Already at {entry['AssemblyVersion']} or newer")
        return

    package = fetch(f"https://github.com/link-0402/Plappy/releases/download/{tag}/Plappy.zip")
    with zipfile.ZipFile(io.BytesIO(package)) as archive:
        manifest = json.loads(archive.read("Plappy.json"))
    if manifest["InternalName"] != "Plappy" or manifest["AssemblyVersion"] != target:
        raise ValueError("Package does not match release tag")

    source = fetch(f"https://raw.githubusercontent.com/link-0402/Plappy/{tag}/Plappy/Windows/Changelog.cs")
    # Plappy's changelog uses the first three components of the assembly version.
    notes = notes_for(source.decode("utf-8-sig"), target.rsplit(".", 1)[0])
    entry["AssemblyVersion"] = target
    entry["DalamudApiLevel"] = manifest["DalamudApiLevel"]
    entry["LastUpdate"] = int(datetime.fromisoformat(release["published_at"]).timestamp())
    entry["Changelog"] = notes + "\n\n" + entry["Changelog"]
    with path.open("w", encoding="utf-8", newline="\n") as output:
        json.dump(entries, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(f"Updated Plappy to {target}")


if __name__ == "__main__":
    main()
