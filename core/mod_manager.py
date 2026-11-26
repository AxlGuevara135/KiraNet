import re
import shutil
import zipfile
from pathlib import Path


class ModManager:
    """Gestiona la instalación, listado, activación y eliminación de mods/plugins por juego."""

    MC_MOD_ENGINES = (
        "Minecraft (Fabric)",
        "Minecraft (Forge)",
        "Minecraft (NeoForge)",
    )

    GAME_MOD_SUPPORT = {
        "Minecraft (PaperMC)": {"type": "unsupported", "exts": [], "label": "PaperMC usa plugins, no mods"},
        "Minecraft (Fabric)": {"type": "files", "exts": [".jar"], "label": "Mods Fabric (.jar)"},
        "Minecraft (Forge)": {"type": "files", "exts": [".jar"], "label": "Mods Forge (.jar)"},
        "Minecraft (NeoForge)": {"type": "files", "exts": [".jar"], "label": "Mods NeoForge (.jar)"},
        "Left 4 Dead 2": {"type": "files", "exts": [".vpk"], "label": "Addons (.vpk)"},
        "7 Days to Die": {"type": "zip_folder", "exts": [".zip"], "label": "Mods (.zip con carpeta / ModInfo.xml)"},
        "Valheim": {"type": "files", "exts": [".dll", ".zip"], "label": "Plugins BepInEx (.dll / .zip)"},
        "Project Zomboid": {"type": "workshop_pz", "exts": [], "label": "Steam Workshop (ID o URL)"},
        "Don't Starve Together": {"type": "workshop_dst", "exts": [], "label": "Steam Workshop (ID o URL)"},
        "Terraria": {"type": "unsupported", "exts": [], "label": "No soportado en Terraria Vanilla"},
        "Squad": {"type": "zip_folder", "exts": [".zip"], "label": "Mods en /SquadGame/Plugins (.zip o carpeta)"},
        "Arma III": {"type": "zip_folder", "exts": [".zip"], "label": "Addons @Mod en raíz del servidor (.zip)"},
        "ARK": {"type": "zip_folder", "exts": [".zip"], "label": "Mods en /ShooterGame/Content/Mods (.zip)"},
        "DayZ": {"type": "zip_folder", "exts": [".zip"], "label": "Mods @Mod en raíz del servidor (.zip)"},
        "Rust": {"type": "files", "exts": [".cs"], "label": "Plugins uMod/Oxide (.cs)"},
        "Conan": {"type": "files", "exts": [".pak"], "label": "Mods Conan Sandbox (.pak)"},
        "The Forest": {"type": "unsupported", "exts": [], "label": "Servidor dedicado sin gestor de mods"},
        "Sons of the Forest": {"type": "unsupported", "exts": [], "label": "Servidor dedicado sin gestor de mods"},
    }

    @classmethod
    def get_support_info(cls, game_name: str) -> dict:
        return cls.GAME_MOD_SUPPORT.get(
            game_name, {"type": "unsupported", "exts": [], "label": "No soportado"}
        )

    @staticmethod
    def extract_workshop_id(raw_input: str) -> str:
        """Extrae el ID numérico aunque el usuario pegue una URL completa de Steam Workshop."""
        text = raw_input.strip()
        m = re.search(r"[?&]id=(\d+)", text)
        if m:
            return m.group(1)
        if text.isdigit():
            return text
        raise ValueError("Ingresa un ID numérico válido o una URL de Steam Workshop (?id=...).")

    # ---------------- LISTAR MODS ----------------

    @classmethod
    def list_mods(cls, game_name: str, server_dir: str | Path) -> list[dict]:
        sdir = Path(server_dir).resolve()
        info = cls.get_support_info(game_name)
        mtype = info["type"]

        if mtype == "unsupported":
            return []

        if game_name == "Minecraft (PaperMC)":
            return cls._scan_files(sdir / "plugins", [".jar"])

        if game_name == "Left 4 Dead 2":
            return cls._scan_files(sdir / "left4dead2" / "addons", [".vpk"])

        if game_name == "Valheim":
            return cls._scan_files(sdir / "BepInEx" / "plugins", [".dll"])

        if game_name == "7 Days to Die":
            return cls._scan_folders(sdir / "Mods")

        if game_name == "Squad":
            return cls._scan_folders(sdir / "SquadGame" / "Plugins")

        if game_name in ("Arma III", "DayZ"):
            return cls._scan_folders(sdir, prefix="@")

        if game_name == "ARK":
            return cls._scan_folders(sdir / "ShooterGame" / "Content" / "Mods")

        if game_name == "Rust":
            return cls._scan_files(sdir / "oxide" / "plugins", [".cs"])

        if game_name == "Conan":
            return cls._scan_files(sdir / "ConanSandbox" / "Mods", [".pak"])

        if game_name == "Project Zomboid":
            ini_path = Path.home() / "Zomboid" / "Server" / "kiranet.ini"
            if not ini_path.exists():
                return []
            ws_ids: list[str] = []
            mod_ids: list[str] = []
            for line in ini_path.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("WorkshopItems="):
                    ws_ids = [x.strip() for x in line.split("=", 1)[1].split(";") if x.strip()]
                elif line.startswith("Mods="):
                    mod_ids = [x.strip() for x in line.split("=", 1)[1].split(";") if x.strip()]
            items = [
                {"name": f"Workshop ID: {wid}", "id": wid, "enabled": True, "kind": "workshop"}
                for wid in ws_ids
            ]
            for mid in mod_ids:
                items.append({"name": f"Mod ID: {mid}", "id": f"mod:{mid}", "enabled": True, "kind": "pz_mod"})
            return items

        if game_name == "Don't Starve Together":
            setup_lua = sdir / "mods" / "dedicated_server_mods_setup.lua"
            if not setup_lua.exists():
                return []
            txt = setup_lua.read_text(encoding="utf-8", errors="replace")
            ids = re.findall(r'ServerModSetup\("(\d+)"\)', txt)
            return [
                {"name": f"Workshop ID: {wid}", "id": wid, "enabled": True, "kind": "workshop"}
                for wid in ids
            ]

        if game_name in cls.MC_MOD_ENGINES:
            return cls._scan_files(sdir / "mods", [".jar"])

        return []

    @staticmethod
    def _scan_files(folder: Path, exts: list[str]) -> list[dict]:
        if not folder.exists():
            return []
        results: list[dict] = []
        for f in sorted(folder.iterdir()):
            if not f.is_file():
                continue
            enabled = not f.name.endswith(".disabled")
            base_name = f.name.removesuffix(".disabled")
            if any(base_name.lower().endswith(ext) for ext in exts):
                results.append({"name": base_name, "id": f.name, "enabled": enabled, "kind": "file"})
        return results

    @staticmethod
    def _scan_folders(folder: Path, prefix: str = "") -> list[dict]:
        if not folder.exists():
            return []
        items: list[dict] = []
        for entry in sorted(folder.iterdir()):
            if not entry.is_dir():
                continue
            if prefix and not entry.name.startswith(prefix):
                continue
            enabled = not entry.name.endswith(".disabled")
            clean_name = entry.name.removesuffix(".disabled")
            items.append(
                {"name": clean_name, "id": entry.name, "enabled": enabled, "kind": "folder"}
            )
        return items

    # ---------------- INSTALAR MODS ----------------

    @classmethod
    def install_local_file(cls, game_name: str, server_dir: str | Path, file_path: str | Path) -> str:
        sdir = Path(server_dir).resolve()
        src = Path(file_path).resolve()
        if not src.exists():
            raise FileNotFoundError(f"No se encontró el archivo: {src}")

        if game_name == "Minecraft (PaperMC)":
            dest_dir = sdir / "plugins"
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest_dir / src.name)
            return f"Plugin '{src.name}' instalado en /plugins."

        if game_name == "Left 4 Dead 2":
            dest_dir = sdir / "left4dead2" / "addons"
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest_dir / src.name)
            return f"Addon '{src.name}' instalado en /left4dead2/addons."

        if game_name == "7 Days to Die":
            mods_dir = sdir / "Mods"
            mods_dir.mkdir(parents=True, exist_ok=True)
            if src.suffix.lower() != ".zip":
                raise ValueError("Para 7 Days to Die selecciona un archivo .zip con la carpeta del mod.")
            with zipfile.ZipFile(src, "r") as zf:
                zf.extractall(mods_dir)
            return f"Mod '{src.stem}' extraído en /Mods."

        if game_name == "Squad":
            dest_dir = sdir / "SquadGame" / "Plugins"
            dest_dir.mkdir(parents=True, exist_ok=True)
            if src.suffix.lower() != ".zip":
                raise ValueError("Para Squad selecciona un archivo .zip con la carpeta del plugin/mod.")
            with zipfile.ZipFile(src, "r") as zf:
                zf.extractall(dest_dir)
            return f"Mod '{src.stem}' extraído en /SquadGame/Plugins."

        if game_name in ("Arma III", "DayZ"):
            if src.suffix.lower() != ".zip":
                raise ValueError(f"Para {game_name} selecciona un archivo .zip con la carpeta @Mod.")
            with zipfile.ZipFile(src, "r") as zf:
                zf.extractall(sdir)
            return f"Mod '{src.stem}' extraído en la raíz de {game_name}."

        if game_name == "ARK":
            dest_dir = sdir / "ShooterGame" / "Content" / "Mods"
            dest_dir.mkdir(parents=True, exist_ok=True)
            if src.suffix.lower() != ".zip":
                raise ValueError("Para ARK selecciona un archivo .zip con la carpeta del mod.")
            with zipfile.ZipFile(src, "r") as zf:
                zf.extractall(dest_dir)
            return f"Mod '{src.stem}' extraído en /ShooterGame/Content/Mods."

        if game_name == "Rust":
            dest_dir = sdir / "oxide" / "plugins"
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest_dir / src.name)
            return f"Plugin '{src.name}' instalado en /oxide/plugins."

        if game_name == "Conan":
            dest_dir = sdir / "ConanSandbox" / "Mods"
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest_dir / src.name)
            return f"Mod '{src.name}' instalado en /ConanSandbox/Mods."

        if game_name == "Valheim":
            bepinex_plugins = sdir / "BepInEx" / "plugins"
            if src.suffix.lower() == ".zip":
                with zipfile.ZipFile(src, "r") as zf:
                    zf.extractall(sdir)
                bepinex_plugins.mkdir(parents=True, exist_ok=True)
                return f"Paquete '{src.name}' extraído en la raíz del servidor Valheim."
            if not bepinex_plugins.exists():
                raise RuntimeError(
                    "BepInEx no está instalado en este servidor de Valheim.\n"
                    "Primero instala el .zip de BepInExPack_Valheim y luego agrega los .dll."
                )
            shutil.copy2(src, bepinex_plugins / src.name)
            return f"Plugin '{src.name}' copiado a BepInEx/plugins."

        if game_name in cls.MC_MOD_ENGINES:
            dest_dir = sdir / "mods"
            dest_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest_dir / src.name)
            return f"Mod '{src.name}' instalado en /mods."

        raise ValueError(f"{game_name} no utiliza archivos locales desde este selector.")

    @classmethod
    def add_workshop_mod(
        cls,
        game_name: str,
        server_dir: str | Path,
        workshop_input: str,
        pz_mod_id: str = "",
    ) -> str:
        sdir = Path(server_dir).resolve()
        wid = cls.extract_workshop_id(workshop_input)

        if game_name == "Project Zomboid":
            ini_dir = Path.home() / "Zomboid" / "Server"
            ini_dir.mkdir(parents=True, exist_ok=True)
            ini_path = ini_dir / "kiranet.ini"
            lines = (
                ini_path.read_text(encoding="utf-8", errors="replace").splitlines()
                if ini_path.exists()
                else []
            )

            ws_list: list[str] = []
            mod_list: list[str] = []
            other_lines: list[str] = []
            for line in lines:
                if line.startswith("WorkshopItems="):
                    ws_list = [x.strip() for x in line.split("=", 1)[1].split(";") if x.strip()]
                elif line.startswith("Mods="):
                    mod_list = [x.strip() for x in line.split("=", 1)[1].split(";") if x.strip()]
                else:
                    other_lines.append(line)

            if wid not in ws_list:
                ws_list.append(wid)
            clean_mod_id = pz_mod_id.strip()
            if clean_mod_id and clean_mod_id not in mod_list:
                mod_list.append(clean_mod_id)

            other_lines.append(f"WorkshopItems={';'.join(ws_list)}")
            other_lines.append(f"Mods={';'.join(mod_list)}")
            ini_path.write_text("\n".join(other_lines) + "\n", encoding="utf-8")
            return f"Workshop ID {wid} agregado a kiranet.ini."

        if game_name == "Don't Starve Together":
            mods_dir = sdir / "mods"
            mods_dir.mkdir(parents=True, exist_ok=True)
            setup_lua = mods_dir / "dedicated_server_mods_setup.lua"
            existing = (
                setup_lua.read_text(encoding="utf-8", errors="replace") if setup_lua.exists() else ""
            )
            entry = f'ServerModSetup("{wid}")'
            if entry not in existing:
                setup_lua.write_text(existing.rstrip() + f"\n{entry}\n", encoding="utf-8")

            override_file = sdir / "KiraNetCluster" / "Master" / "modoverrides.lua"
            override_file.parent.mkdir(parents=True, exist_ok=True)
            all_ids = re.findall(
                r'ServerModSetup\("(\d+)"\)',
                setup_lua.read_text(encoding="utf-8", errors="replace"),
            )
            entries = ",\n".join(f'  ["workshop-{i}"] = {{ enabled = true }}' for i in all_ids)
            override_file.write_text(f"return {{\n{entries}\n}}\n", encoding="utf-8")

            return f"Mod Workshop {wid} configurado en dedicated_server_mods_setup.lua y modoverrides.lua."

        raise ValueError(f"{game_name} no usa Steam Workshop desde este gestor.")

    # ---------------- ACTIVAR / DESACTIVAR / ELIMINAR ----------------

    @classmethod
    def toggle_mod(cls, game_name: str, server_dir: str | Path, mod_id: str) -> None:
        sdir = Path(server_dir).resolve()
        target = cls._resolve_target_path(game_name, sdir, mod_id)
        if not target or not target.exists():
            return
        if target.name.endswith(".disabled"):
            target.rename(target.with_name(target.name.removesuffix(".disabled")))
        else:
            target.rename(target.with_name(target.name + ".disabled"))

    @classmethod
    def remove_mod(cls, game_name: str, server_dir: str | Path, mod_id: str) -> None:
        sdir = Path(server_dir).resolve()
        if game_name == "Project Zomboid":
            ini_path = Path.home() / "Zomboid" / "Server" / "kiranet.ini"
            if not ini_path.exists():
                return
            lines = ini_path.read_text(encoding="utf-8", errors="replace").splitlines()
            out: list[str] = []
            for line in lines:
                if line.startswith("WorkshopItems=") and not mod_id.startswith("mod:"):
                    items = [
                        x
                        for x in line.split("=", 1)[1].split(";")
                        if x.strip() and x.strip() != mod_id
                    ]
                    out.append(f"WorkshopItems={';'.join(items)}")
                elif line.startswith("Mods=") and mod_id.startswith("mod:"):
                    target_mid = mod_id.removeprefix("mod:")
                    items = [
                        x
                        for x in line.split("=", 1)[1].split(";")
                        if x.strip() and x.strip() != target_mid
                    ]
                    out.append(f"Mods={';'.join(items)}")
                else:
                    out.append(line)
            ini_path.write_text("\n".join(out) + "\n", encoding="utf-8")
            return

        if game_name == "Don't Starve Together":
            setup_lua = sdir / "mods" / "dedicated_server_mods_setup.lua"
            if setup_lua.exists():
                lines = [
                    l
                    for l in setup_lua.read_text(encoding="utf-8", errors="replace").splitlines()
                    if f'ServerModSetup("{mod_id}")' not in l
                ]
                setup_lua.write_text("\n".join(lines) + "\n", encoding="utf-8")

            override_file = sdir / "KiraNetCluster" / "Master" / "modoverrides.lua"
            if override_file.exists():
                lines = [
                    l
                    for l in override_file.read_text(encoding="utf-8", errors="replace").splitlines()
                    if f'["workshop-{mod_id}"]' not in l
                ]
                override_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return

        target = cls._resolve_target_path(game_name, sdir, mod_id)
        if target and target.exists():
            if target.is_dir():
                shutil.rmtree(target, ignore_errors=True)
            else:
                target.unlink(missing_ok=True)

    @staticmethod
    def _resolve_target_path(game_name: str, sdir: Path, mod_id: str) -> Path | None:
        if game_name == "Minecraft (PaperMC)":
            return sdir / "plugins" / mod_id
        if game_name == "Left 4 Dead 2":
            return sdir / "left4dead2" / "addons" / mod_id
        if game_name == "7 Days to Die":
            return sdir / "Mods" / mod_id
        if game_name == "Valheim":
            return sdir / "BepInEx" / "plugins" / mod_id
        if game_name == "Squad":
            return sdir / "SquadGame" / "Plugins" / mod_id
        if game_name in ("Arma III", "DayZ"):
            return sdir / mod_id
        if game_name == "ARK":
            return sdir / "ShooterGame" / "Content" / "Mods" / mod_id
        if game_name == "Rust":
            return sdir / "oxide" / "plugins" / mod_id
        if game_name == "Conan":
            return sdir / "ConanSandbox" / "Mods" / mod_id
        if game_name in ModManager.MC_MOD_ENGINES:
            return sdir / "mods" / mod_id
        return None