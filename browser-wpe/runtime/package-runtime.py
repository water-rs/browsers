#!/usr/bin/env python3

import argparse
import datetime
import filecmp
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import typing
import zipfile


SYSTEM_LIBRARIES = {
    "ld-linux-aarch64.so.1",
    "ld-linux-x86-64.so.2",
    "libc.so.6",
    "libdl.so.2",
    "libm.so.6",
    "libpthread.so.0",
    "libresolv.so.2",
    "librt.so.1",
}

SYSTEM_GRAPHICS_LIBRARIES = {
    "libEGL.so.1",
    "libGL.so.1",
    "libGLESv2.so.2",
    "libGLX.so.0",
    "libGLdispatch.so.0",
    "libOpenGL.so.0",
    "libvulkan.so.1",
}

SANDBOX_TOOLS = {
    pathlib.Path("/usr/bin/bwrap"): "bubblewrap >= 0.3.1",
    pathlib.Path("/usr/bin/xdg-dbus-proxy"): "xdg-dbus-proxy",
}


def run(*arguments: str) -> str:
    return subprocess.run(
        arguments,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    ).stdout


def is_elf(path: pathlib.Path) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    with path.open("rb") as source:
        return source.read(4) == b"\x7fELF"


def copy_file(source: pathlib.Path, destination: pathlib.Path) -> pathlib.Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if not filecmp.cmp(source, destination, shallow=False):
            raise RuntimeError(
                f"runtime dependency collision at {destination}: {source}"
            )
        return destination
    shutil.copy2(source, destination)
    return destination


class Dependency(typing.NamedTuple):
    """A shared library under the name the runtime loads it by, together with
    the file that name resolves to.

    Both are needed to ask `dpkg` who owns it, and neither answers on its own.
    `zlib1g` ships `libz.so.1.2.11` and leaves the `libz.so.1` the loader
    follows to `ldconfig`, so only the resolved file is owned; the SONAME link
    is owned for `libcom-err2`, and a package is free to ship one, the other or
    both."""

    loaded: pathlib.Path
    real: pathlib.Path


def merged_usr_alias(path: pathlib.Path) -> pathlib.Path | None:
    """The same file spelled across the merged-`/usr` symlinks, or `None` when
    it is not under one.

    `dpkg` answers for the pathnames its packages declared, and the ones that
    predate the `/usr` merge still declare `/lib/...` for a file that is
    reached through `/usr/lib/...` — `libcom-err2`, `zlib1g` and `libselinux1`
    among them, while most of the archive has moved. `pathlib.resolve` walks
    those symlinks like any other, so a perfectly ordinary lookup arrives at a
    spelling the database has never heard of. Which directories are merged is
    read off the filesystem rather than listed here."""
    parts = path.parts
    if len(parts) < 3:
        return None
    if parts[1] == "usr":
        directory = pathlib.Path("/", parts[2])
        alias = pathlib.Path("/", *parts[2:])
    else:
        directory = pathlib.Path("/", parts[1])
        alias = pathlib.Path("/usr", *parts[1:])
    if not directory.is_symlink():
        return None
    if pathlib.Path("/", os.readlink(directory)) != pathlib.Path("/usr", directory.name):
        return None
    return alias


def dpkg_owner(path: pathlib.Path) -> str | None:
    result = subprocess.run(
        ["dpkg-query", "-S", str(path)],
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode != 0:
        return None
    return result.stdout.split(":", maxsplit=1)[0].split(",", maxsplit=1)[0]


def package_owner(dependency: Dependency) -> str:
    """The Debian package a runtime dependency came from.

    The loaded name is asked about first, because that is the file the runtime
    actually opens and the one a package declares when it ships its own SONAME
    link; the resolved file answers for the packages that let `ldconfig` make
    that link. Each is also tried under its merged-`/usr` spelling."""
    candidates: list[pathlib.Path] = []
    for path in (dependency.loaded, dependency.real):
        for candidate in (path, merged_usr_alias(path)):
            if candidate is not None and candidate not in candidates:
                candidates.append(candidate)
    for candidate in candidates:
        owner = dpkg_owner(candidate)
        if owner is not None:
            return owner
    unowned = ", ".join(str(candidate) for candidate in candidates)
    raise RuntimeError(
        f"runtime dependency {dependency.loaded} has no Debian package owner: "
        f"dpkg-query -S knows none of {unowned}"
    )


def copy_plugin_packages(
    root: pathlib.Path,
) -> tuple[list[pathlib.Path], set[Dependency]]:
    copied = []
    sources = set()
    for package in ("gstreamer1.0-plugins-base", "gstreamer1.0-plugins-good"):
        for name in run("dpkg-query", "-L", package).splitlines():
            source = pathlib.Path(name)
            if (
                source.is_file()
                and source.suffix == ".so"
                and "gstreamer-1.0" in source.parts
            ):
                sources.add(Dependency(source, source.resolve()))
                copied.append(
                    copy_file(source, root / "lib/gstreamer-1.0" / source.name)
                )

    multiarch = run("dpkg-architecture", "-qDEB_HOST_MULTIARCH").strip()
    scanner = pathlib.Path(
        f"/usr/lib/{multiarch}/gstreamer1.0/gstreamer-1.0/gst-plugin-scanner"
    )
    sources.add(Dependency(scanner, scanner.resolve()))
    copied.append(
        copy_file(scanner, root / "libexec/gstreamer-1.0/gst-plugin-scanner")
    )
    modules = pathlib.Path(f"/usr/lib/{multiarch}/gio/modules")
    for source in sorted(modules.glob("*.so")):
        sources.add(Dependency(source, source.resolve()))
        copied.append(copy_file(source, root / "lib/gio/modules" / source.name))
    copied += copy_settings_schemas(root)
    return copied, sources


def copy_settings_schemas(root: pathlib.Path) -> list[pathlib.Path]:
    """Stages the GSettings schemas the GIO modules above read.

    Those modules are not optional decoration: the network process loads them,
    and the ones that consult GSettings — the proxy resolver above all — call
    `g_settings_new`, which is a `g_error` and therefore fatal when no schema
    source exists anywhere. A runtime that ships the modules and not their
    schemas kills its own network process the first time a page is fetched over
    the network, which is exactly what the real-engine tests saw:

        GLib-GIO-ERROR **: No GSettings schemas are installed on the system

    So the schemas travel with the modules. `XDG_DATA_DIRS` names the packaged
    `share` directory first — `water_wpe_configure_runtime_paths` puts it in
    front of the host's — so a compiled source there is the one the runtime
    finds, whatever the host it is staged on has or has not installed.
    """
    staged = root / "share/glib-2.0/schemas"
    installed = pathlib.Path("/usr/share/glib-2.0/schemas")
    # `glib-compile-schemas` reads three kinds of file, and a schema is only as
    # portable as the definitions it refers to: `org.gnome.system.proxy` names
    # `<enum id='org.gnome.desktop.GDesktopProxyMode'>`, which lives in an
    # `.enums.xml` beside it. Copying only the schemas left every enum-using
    # file uncompilable.
    copied = [
        copy_file(source, staged / source.name)
        for pattern in ("*.gschema.xml", "*.enums.xml", "*.gschema.override")
        for source in sorted(installed.glob(pattern))
    ]
    if not copied:
        raise RuntimeError(
            f"no GSettings schemas to package: {installed} is empty, so the "
            "runtime's GIO modules would abort the first time they read one"
        )
    # `--strict` because the default is to report a file it cannot compile, skip
    # it, and exit successfully — which is how a runtime shipped a schema source
    # with the proxy schema quietly missing from it.
    run("glib-compile-schemas", "--strict", str(staged))
    copied.append(staged / "gschemas.compiled")
    verify_settings_schemas(staged)
    return copied


def verify_settings_schemas(staged: pathlib.Path) -> None:
    """Fails the build unless the packaged source really carries the schemas.

    The question is about the artifact, not about the machine that built it, so
    the host's own schemas are taken out of the search path first: `XDG_DATA_DIRS`
    is pointed at the packaged `share` directory alone, the directory
    `water_wpe_configure_runtime_paths` puts first when the runtime runs.
    """
    share = staged.parent.parent
    listed = subprocess.run(
        ("gsettings", "--schemadir", str(staged), "list-schemas"),
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        env={
            **os.environ,
            "XDG_DATA_DIRS": str(share),
            "GSETTINGS_SCHEMA_DIR": str(staged),
        },
    ).stdout.split()
    # The proxy resolver is the module that reads GSettings on every network
    # load, so its schema is the one whose absence kills the network process.
    missing = [name for name in ("org.gnome.system.proxy",) if name not in listed]
    if missing:
        raise RuntimeError(
            f"the packaged schema source at {staged} is missing "
            f"{', '.join(missing)}: it carries {len(listed)} schemas, and the "
            "runtime's network process aborts on the first network load "
            "without them"
        )


def dependency_paths(path: pathlib.Path) -> list[Dependency]:
    """Every shared library `path` pulls in, as `lddtree` resolves DT_NEEDED
    through the `ldconfig` cache — which is the same answer the loader gives
    the runtime itself, and therefore the name to ask `dpkg` about first."""
    dependencies = []
    for name in run("lddtree", "-l", str(path)).splitlines():
        candidate = pathlib.Path(name)
        if candidate.is_absolute() and candidate.exists():
            dependencies.append(Dependency(candidate, candidate.resolve()))
    return dependencies


def soname(path: pathlib.Path) -> str | None:
    dynamic = run("readelf", "--dynamic", str(path))
    match = re.search(r"\(SONAME\).*\[(.+)]", dynamic)
    return match.group(1) if match else None


def copy_dependency_closure(
    root: pathlib.Path, seeds: list[pathlib.Path]
) -> tuple[set[Dependency], set[str]]:
    copied_sources = set()
    system_requirements = set()
    queue = list(seeds)
    queued = {path.resolve() for path in queue}
    while queue:
        binary = queue.pop()
        for dependency in dependency_paths(binary):
            if root in dependency.real.parents:
                continue
            name = dependency.real.name
            library_soname = soname(dependency.real)
            system_name = next(
                (
                    candidate
                    for candidate in (dependency.loaded.name, library_soname, name)
                    if candidate
                    and (candidate in SYSTEM_LIBRARIES or candidate in SYSTEM_GRAPHICS_LIBRARIES)
                ),
                None,
            )
            if system_name is not None:
                system_requirements.add(system_name)
                continue
            destination = copy_file(dependency.real, root / "lib" / name)
            copied_sources.add(dependency)
            if library_soname and library_soname != name:
                link = root / "lib" / library_soname
                if link.exists() and link.resolve() != destination.resolve():
                    raise RuntimeError(f"conflicting runtime SONAME {library_soname}")
                if not link.exists():
                    link.symlink_to(name)
            resolved_destination = destination.resolve()
            if resolved_destination not in queued:
                queue.append(destination)
                queued.add(resolved_destination)
    return copied_sources, system_requirements


# A reference to the build prefix at a whole path: after the start of a value,
# whitespace, a quote or a `-I`/`-L` flag, and before `/`, whitespace, a quote
# or the end of the line.
PKG_CONFIG_PREFIX_REFERENCE = r"(^|[\s=\"']|-[IL])%s(?=[/\s\"']|$)"


def relocate_pkg_config(root: pathlib.Path) -> None:
    """Rewrites the runtime's pkg-config descriptors relative to themselves.

    CMake installed them with `prefix=` set to the prefix WebKit was built at,
    which no machine the runtime is unpacked on has. `${pcfiledir}` is
    pkg-config's own variable for the directory a descriptor sits in, so a
    prefix declared through it resolves wherever the runtime lands without
    `--define-prefix`, which would also rewrite the host descriptors the
    runtime's ones require. The new prefix leads because it depends on no
    variable; every other absolute reference to the old one becomes
    `${prefix}`."""
    for directory in ("lib/pkgconfig", "share/pkgconfig"):
        for descriptor in sorted((root / directory).glob("*.pc")):
            if descriptor.is_symlink():
                raise RuntimeError(f"{descriptor} is a symlink, not a descriptor")
            lines = descriptor.read_text().splitlines(keepends=True)
            prefixes = [
                index
                for index, line in enumerate(lines)
                if "=" in line and line.split("=", maxsplit=1)[0].strip() == "prefix"
            ]
            if len(prefixes) != 1:
                raise RuntimeError(
                    f"{descriptor} declares {len(prefixes)} prefixes; expected one"
                )
            built_at = lines.pop(prefixes[0]).split("=", maxsplit=1)[1].strip()
            if not built_at.startswith("/"):
                raise RuntimeError(
                    f"{descriptor} declares the non-absolute prefix {built_at!r}"
                )
            parents = "/".join(".." for _ in descriptor.parent.relative_to(root).parts)
            body = re.sub(
                PKG_CONFIG_PREFIX_REFERENCE % re.escape(built_at),
                lambda match: match.group(1) + "${prefix}",
                "".join(lines),
                flags=re.MULTILINE,
            )
            descriptor.write_text(f"prefix=${{pcfiledir}}/{parents}\n{body}")


def set_relative_rpaths(root: pathlib.Path) -> None:
    library_root = root / "lib"
    for path in sorted(root.rglob("*")):
        if not is_elf(path):
            continue
        relative_library_root = os.path.relpath(library_root, path.parent)
        rpath = "$ORIGIN"
        if relative_library_root != ".":
            rpath = f"$ORIGIN/{relative_library_root}"
        run("patchelf", "--set-rpath", rpath, str(path))


def glibc_versions(path: pathlib.Path) -> list[tuple[int, ...]]:
    versions = []
    output = run("readelf", "--version-info", str(path))
    for match in re.findall(r"GLIBC_(\d+(?:\.\d+)*)", output):
        versions.append(tuple(int(part) for part in match.split(".")))
    return versions


def validate_glibc(root: pathlib.Path, maximum: str) -> None:
    maximum_version = tuple(int(part) for part in maximum.split("."))
    violations = []
    for path in sorted(root.rglob("*")):
        if not is_elf(path):
            continue
        required = glibc_versions(path)
        if required and max(required) > maximum_version:
            violations.append(f"{path.relative_to(root)} requires GLIBC_{'.'.join(map(str, max(required)))}")
    if violations:
        raise RuntimeError("\n".join(violations))


def copy_licenses(
    root: pathlib.Path,
    source: pathlib.Path,
    repository: pathlib.Path,
    packaged_sources: set[Dependency],
) -> list[dict[str, object]]:
    license_root = root / "licenses"
    waterui_root = license_root / "waterui"
    waterui_root.mkdir(parents=True)
    shutil.copy2(repository / "LICENSE-APACHE", waterui_root / "LICENSE-APACHE")
    shutil.copy2(repository / "LICENSE-MIT", waterui_root / "LICENSE-MIT")

    webkit_root = license_root / "wpe-webkit"
    for license_path in sorted(source.rglob("*")):
        if not license_path.is_file():
            continue
        upper_name = license_path.name.upper()
        if not (upper_name.startswith("LICENSE") or upper_name.startswith("COPYING")):
            continue
        relative = license_path.relative_to(source)
        destination = webkit_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(license_path, destination)

    packages = []
    for package in sorted(
        {package_owner(dependency) for dependency in packaged_sources}
    ):
        version = run("dpkg-query", "-W", "-f=${Version}", package).strip()
        copyright_file = pathlib.Path(f"/usr/share/doc/{package}/copyright")
        if not copyright_file.is_file():
            raise RuntimeError(f"runtime package {package} has no copyright file")
        destination = license_root / "system" / f"{package}.txt"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(copyright_file, destination)
        packages.append(
            {
                "name": package,
                "SPDXID": f"SPDXRef-Package-{re.sub(r'[^A-Za-z0-9.-]', '-', package)}",
                "versionInfo": version,
                "downloadLocation": "NOASSERTION",
                "filesAnalyzed": False,
                "licenseConcluded": "NOASSERTION",
                "licenseDeclared": "NOASSERTION",
                "copyrightText": "NOASSERTION",
            }
        )
    return packages


def write_metadata(
    root: pathlib.Path,
    version: str,
    architecture: str,
    released: str,
    system_requirements: set[str],
    system_packages: list[dict[str, object]],
) -> None:
    identity = {
        "schema_version": 1,
        "engine": "wpe",
        "version": version,
        "platform": "linux",
        "architecture": architecture,
        "system_requirements": sorted(
            system_requirements
            | set(SANDBOX_TOOLS.values())
            | {"glibc", "Linux GPU driver"}
        ),
    }
    (root / "runtime.json").write_text(
        json.dumps(identity, indent=2, sort_keys=True) + "\n"
    )

    packages = [
        {
            "name": "WPE WebKit",
            "SPDXID": "SPDXRef-Package-WPEWebKit",
            "versionInfo": version,
            "downloadLocation": f"https://wpewebkit.org/releases/wpewebkit-{version}.tar.xz",
            "filesAnalyzed": False,
            "licenseConcluded": "NOASSERTION",
            "licenseDeclared": "LGPL-2.1-or-later AND BSD-2-Clause",
            "copyrightText": "NOASSERTION",
        },
        *system_packages,
    ]
    sbom = {
        "spdxVersion": "SPDX-2.3",
        "dataLicense": "CC0-1.0",
        "SPDXID": "SPDXRef-DOCUMENT",
        "name": f"WaterUI WPE runtime {version} linux {architecture}",
        "documentNamespace": f"https://waterui.dev/sbom/wpe/{version}/linux/{architecture}",
        "creationInfo": {
            "created": released,
            "creators": ["Tool: WaterUI WPE runtime packager"],
        },
        "packages": packages,
    }
    (root / "sbom.spdx.json").write_text(
        json.dumps(sbom, indent=2, sort_keys=True) + "\n"
    )


def write_zip(root: pathlib.Path, archive: pathlib.Path, released: str) -> None:
    timestamp = datetime.datetime.fromisoformat(released.replace("Z", "+00:00"))
    zip_timestamp = (
        timestamp.year,
        timestamp.month,
        timestamp.day,
        timestamp.hour,
        timestamp.minute,
        timestamp.second,
    )
    with zipfile.ZipFile(
        archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as output:
        for path in sorted(root.rglob("*")):
            relative = path.relative_to(root).as_posix()
            if path.is_dir():
                continue
            info = zipfile.ZipInfo(relative, zip_timestamp)
            mode = path.lstat().st_mode
            info.external_attr = mode << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            if path.is_symlink():
                output.writestr(info, os.readlink(path).encode())
            else:
                with path.open("rb") as source, output.open(info, "w") as destination:
                    shutil.copyfileobj(source, destination, length=1024 * 1024)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--architecture", required=True)
    parser.add_argument("--maximum-glibc", required=True)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    parser.add_argument("--prefix", required=True, type=pathlib.Path)
    parser.add_argument("--released", required=True)
    parser.add_argument("--repository", required=True, type=pathlib.Path)
    parser.add_argument("--source", required=True, type=pathlib.Path)
    parser.add_argument("--version", required=True)
    arguments = parser.parse_args()

    root = arguments.prefix.resolve()
    bridge = root / "lib/libwaterui_wpe.so"
    if not bridge.is_file():
        raise RuntimeError(f"WPE bridge was not installed at {bridge}")
    extension = root / "lib/waterui-wpe/extensions/waterui_wpe_extension.so"
    if not extension.is_file():
        raise RuntimeError(f"WPE web-process extension was not installed at {extension}")
    # Packaging stages into the prefix rather than beside it, so the tree it is
    # given has to be an installer's output and nothing else: run it twice over
    # the same one and it meets its own copies, whose RPATHs it has already
    # rewritten, as a `filecmp` mismatch some way into the dependency closure.
    # The plugin directory `copy_plugin_packages` creates below is the first
    # thing staging adds and no part of what CMake installs, so finding one
    # here means this tree has already been through packaging.
    staged = root / "lib/gstreamer-1.0"
    if staged.exists():
        raise RuntimeError(
            f"{root} has been packaged before ({staged} is staging output, not "
            "an installed file); package a freshly installed prefix instead"
        )
    for tool, requirement in SANDBOX_TOOLS.items():
        if not tool.is_file():
            raise RuntimeError(f"WPE sandbox requires {requirement} at {tool}")

    _, plugin_sources = copy_plugin_packages(root)
    seeds = [path for path in root.rglob("*") if is_elf(path)]
    packaged_sources, system_requirements = copy_dependency_closure(
        root, seeds
    )
    packaged_sources.update(plugin_sources)
    set_relative_rpaths(root)
    relocate_pkg_config(root)
    validate_glibc(root, arguments.maximum_glibc)
    system_packages = copy_licenses(
        root, arguments.source, arguments.repository, packaged_sources
    )
    write_metadata(
        root,
        arguments.version,
        arguments.architecture,
        arguments.released,
        system_requirements,
        system_packages,
    )

    arguments.output.mkdir(parents=True, exist_ok=True)
    filename = (
        f"waterui-wpe-{arguments.version}-linux-{arguments.architecture}.zip"
    )
    archive = arguments.output / filename
    write_zip(root, archive, arguments.released)
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    artifact = {
        "engine": "wpe",
        "version": arguments.version,
        "platform": "linux",
        "architecture": arguments.architecture,
        "file": filename,
        "sha256": checksum,
        "size": archive.stat().st_size,
    }
    metadata = arguments.output / f"{filename}.artifact.json"
    metadata.write_text(json.dumps(artifact, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
