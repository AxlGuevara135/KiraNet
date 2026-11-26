import json
import re
import shutil
import ssl
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

try:
    import requests
except ImportError:
    requests = None

try:
    import certifi
except ImportError:
    certifi = None


MODRINTH_API = "https://api.modrinth.com/v2"
USER_AGENT = "KiraNet-ServerManager/1.0 (contact@kiranet.local)"

MINECRAFT_MOD_PORTALS: list[dict[str, str]] = [
    {
        "name": "CurseForge (Minecraft / Mods)",
        "url": "https://www.curseforge.com/minecraft/mc-mods",
        "note": "Catálogo amplio de mods para Forge, Fabric y NeoForge; descarga manual desde el navegador.",
    },
    {
        "name": "PlanetMinecraft",
        "url": "https://www.planetminecraft.com/mods",
        "note": "Mods, datapacks y recursos comunitarios de Minecraft.",
    },
]

NON_MINECRAFT_MOD_PORTALS: list[dict[str, str]] = [
    {
        "name": "Nexus Mods",
        "url": "https://www.nexusmods.com",
        "note": "Portal de mods para juegos de PC; descarga manual desde el navegador.",
    },
]

_ICON_CACHE: dict[str, bytes] = {}


def get_other_mod_portals(game_name: str) -> list[dict[str, str]]:
    if "minecraft" in (game_name or "").lower():
        return MINECRAFT_MOD_PORTALS
    return NON_MINECRAFT_MOD_PORTALS


def fetch_icon_bytes(icon_url: str, timeout: int = 10) -> bytes | None:
    url = (icon_url or "").strip()
    if not url:
        return None
    if url in _ICON_CACHE:
        return _ICON_CACHE[url]

    headers = {"User-Agent": USER_AGENT}
    try:
        if requests is not None:
            resp = requests.get(url, headers=headers, timeout=timeout)
            resp.raise_for_status()
            data = resp.content
        else:
            req = urllib.request.Request(url, headers=headers)
            try:
                ctx = ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()
                with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                    data = resp.read()
            except Exception:
                unverified = ssl._create_unverified_context()
                with urllib.request.urlopen(req, timeout=timeout, context=unverified) as resp:
                    data = resp.read()

        if data:
            _ICON_CACHE[url] = data
            return data
    except Exception:
        pass
    return None


@dataclass
class ModSearchResult:
    source: str
    project_id: str
    slug: str
    title: str
    summary: str
    author: str
    downloads: int
    icon_url: str = ""
    project_url: str = ""


def infer_minecraft_loader(game_name: str) -> str:
    low = (game_name or "").lower()
    if "neoforge" in low:
        return "neoforge"
    if "forge" in low:
        return "forge"
    if "fabric" in low:
        return "fabric"
    return "fabric"


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 20):
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)

    if requests is not None:
        resp = requests.get(url, headers=req_headers, timeout=timeout)
        resp.raise_for_status()
        return resp.json()

    req = urllib.request.Request(url, headers=req_headers)
    try:
        ctx = ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        unverified = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=unverified) as resp:
            return json.loads(resp.read().decode("utf-8"))


def _download_file(url: str, dest: Path, timeout: int = 120):
    dest.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": USER_AGENT}
    if requests is not None:
        with requests.get(url, headers=headers, stream=True, timeout=timeout, allow_redirects=True) as resp:
            resp.raise_for_status()
            with open(dest, "wb") as out:
                shutil.copyfileobj(resp.raw, out)
        return

    req = urllib.request.Request(url, headers=headers)
    try:
        ctx = ssl.create_default_context(cafile=certifi.where()) if certifi else ssl.create_default_context()
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp, open(dest, "wb") as out:
            shutil.copyfileobj(resp, out)
    except Exception:
        unverified = ssl._create_unverified_context()
        with urllib.request.urlopen(req, timeout=timeout, context=unverified) as resp, open(dest, "wb") as out:
            shutil.copyfileobj(resp, out)


class ModCatalogClient:
    """Busca y descarga mods desde Modrinth sin requerir API Key."""

    def __init__(self, log_callback: Callable[[str], None] = print):
        self.log = log_callback

    def search_modrinth(
        self,
        query: str,
        loader: str,
        mc_version: str = "",
        limit: int = 20,
    ) -> list[ModSearchResult]:
        facets: list[list[str]] = [["project_type:mod"]]
        if loader:
            facets.append([f"categories:{loader.lower()}"])
        if mc_version and mc_version not in ("Cargando...", "N/A", ""):
            facets.append([f"versions:{mc_version}"])

        params = {
            "query": query.strip(),
            "limit": str(limit),
            "facets": json.dumps(facets, separators=(",", ":")),
        }
        url = f"{MODRINTH_API}/search?{urllib.parse.urlencode(params)}"
        data = _http_get_json(url)
        hits = data.get("hits") or []

        results: list[ModSearchResult] = []
        for item in hits:
            slug = str(item.get("slug") or item.get("project_id") or "")
            pid = str(item.get("project_id") or slug)
            results.append(
                ModSearchResult(
                    source="Modrinth",
                    project_id=pid,
                    slug=slug,
                    title=str(item.get("title") or slug),
                    summary=str(item.get("description") or ""),
                    author=str(item.get("author") or "Desconocido"),
                    downloads=int(item.get("downloads") or 0),
                    icon_url=str(item.get("icon_url") or ""),
                    project_url=f"https://modrinth.com/mod/{slug}" if slug else "",
                )
            )
        return results

    def install_modrinth_mod(
        self,
        project_id: str,
        loader: str,
        mods_dir: Path,
        mc_version: str = "",
        install_required_deps: bool = True,
        _visited: set[str] | None = None,
    ) -> list[str]:
        if _visited is None:
            _visited = set()
        if project_id in _visited:
            return []
        _visited.add(project_id)

        mods_dir.mkdir(parents=True, exist_ok=True)
        q: dict[str, str] = {"loaders": json.dumps([loader.lower()])}
        if mc_version and mc_version not in ("Cargando...", "N/A", ""):
            q["game_versions"] = json.dumps([mc_version])

        versions_url = f"{MODRINTH_API}/project/{urllib.parse.quote(project_id)}/version?{urllib.parse.urlencode(q)}"
        versions = _http_get_json(versions_url)
        if not versions and "game_versions" in q:
            fallback_url = f"{MODRINTH_API}/project/{urllib.parse.quote(project_id)}/version?{urllib.parse.urlencode({'loaders': q['loaders']})}"
            versions = _http_get_json(fallback_url)

        if not versions:
            raise RuntimeError(f"No se encontró versión compatible en Modrinth para {project_id} ({loader}).")

        chosen = versions[0]
        files = chosen.get("files") or []
        primary = next((f for f in files if f.get("primary")), files[0] if files else None)
        if not primary or not primary.get("url"):
            raise RuntimeError(f"La versión de Modrinth para {project_id} no incluye archivo descargable.")

        filename = re.sub(r'[<>:"/\\|?*]', "_", str(primary.get("filename") or f"{project_id}.jar"))
        dest_path = mods_dir / filename
        self.log(f"[MODRINTH] Descargando {filename}...")
        _download_file(str(primary["url"]), dest_path)
        installed = [filename]

        if install_required_deps:
            for dep in chosen.get("dependencies") or []:
                if dep.get("dependency_type") == "required" and dep.get("project_id"):
                    dep_id = str(dep["project_id"])
                    if dep_id not in _visited:
                        self.log(f"[MODRINTH] Instalando dependencia requerida ({dep_id})...")
                        installed.extend(
                            self.install_modrinth_mod(
                                project_id=dep_id,
                                loader=loader,
                                mods_dir=mods_dir,
                                mc_version=mc_version,
                                install_required_deps=True,
                                _visited=_visited,
                            )
                        )

        return installed