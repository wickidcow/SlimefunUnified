#!/usr/bin/env python3
"""Validate historical addon roster and source-pin invariants without touching upstream."""
import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from . import mobdrops_registration_evidence
    from .fastmachines_compile_evidence import verify as verify_fastmachines_compile
else:
    import mobdrops_registration_evidence
    from fastmachines_compile_evidence import verify as verify_fastmachines_compile

SHA = re.compile(r"[0-9a-f]{40}\Z")
EXCLUDED = "wickidcow/SF_MagicExpansion"
ALLOWED_STATUSES = {"pending", "integrated-compile-verified", "excluded-by-owner"}
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
NETWORKS_PROOF = "integration/evidence/networks-paper-26.3-bootstrap.json"


def verify_mobdrops_source_milestone(root, addon, staged_pin, recorded):
    """Keep the historical source-only receipts intact even after registration."""
    review = json.loads((root / "licenses/mobdrops/sources.json").read_text(encoding="utf-8"))
    source_bytes = (root / "docs/checkpoints/mobdrops-20261202/source-receipt.json").read_bytes()
    compiled_bytes = (root / "docs/checkpoints/mobdrops-20261202/compile-receipt.json").read_bytes()
    source, compiled = json.loads(source_bytes), json.loads(compiled_bytes)
    if (addon.get("experimental_source_sha") != staged_pin or
            review["mobdrops"]["commit"] != staged_pin or
            review["mobdrops"]["repository"] != addon.get("repository") or
            source["commit"] != staged_pin or compiled["source_pin"] != staged_pin or
            compiled["compile_status"] != "passed" or compiled["java_release"] != 25 or
            compiled["configuration_snapshot_tests"] != "passed" or
            source["java_files"] != 7 or len(compiled["compiled_classes"]) != 7 or
            recorded["kind"] != "local-source-compilation" or recorded["java_release"] != 25 or
            recorded["java_sources"] != 7 or recorded["compiled_source_classes"] != 7 or
            recorded["configuration_snapshot_tests"] != "passed" or
            recorded["compile_receipt_sha256"] != hashlib.sha256(compiled_bytes).hexdigest() or
            compiled["source_receipt_sha256"] != hashlib.sha256(source_bytes).hexdigest() or
            recorded["source_receipt_sha256"] != compiled["source_receipt_sha256"] or
            source["runtime_registered"] is not False or source["artifact_built"] is not False or
            compiled["runtime_registered"] is not False or compiled["artifact_built"] is not False or
            recorded["native_registration"] is not False or recorded["artifact_built"] is not False):
        raise ValueError("source pin, compiler receipt or source-only boundary disagrees")


def verify_mobdrops_registration(root, addon):
    """Bind the promoted assembly claim to the complete, preserved native proof."""
    if (addon.get("experimental_stage") != "integrated-experimental-paper-bootstrap-passed" or
            addon.get("native_registration_evidence") != mobdrops_registration_evidence.PROOF_PATH.as_posix()):
        raise ValueError("integrated stage and durable native registration evidence path required")
    recorded = addon["experimental_compile_evidence"]
    if (recorded["artifact_built"] is not True or recorded["native_registration"] is not True or
            recorded["java_release"] != 25):
        raise ValueError("primary evidence must record the compiled artifact and native registration")
    proof = mobdrops_registration_evidence.verify(root, addon)
    if (recorded["revision"] != proof["receipt"]["revision"] or
            recorded["unified_jar_sha256"] != proof["receipt"]["unified_sha256"]):
        raise ValueError("primary assembly revision/artifact differs from the native receipt")


def verify_networks_registration(root, addon):
    """Require the actual combined native receipt before advancing integration."""
    if addon.get("native_registration_evidence") != NETWORKS_PROOF:
        raise ValueError("missing durable native registration evidence path")
    proof = json.loads((root / NETWORKS_PROOF).read_text(encoding="utf-8"))
    receipt = proof["receipt"]
    for key, filename in (("source_sha", "networksexp.sha"), ("core_source_sha", "legacy-core.sha"),
                          ("ie2_source_sha", "infinityexpansion2.sha")):
        if proof[key] != (root / "upstream" / filename).read_text(encoding="utf-8").strip():
            raise ValueError("native registration source pin differs: " + key)
    if (proof["source_sha"] != addon.get("integrated_source_sha") or
            receipt["state"] != "BOOT_RESTART_REGISTRATION_PASSED" or
            receipt["runtime_qualified"] is not False or
            not SHA.fullmatch(receipt["revision"]) or
            not DIGEST.fullmatch(receipt["unified_sha256"]) or
            (receipt["server"]["platform"], receipt["server"]["minecraft"], receipt["server"]["java"])
            != ("paper", "26.3", 25) or
            receipt["policy_ids"] != {"networksexp": "networks", "infinityexpansion2": "infinityexpansion2"}):
        raise ValueError("incomplete combined native registration receipt")
    for phase_name, policy in (("boot", "true"), ("restart", "false")):
        phase = receipt[phase_name]
        for module in ("networksexp", "infinityexpansion2"):
            census = phase["modules"][module]
            if (type(census["registered"]) is not int or type(census["enabled"]) is not int or
                    not 0 < census["enabled"] <= census["registered"] or
                    census["sentinels"] != "4/4" or census["closed"] != "false" or census["bound"] != "true" or
                    any(census[key] != 0 for key in ("duplicate-ids", "identity-mismatches")) or
                    not DIGEST.fullmatch(census["ids-sha256"]) or
                    any(census[key] != policy for key in ("guide-visible", "player-crafting"))):
                raise ValueError("failed native registry/policy census: " + module)
        networks = phase["modules"]["networksexp"]
        ie2 = phase["modules"]["infinityexpansion2"]
        if (type(networks["world-count"]) is not int or networks["world-count"] <= 0 or
                not DIGEST.fullmatch(networks["world-ids-sha256"])):
            raise ValueError("missing loaded-world identity evidence")
        if (ie2["mob-card-recipes"] <= 0 or any(ie2[key] != 0 for key in (
                "mob-card-duplicates", "mob-card-missing", "mob-card-disabled", "mob-card-invalid"))):
            raise ValueError("companion IE2 mob-card registry failed")
        database = phase["database"]
        if (database["path"] != "plugins/Networks/CargoStorageUnits.db" or database["quick_check"] != "ok" or
                database["config_path"] != "plugins/Networks/config.yml" or not database["table_rows"] or
                not all(type(count) is int and count >= 0 for count in database["table_rows"].values()) or
                any(not DIGEST.fullmatch(database[key]) for key in (
                    "schema_sha256", "database_sha256", "config_sha256"))):
            raise ValueError("missing historical Networks SQLite/config evidence")
    before, after = receipt["boot"], receipt["restart"]
    for module in ("networksexp", "infinityexpansion2"):
        for key, value in before["modules"][module].items():
            if key not in ("guide-visible", "player-crafting") and after["modules"][module].get(key) != value:
                raise ValueError("registration/world identities changed on restart: " + module + ":" + key)
    for key in ("path", "quick_check", "schema_sha256", "table_rows", "config_path"):
        if before["database"][key] != after["database"][key]:
            raise ValueError("Networks database changed across empty-world restart: " + key)


def validate(root):
    root = Path(root)
    manifest = json.loads((root / "integration/addons.json").read_text(encoding="utf-8"))
    addons = manifest["addons"]
    scope = manifest["scope"]
    errors = []
    if len(addons) != 44 or scope.get("source_roster_count") != 44:
        errors.append("historical roster must contain exactly 44 entries")
    if scope.get("addons_target_count") != 43:
        errors.append("eligible addon target must be 43")
    if scope.get("excluded_repositories") != [EXCLUDED]:
        errors.append("owner exclusion list must contain only SF_MagicExpansion")
    if scope.get("standalone_repos_read_only") is not True:
        errors.append("upstream repositories must remain read-only")
    for key in ("bundled_loaded_and_functional", "player_access_controls_only"):
        if scope.get(key) is not True:
            errors.append(f"scope policy {key} must remain true")
    if scope.get("stable_release_without_runtime_tests") is not False:
        errors.append("stable releases require actual runtime validation")
    repos = [a.get("repository") for a in addons]
    if len(repos) != len(set(repos)):
        errors.append("duplicate addon repositories")
    slugs = [a.get("slug") for a in addons]
    if len(slugs) != len(set(slugs)):
        errors.append("duplicate addon slugs")
    excluded = [a for a in addons if a.get("status") == "excluded-by-owner"]
    if len(excluded) != 1 or excluded[0].get("repository") != EXCLUDED:
        errors.append("exactly MagicExpansion must be excluded-by-owner")
    for addon in addons:
        repo = addon.get("repository", "<missing>")
        baseline = addon.get("baseline_source_sha")
        integrated = addon.get("integrated_source_sha")
        status = addon.get("status")
        if status not in ALLOWED_STATUSES:
            errors.append(f"{repo}: unknown integration status {status!r}")
        if not isinstance(baseline, str) or not SHA.fullmatch(baseline):
            errors.append(f"{repo}: invalid baseline SHA")
        if repo == EXCLUDED:
            if status != "excluded-by-owner" or integrated is not None:
                errors.append("MagicExpansion must never have an integrated source SHA")
        elif status == "excluded-by-owner":
            errors.append(f"{repo}: unexpected owner exclusion")
        if status == "pending" and integrated is not None:
            errors.append(f"{repo}: pending module has integrated source")
        if status != "pending" and status != "excluded-by-owner":
            if not isinstance(integrated, str) or not SHA.fullmatch(integrated):
                errors.append(f"{repo}: integrated module missing exact source SHA")
    pins = {"wickidcow/SF_ExtraHeads": "extraheads.sha",
            "wickidcow/SF_SoulJars": "souljars.sha",
            "wickidcow/SF_SlimyTreeTaps": "slimytreetaps.sha"}
    ie2 = next((a for a in addons if a.get("slug") == "infinityexpansion2"), {})
    if ie2.get("status") == "integrated-compile-verified":
        pins["wickidcow/SF_InfinityExpansion2"] = "infinityexpansion2.sha"
        # Source compilation alone must not advance the integration count.
        proof_path = root / "integration/evidence/ie2-paper-26.3-bootstrap.json"
        try:
            proof = json.loads(proof_path.read_text(encoding="utf-8"))
            receipt = proof["receipt"]
            if (proof["source_sha"] != ie2.get("integrated_source_sha") or
                    receipt["state"] != "BOOT_RESTART_REGISTRATION_PASSED" or
                    receipt["runtime_qualified"] is not False or
                    not SHA.fullmatch(receipt["revision"]) or
                    not re.fullmatch(r"[0-9a-f]{64}", receipt["unified_sha256"]) or
                    receipt["server"]["minecraft"] != "26.3"):
                raise ValueError("incomplete native registration receipt")
            before, after = receipt["boot"], receipt["restart"]
            for phase in (before, after):
                if (phase["registered"] <= 0 or phase["enabled"] <= 0 or phase["sentinels"] != "4/4" or
                        phase["closed"] != "false" or phase["bound"] != "true" or phase["mob-card-recipes"] <= 0 or
                        any(phase[key] for key in ("duplicate-ids", "identity-mismatches", "mob-card-duplicates",
                                                  "mob-card-missing", "mob-card-disabled", "mob-card-invalid"))):
                    raise ValueError("failed native registration census")
            if any(before[key] != after[key] for key in ("registered", "enabled", "ids-sha256", "mob-card-recipes")):
                raise ValueError("registration changed on restart")
            if any(after[key] != "false" for key in ("guide-visible", "player-crafting")):
                raise ValueError("policy-disabled restart not checked")
        except (OSError, KeyError, TypeError, ValueError) as failure:
            errors.append(f"InfinityExpansion2: native registration evidence required: {failure}")
    # Preserve the source-compile milestone while gating actual promotion on a
    # combined source-built Paper registration/restart receipt, never metadata alone.
    networks = next((a for a in addons if a.get("slug") == "networksexp"), {})
    try:
        networks_pin = (root / "upstream/networksexp.sha").read_text(encoding="utf-8").strip()
        networks_review = json.loads((root / "licenses/networksexp/sources.json").read_text(encoding="utf-8"))
        if (not SHA.fullmatch(networks_pin) or
                networks.get("experimental_source_sha") != networks_pin or
                networks_review["networks"]["commit"] != networks_pin or
                networks_review["networks"]["repository"] != networks.get("repository")):
            raise ValueError("reviewed source, experimental manifest and staged pin disagree")
        if networks.get("status") == "integrated-compile-verified":
            pins["wickidcow/SF_NetworksExp"] = "networksexp.sha"
            if networks.get("experimental_stage") != "integrated-experimental-paper-bootstrap-passed":
                raise ValueError("native registration evidence required before source compilation leaves pending")
            verify_networks_registration(root, networks)
        elif (networks.get("status") != "pending" or networks.get("integrated_source_sha") is not None or
                networks.get("experimental_stage") != "source-compile-verified-not-registered"):
            raise ValueError("source compilation must remain pending until assembled and registered")
    except (OSError, KeyError, TypeError, ValueError) as failure:
        errors.append(f"Networks: native registration or isolated source milestone invalid: {failure}")
    fastmachines = next((a for a in addons if a.get("slug") == "fastmachines"), {})
    try:
        verify_fastmachines_compile(root, fastmachines)
    except (OSError, KeyError, TypeError, ValueError) as failure:
        errors.append(f"FastMachines: invalid compiled-source milestone: {failure}")
    # MobDrops' source-only milestone remains historical evidence. Actual
    # promotion requires a separate, complete combined native registration proof.
    mobdrops = [a for a in addons if a.get("repository") == "wickidcow/SF_MobDrops"]
    staged_pin_path = root / "upstream/mobdrops.sha"
    if len(mobdrops) != 1 or not staged_pin_path.is_file():
        errors.append("MobDrops: missing historical entry or staged source pin")
    else:
        staged_pin = staged_pin_path.read_text(encoding="utf-8").strip()
        if not SHA.fullmatch(staged_pin) or staged_pin != mobdrops[0].get("baseline_source_sha"):
            errors.append("MobDrops: staged source pin disagrees with historical baseline")
        addon = mobdrops[0]
        integrated = addon.get("status") == "integrated-compile-verified"
        milestone_key = "source_compile_milestone" if integrated else "experimental_compile_evidence"
        source_verified = False
        try:
            verify_mobdrops_source_milestone(root, addon, staged_pin, addon[milestone_key])
            source_verified = staged_pin == addon.get("baseline_source_sha")
        except (OSError, KeyError, TypeError, ValueError) as failure:
            errors.append(f"MobDrops: invalid compiled-source milestone: {failure}")
        if integrated:
            try:
                verify_mobdrops_registration(root, addon)
                if source_verified:
                    pins["wickidcow/SF_MobDrops"] = "mobdrops.sha"
            except (OSError, KeyError, TypeError, ValueError, AttributeError) as failure:
                errors.append(f"MobDrops: native registration evidence required: {failure}")
        elif (addon.get("status") != "pending" or addon.get("integrated_source_sha") is not None or
                addon.get("experimental_stage") != "source-compile-verified-not-registered"):
            errors.append("MobDrops: source compilation must remain pending until assembled and registered")
    # A manifest entry is not an integration until the one-JAR assembler has a source pin.
    # Reject phantom integrated modules that would inflate progress reporting.
    for addon in addons:
        if addon.get("status") == "integrated-compile-verified" and addon.get("repository") not in pins:
            errors.append(f"{addon.get('repository')}: marked integrated but absent from pinned assembly")
    for repo, filename in pins.items():
        matches = [a for a in addons if a.get("repository") == repo]
        if len(matches) != 1:
            errors.append(f"{repo}: missing from manifest")
            continue
        pin = (root / "upstream" / filename).read_text(encoding="utf-8").strip()
        if not SHA.fullmatch(pin) or matches[0].get("integrated_source_sha") != pin:
            errors.append(f"{repo}: manifest and build source pins disagree")
    core_pin = (root / "upstream/legacy-core.sha").read_text(encoding="utf-8").strip()
    if not SHA.fullmatch(core_pin):
        errors.append("invalid core source pin")
    return errors


if __name__ == "__main__":
    problems = validate(Path(__file__).resolve().parent.parent)
    for problem in problems:
        print("FAIL:", problem, file=sys.stderr)
    if not problems:
        print("PASS: 44 historical / 43 eligible; exclusion and integrated source pins consistent")
    raise SystemExit(bool(problems))
