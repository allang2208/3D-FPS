"""Materialize only a master edition's actual inputs. No NAS, historic assembly scripts or UE.
Use an empty, local work directory. Existing paths are never overwritten.
"""
import argparse, hashlib, json, shutil, zlib
from pathlib import Path
from rebuild import ROOT, LIBRARY, check, regular


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def checkout(project, dest, group=None, inputs=False, preserved=False, source_root=None):
    src = ROOT/"SourceAssets" if source_root is None else Path(source_root).resolve(strict=True)
    library = src/LIBRARY
    check(dest.is_relative_to((ROOT/"Work").resolve()) and not dest.exists(), "choose a new Work subfolder")
    check(Path(project).name == project, "edition name")
    index = regular(library, "Editions/"+project+".json")
    plan = json.loads(index.read_bytes())
    files = {}
    selected = {}
    for rel, spec in ({} if preserved else plan["sources"]).items():
        if group and not Path(rel).relative_to(project).is_relative_to(group):
            continue
        recipe = regular(src, spec["recipe"])
        check(checksum(recipe) == spec["recipe_sha256"], str(recipe))
        info = json.loads(zlib.decompress(recipe.read_bytes()))
        check(info["scene"] == rel and spec["sha256"] == info["editable"], rel)
        selected[rel] = spec
        files[rel] = (regular(src, rel), info["editable"])
        files[spec["recipe"]] = (recipe, spec["recipe_sha256"])
        for _, texture, _, _ in info["images"]:
            files[texture] = (regular(src, texture), Path(texture).stem)
        for dep in spec["dependencies"]:
            record = plan["shared"][dep]
            files[dep] = (regular(src, record["source"]), record["sha256"])
    selected_inputs = {}
    input_routes = {}
    if inputs:
        check(group, "select a specific input file or folder with --group")
        physical = plan.get("inputs", {})
        wanted = {rel for rel in physical if Path(rel).relative_to(project).is_relative_to(group)}
        for alias, source in plan.get("input_routes", {}).items():
            check(alias not in physical and source in physical, "invalid input route "+alias)
            check(all(".." not in Path(v).parts and Path(v).is_relative_to(project)
                      for v in (alias, source)), "input route escapes edition")
            if Path(alias).relative_to(project).is_relative_to(group) or source in wanted:
                wanted.add(source)
                input_routes[alias] = source
        for rel, record in physical.items():
            if rel not in wanted:
                continue
            source = regular(src, rel)
            check(source.stat().st_size == record["bytes"], "changed input "+rel)
            files[rel] = (source, record["sha256"])
            selected_inputs[rel] = record
        check(selected_inputs, "no JSON input in this group")
    originals = {}
    if preserved:
        check(not inputs, "select either stored references or JSON inputs")
        for rel, spec in plan.get("preserved", {}).items():
            if group and not Path(rel).relative_to(project).is_relative_to(group):
                continue
            originals[rel] = spec
            files[rel] = (regular(src, rel), spec["sha256"])
            # These historical files were captured a level deeper. Place the
            # library at the embedded relative path within the work copy only.
            for dep in spec["dependencies"]:
                record = plan["shared"][dep]
                files[project+"/"+dep] = (regular(src,record["source"]),record["sha256"])
    check(selected or selected_inputs or originals, "empty selection")
    dest.mkdir(parents=True)
    out = dest/"SourceAssets"
    for rel, (source, expected) in files.items():
        target = out/rel
        check(target.resolve().is_relative_to(out), rel)
        target.parent.mkdir(parents=True,exist_ok=True)
        with source.open("rb") as s, target.open("xb") as t:
            shutil.copyfileobj(s,t,4*1024*1024)
        check(checksum(target) == expected, "changed input "+rel)
    result = out/index.relative_to(src)
    result.parent.mkdir(parents=True,exist_ok=True)
    with result.open("x",encoding="utf-8") as f:
        scoped = {**plan, "sources":selected, "inputs":selected_inputs, "preserved":originals}
        if "input_routes" in plan:
            scoped["input_routes"] = input_routes
        scoped["groups"] = {key:[path for path in group_paths if path in selected]
                            for key,group_paths in plan.get("groups", {}).items()
                            if any(path in selected for path in group_paths)}
        json.dump(scoped,f,ensure_ascii=False,indent=2)
    print(result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project")
    cli.add_argument("dest",type=Path)
    cli.add_argument("--source-root",type=Path,help="Physical SourceAssets root containing this edition")
    cli.add_argument("--group",help="Optional directory within the edition, e.g. IndexClearanceV4/AKM")
    cli.add_argument("--inputs",action="store_true",help="Include indexed JSON inputs for the selected file or group")
    cli.add_argument("--preserved",action="store_true",help="Extract historical pose references and their nested libraries")
    args = cli.parse_args()
    checkout(args.project,args.dest.resolve(),args.group,args.inputs,args.preserved,args.source_root)
