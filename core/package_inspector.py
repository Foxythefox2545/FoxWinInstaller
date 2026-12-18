from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import xml.etree.ElementTree as ET


@dataclass(frozen=True)
class InspectionResult:
    package_name: str
    package_type: str
    app_name: str
    publisher: str
    version: str
    product_id: str
    manifest_name: str
    file_count: int
    size_bytes: int
    porting_note: str


class PackageInspectionError(Exception):
    """Raised when a package cannot be safely inspected."""


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].split(":")[-1]


def _first_attribute(root: ET.Element, *names: str) -> str:
    wanted = {name.lower() for name in names}
    for element in root.iter():
        for key, value in element.attrib.items():
            if _local_name(key).lower() in wanted and value.strip():
                return value.strip()
    return ""


def _first_text(root: ET.Element, *names: str) -> str:
    wanted = {name.lower() for name in names}
    for element in root.iter():
        if _local_name(element.tag).lower() in wanted:
            value = (element.text or "").strip()
            if value:
                return value
            for child in element:
                for attr, attr_value in child.attrib.items():
                    if _local_name(attr).lower() in {"value", "name"} and attr_value.strip():
                        return attr_value.strip()
    return ""


class PackageInspector:
    """Read package manifests from ZIP-based XAP/APPX/MSIX containers."""

    SUPPORTED = {".xap", ".appx", ".msix"}

    def inspect(self, package_path: str | Path) -> InspectionResult:
        path = Path(package_path)
        if path.suffix.lower() not in self.SUPPORTED:
            raise PackageInspectionError("Choose a .xap, .appx, or .msix package.")

        if not path.is_file():
            raise PackageInspectionError("The selected file does not exist.")

        try:
            with ZipFile(path, "r") as archive:
                names = archive.namelist()
                if not names:
                    raise PackageInspectionError("The package archive is empty.")

                lower_names = {name.lower(): name for name in names}
                wp_manifest = next(
                    (actual for lower, actual in lower_names.items()
                     if lower.endswith("wmappmanifest.xml")),
                    None,
                )
                appx_manifest = next(
                    (actual for lower, actual in lower_names.items()
                     if lower == "appxmanifest.xml" or lower.endswith("/appxmanifest.xml")),
                    None,
                )
                manifest_name = wp_manifest or appx_manifest or ""
                if not manifest_name:
                    return self._result(path, path.suffix[1:].upper(), "", "", "", "", "", len(names))

                try:
                    manifest_data = archive.read(manifest_name)
                    root = ET.fromstring(manifest_data)
                except (KeyError, ET.ParseError, UnicodeDecodeError) as exc:
                    raise PackageInspectionError(f"Could not parse {manifest_name}: {exc}") from exc

                if wp_manifest:
                    package_type = "Windows Phone XAP"
                    app_name = _first_attribute(root, "Title", "ProductID") or _first_text(root, "Title")
                    publisher = _first_attribute(root, "Publisher", "Author")
                    version = _first_attribute(root, "Version")
                    product_id = _first_attribute(root, "ProductID", "ProductId")
                    note = (
                        "XAP contains Silverlight-era application content. "
                        "A compatible Android app generally needs a port or rebuild."
                    )
                else:
                    package_type = "Windows app package (APPX/MSIX)"
                    identity = next((e for e in root.iter() if _local_name(e.tag) == "Identity"), None)
                    properties = next((e for e in root.iter() if _local_name(e.tag) == "Properties"), None)
                    app_name = _first_text(properties, "DisplayName") if properties is not None else ""
                    publisher = identity.attrib.get("Publisher", "") if identity is not None else ""
                    version = identity.attrib.get("Version", "") if identity is not None else ""
                    product_id = identity.attrib.get("Name", "") if identity is not None else ""
                    note = (
                        "APPX/MSIX uses the Windows app model. Android requires a compatible "
                        "reimplementation or port; package renaming is not conversion."
                    )

                return self._result(
                    path, package_type, app_name, publisher, version,
                    product_id, manifest_name, len(names), note,
                )
        except BadZipFile as exc:
            raise PackageInspectionError("This file is not a valid ZIP-based XAP/APPX/MSIX package.") from exc

    @staticmethod
    def _result(
        path: Path,
        package_type: str,
        app_name: str,
        publisher: str,
        version: str,
        product_id: str,
        manifest_name: str,
        file_count: int,
        note: str | None = None,
    ) -> InspectionResult:
        if note is None:
            note = (
                "No supported manifest was found. The archive was listed, but app metadata "
                "could not be identified."
            )
        return InspectionResult(
            package_name=path.name,
            package_type=package_type,
            app_name=app_name,
            publisher=publisher,
            version=version,
            product_id=product_id,
            manifest_name=manifest_name,
            file_count=file_count,
            size_bytes=path.stat().st_size,
            porting_note=note,
        )
