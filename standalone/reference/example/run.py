"""Build and compare two tiny programs in a temporary folder. Requires Mono and Python 3.11+."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CECIL = "71c8b01208ab37a5164f5bacd69054899db9fc00f2da87dbd07dc1ee40fc06a8"
NUGET = "https://api.nuget.org/v3-flatcontainer/mono.cecil/0.11.5/mono.cecil.0.11.5.nupkg"


def compiler_library():
    local = HERE.parents[1] / "managed" / "Mono.Cecil.dll"
    if local.is_file():
        data = local.read_bytes()
    else:
        print("Fetching Mono.Cecil 0.11.5 from NuGet")
        with urlopen(NUGET, timeout=30) as response:
            package = response.read(2_000_000)
        if sha256(package).hexdigest() != "9cf1706f35b4f209c28da7417608bed7a307621b0f0179c52258af78bc4668d0":
            raise SystemExit("Unexpected NuGet package digest")
        with ZipFile(BytesIO(package)) as archive:
            data = archive.read("lib/net40/Mono.Cecil.dll")
    if sha256(data).hexdigest() != CECIL:
        raise SystemExit("Expected the net40 build of Mono.Cecil 0.11.5")
    return data


def main():
    with tempfile.TemporaryDirectory() as folder:
        def build(name, *options):
            subprocess.run(["mcs", *options, HERE / name], cwd=folder, check=True)

        (Path(folder) / "Mono.Cecil.dll").write_bytes(compiler_library())
        build("Card.cs", "-out:Card.exe")
        build("Labels.cs", "-target:library", "-out:Labels.dll")
        build("Link.cs", "-r:Mono.Cecil.dll", "-out:Link.exe")
        subprocess.run(["mono", "Link.exe"], cwd=folder, check=True)
        for program, first in [("Card.exe", "Boss120"), ("LinkedCard.exe", "Lv100 / Boss120")]:
            lines = subprocess.check_output(["mono", program], cwd=folder, text=True).splitlines()
            print(program, *lines, sep="\n  ")
            if lines != [first + " (rating 120)", "Boss80 (rating 80)"]:
                raise SystemExit("Unexpected caption or rating")
        print("PASS")


if __name__ == "__main__":
    main()
