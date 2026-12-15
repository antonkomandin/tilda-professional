"""Build the portable plugin ZIP without including repository automation or user data."""
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

root = Path(__file__).resolve().parents[1]
plugin = root / "plugins" / "tilda-professional"
dest = root / "dist"
dest.mkdir(exist_ok=True)
manifest = json.loads((plugin / "plugin.json").read_text(encoding="utf-8"))
legacy = json.loads((plugin / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
version = manifest["version"]
assert re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version), "Stable SemVer required"
assert manifest["name"] == legacy["name"] == "tilda-professional"
assert legacy["version"] == version
assert manifest["author"]["name"] == legacy["author"]["name"] == "Komandin® Anton"
onboarding = manifest["extensions"]["com.openai"]["onboardingSkill"]
assert onboarding == legacy["extensions"]["com.openai"]["onboardingSkill"]
assert (plugin / onboarding).is_file()
skills = sorted((plugin / "skills").glob("*/SKILL.md"))
assert skills, "No skills"
for skill in skills:
    text = skill.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    fm = text.split("---", 2)[1]
    assert re.search(r"^name:\s*" + re.escape(skill.parent.name) + r"\s*$", fm, re.M)
    assert re.search(r"^description:\s*\S", fm, re.M)
    assert "Komandin® Anton" in text

files = sorted(p for p in plugin.rglob("*") if p.is_file())
root_files = {"plugin.json", ".codex-plugin/plugin.json", "README.md", "AUTHOR.md"}
for file in files:
    assert not file.is_symlink()
    path = file.relative_to(plugin).as_posix()
    assert path in root_files or path.startswith(("skills/", "assets/")), path
    assert not any(part.startswith(".") for part in file.relative_to(plugin).parts if part != ".codex-plugin"), path
    assert file.suffix.lower() not in {".pem", ".key", ".p12", ".env"}, path
    assert file.name not in {"USER_WORKFLOW.md", "PROJECT_RULES.md"}, path

archive = dest / "tilda-professional.zip"
with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
    for f in files:
        info = zipfile.ZipInfo(f.relative_to(plugin).as_posix(), date_time=(2020, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        z.writestr(info, f.read_bytes())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert set(z.namelist()) == {p.relative_to(plugin).as_posix() for p in files}
    for f in files:
        assert z.read(f.relative_to(plugin).as_posix()) == f.read_bytes()
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
(dest / "tilda-professional.zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")
changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
match = re.search(r"^## " + re.escape(version) + r"\s*\n([\s\S]*?)(?=^## |\Z)", changelog, re.M)
assert match and match.group(1).strip(), "Add release notes for this version to CHANGELOG.md"
(dest / "release-notes.md").write_text(match.group(1).strip() + "\n", encoding="utf-8")
print(version)
print(f"{len(skills)} skills, {len(files)} files, SHA-256 {digest}", file=sys.stderr)
