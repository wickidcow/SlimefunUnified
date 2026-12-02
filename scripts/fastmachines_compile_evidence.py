#!/usr/bin/env python3
"""Validate FastMachines' historical compiler proof without implying registration.

The archived receipt describes the original successful source-only run. Current
CI separately compiles the current staging code. Changes to a wrapper or verifier
must not relabel that old run, or require rewriting its immutable evidence bytes.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET

PROOF = "docs/checkpoints/fastmachines-source-compile-2026-12-02"
BASE = "b048eff7851bf044ddd639b62b9c7d2251d9bf0f"
PACKAGE = "net/guizhanss/fastmachines/"
TEST_CLASS = "net.guizhanss.fastmachines.core.recipes.RecipeCraftingTest"
TEST_NAMES = {
    "alternative stacks combine for one ingredient",
    "insufficient overlapping items are rejected",
    "mixed alternatives are allocated without duplication",
    "multiple crafts produce an exact plan",
}
SHA = re.compile(r"[0-9a-f]{40}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return isinstance(value, str) and DIGEST.fullmatch(value)


def read(root, relative):
    path = root / relative
    require(not any(p.is_symlink() for p in (path, *path.parents) if p.is_relative_to(root)),
            "evidence inputs must not be symlinks: " + relative)
    return path.read_bytes()


def safe_path(value):
    return (isinstance(value, str) and bool(value) and "\\" not in value
            and not value.startswith("/") and PurePosixPath(value).as_posix() == value
            and all(part not in (".", "..") for part in value.split("/")))


def inventory(items, path_key="path", digest_key="sha256"):
    require(isinstance(items, list) and bool(items), "missing evidence inventory")
    result = {}
    for entry in items:
        name = entry[path_key]
        require(safe_path(name) and name not in result and digest(entry[digest_key]),
                "invalid, duplicate or unhashed inventory path")
        result[name] = entry[digest_key]
    return result


def verify(root, addon):
    """Raise on stale/missing/failed compiler proof or an invented runtime claim."""
    root = Path(root)
    require(addon.get("repository") == "wickidcow/SF_FastMachines"
            and addon.get("slug") == "fastmachines", "missing FastMachines manifest entry")
    require(addon.get("status") == "pending" and addon.get("integrated_source_sha") is None
            and addon.get("runtime_validation") == "pending"
            and addon.get("experimental_stage") == "source-compile-verified-not-registered"
            and addon.get("native_registration_evidence") is None,
            "source compilation must remain pending until assembled and registered")
    recorded = addon["experimental_compile_evidence"]
    require(recorded["kind"] == "local-source-compilation" and recorded["unified_base"] == BASE
            and recorded["evidence_path"] == PROOF and recorded["native_registration"] is False
            and recorded["artifact_built"] is False and recorded["runtime_qualified"] is False,
            "historical compile proof is not runtime or artifact evidence")
    for field, expected in (("java_release", 25), ("kotlin_sources", 72),
                            ("class_files", 133), ("upstream_allocation_tests_passed", 4)):
        require(type(recorded[field]) is int and recorded[field] == expected,
                "manifest compiler count differs: " + field)

    blobs = {name: read(root, PROOF + "/" + name) for name in (
        "source-receipt.json", "compile-receipt.json", "compile-api-receipt.json",
        "allocation-tests.xml", "build.log")}
    for name, key in (("source-receipt.json", "source_receipt_sha256"),
                      ("compile-receipt.json", "compile_receipt_sha256"),
                      ("compile-api-receipt.json", "compile_api_receipt_sha256"),
                      ("allocation-tests.xml", "allocation_tests_sha256"),
                      ("build.log", "build_log_sha256")):
        require(digest(recorded[key]) and recorded[key] == hashlib.sha256(blobs[name]).hexdigest(),
                "historical evidence digest differs: " + name)
    source = json.loads(blobs["source-receipt.json"])
    compiled = json.loads(blobs["compile-receipt.json"])
    api = json.loads(blobs["compile-api-receipt.json"])
    review = json.loads(read(root, "licenses/fastmachines/sources.json"))
    pin = read(root, "upstream/fastmachines.sha").decode().strip()
    require(bool(SHA.fullmatch(pin)) and all(value == pin for value in (
        addon["baseline_source_sha"], addon["experimental_source_sha"], source["commit"],
        compiled["source_pin"], review["fastmachines"]["commit"])), "FastMachines source pin differs")
    require(review["fastmachines"]["repository"] == addon["repository"]
            and bool(SHA.fullmatch(source["source_tree"]))
            and source["source_tree"] == compiled["source_tree"] == review["fastmachines"]["tree"],
            "reviewed source tree differs")
    require(source["shared_source_pins"] == compiled["shared_source_pins"] == review["shared_inputs"],
            "shared compiler/source pins differ")
    for key, filename in (("core", "legacy-core.sha"), ("infinityexpansion2", "infinityexpansion2.sha")):
        shared = read(root, "upstream/" + filename).decode().strip()
        require(bool(SHA.fullmatch(shared)) and source["shared_source_pins"][key] == shared,
                "stale shared source pin: " + key)
    require(source["compile_status"] == "not-run" and compiled["compile_status"] == "passed"
            and compiled["java_release"] == 25 and compiled["kotlin_compiler"] == "2.3.21"
            and source["shared_source_pins"]["java_release"] == 25
            and source["shared_source_pins"]["kotlin_compiler"] == "2.3.21"
            and source["shared_source_pins"]["paper_api_selector"] == "26.3.build.+"
            and source["module"] == compiled["module"] == "fastmachines"
            and source["schema"] == compiled["schema"] == 1,
            "missing successful Java25/Paper26.3 compiler evidence")
    require(all(item[key] is False for item in (source, compiled, review["fastmachines"])
                for key in ("runtime_registered", "artifact_built"))
            and compiled["runtime_qualified"] is False,
            "source compiler receipt cannot claim registration, packaging or gameplay")
    require(compiled["source_receipt_sha256"] == recorded["source_receipt_sha256"]
            and compiled["compile_api_receipt_sha256"] == recorded["compile_api_receipt_sha256"],
            "compiler proof is not bound to source/API receipts")

    staged = inventory(source["staged_files"])
    upstream = inventory(source["files"], "upstream_path", "upstream_sha256")
    mapped = inventory(source["files"], "staged_path", "staged_sha256")
    require(len(staged) == 96 and len(upstream) == 86 and len(mapped) == 86
            and all(staged.get(path) == value for path, value in mapped.items())
            and all(bool(SHA.fullmatch(entry["git_blob"])) for entry in source["files"]),
            "incomplete staged source/resource/compiler inventory")
    for entry in source["files"]:
        original = entry["upstream_path"]
        if original.startswith("src/main/resources/"):
            expected_path = ("src/main/resources/unified/addons/fastmachines/"
                             + original.removeprefix("src/main/resources/"))
        elif original.startswith(("src/main/kotlin/", "src/test/kotlin/")):
            expected_path = original
        else:
            expected_path = "provenance/upstream/" + original
        require(entry["staged_path"] == expected_path,
                "upstream source/resource is not staged at its reviewed compilation path")
    main_sources = [name for name in upstream if name.startswith("src/main/kotlin/")]
    test_sources = [entry for entry in source["files"] if entry["upstream_path"].startswith("src/test/")]
    resources = [name.removeprefix("src/main/resources/") for name in upstream
                 if name.startswith("src/main/resources/")]
    require(len(main_sources) == source["kotlin_files"] == review["fastmachines"]["kotlin_files"] == 72
            and all(name.startswith("src/main/kotlin/" + PACKAGE) and name.endswith(".kt") for name in main_sources)
            and len(test_sources) == source["test_kotlin_files"] == review["fastmachines"]["test_kotlin_files"] == 1
            and test_sources[0]["upstream_path"] == "src/test/kotlin/" + PACKAGE + "core/recipes/RecipeCraftingTest.kt"
            and test_sources[0]["upstream_sha256"] == test_sources[0]["staged_sha256"]
            and len(resources) == 8 and sorted(resources) == source["resources"] == review["fastmachines"]["resources"],
            "72 implementation sources, unmodified allocation test or eight resources missing")
    for key in ("shared_root_build_sha256", "shared_root_settings_sha256"):
        require(digest(source[key]), "missing historical compiler input digest")
    # These are original staged inputs, not an assertion that today's tools have
    # identical bytes. Their hashes remain in the source receipt permanently.
    require({"build.gradle.kts", "verify-staged-source.py", "provenance/licenses/sources.json",
             "provenance/licenses/compile-api-inputs.json"}.issubset(staged),
            "missing historical staging/compiler provenance")
    classes = inventory(compiled["compiled_classes"])
    require(len(classes) == 133 and all(path.startswith(PACKAGE) and path.endswith(".class") for path in classes)
            and {PACKAGE + name for name in ("FastMachines.class", "implementation/items/FMItems.class",
                  "core/recipes/AllocationPlannerKt.class")}.issubset(classes)
            and all(digest(compiled[key]) for key in ("shared_compiled_core_sha256", "shared_compiled_ie2_sha256")),
            "incomplete actual FastMachines/shared class output evidence")

    compile_jars = inventory(compiled["compile_jars"], "file")
    test_jars = inventory(compiled["test_jars"], "file")
    require(all("/" not in name and name.endswith(".jar") for name in (*compile_jars, *test_jars)),
            "invalid compiler/test input inventory")
    paper = recorded["paper_api"]
    require(bool(re.fullmatch(r"paper-api-26\.3\.build\.\d+-stable\.jar", paper["file"]))
            and digest(paper["sha256"]) and compile_jars.get(paper["file"]) == paper["sha256"],
            "missing exact Paper26.3 compiler API")
    require(not any(re.search(r"(?i)(?:magicexpansion|fastmachines|infinityexpansion2|slimefun[-_]?(?:legacy|unified|4))", name)
                    for name in (*compile_jars, *test_jars)),
            "released/excluded implementation used as compiler/test input")
    expected_apis = json.loads(read(root, "licenses/fastmachines/compile-api-inputs.json"))["files"]
    require(compiled["compile_api_views"] == api and len(api) == 3
            and {entry["file"] for entry in api} == set(expected_apis), "optional compile API receipt differs")
    for entry in api:
        expected = expected_apis[entry["file"]]
        require(entry["coordinate"] == expected["coordinate"] and entry["original_sha256"] == expected["sha256"]
                and entry["usage"] == "compile only; never packaged or loaded"
                and compile_jars.get(entry["file"]) == entry["derived_sha256"]
                and digest(entry["derived_sha256"]), "optional API identity or compile-only boundary differs")
        retained = entry["retained_classes"]
        require(isinstance(retained, list) and bool(retained) and len(retained) == len(set(retained))
                and all(safe_path(path) and path.endswith(".class")
                        and any(path.startswith(prefix) for prefix in expected["retained_class_prefixes"])
                        for path in retained),
                "optional API retained classes escape the reviewed provider")

    allocation = compiled["upstream_allocation_tests"]
    require(all(type(allocation[key]) is int and allocation[key] == expected
                for key, expected in (("passed", 4), ("failed", 0), ("skipped", 0)))
            and len(allocation["names"]) == 4 and set(allocation["names"]) == TEST_NAMES
            and allocation["xml_sha256"] == recorded["allocation_tests_sha256"],
            "four successful upstream allocation tests required")
    try:
        suite = ET.fromstring(blobs["allocation-tests.xml"])
    except ET.ParseError as error:
        raise ValueError("invalid allocation test XML") from error
    cases = suite.findall("testcase")
    require(suite.tag == "testsuite" and suite.get("name") == TEST_CLASS
            and all(suite.get(key) == value for key, value in (("tests", "4"), ("failures", "0"),
                                                             ("errors", "0"), ("skipped", "0")))
            and len(cases) == 4 and {case.get("name") for case in cases} == {name + "()" for name in TEST_NAMES}
            and all(case.get("classname") == TEST_CLASS and len(case) == 0 for case in cases),
            "failed, skipped, missing or unrelated allocation test case")
    log = blobs["build.log"].decode("utf-8")
    require("BUILD SUCCESSFUL" in log and "BUILD FAILED" not in log
            and "> Task :unifiedFastMachinesCompile:jar SKIPPED" in log
            and "> Task :unifiedFastMachinesCompile:writeFastMachinesCompileReceipt" in log,
            "successful source-only Gradle completion missing")
