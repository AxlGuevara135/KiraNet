"""Comandos de consola propios de cada juego (listar jugadores, chat, admin, apagado)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class GameConsole:
    # False si el servidor dedicado no tiene ninguna consola de comandos.
    supported: bool = True
    list_players: str | None = None
    chat: str | None = None  # usa {msg}
    admin: str | None = None  # usa {player}
    stop: str | None = None  # comando de apagado limpio


CONSOLES: dict[str, GameConsole] = {
    "Minecraft (PaperMC)": GameConsole(
        list_players="list", chat="say {msg}", admin="op {player}", stop="stop"
    ),
    "Project Zomboid": GameConsole(
        list_players="players",
        chat='servermsg "{msg}"',
        admin='setaccesslevel "{player}" admin',
        stop="quit",
    ),
    "Terraria": GameConsole(list_players="playing", chat="say {msg}", stop="exit"),
    "7 Days to Die": GameConsole(
        list_players="listplayers",
        chat='say "{msg}"',
        admin="admin add {player} 0",
        stop="shutdown",
    ),
    "Left 4 Dead 2": GameConsole(list_players="status", chat="say {msg}", stop="quit"),
    "Don't Starve Together": GameConsole(
        list_players="c_listallplayers()",
        chat='c_announce("{msg}")',
        stop="c_shutdown(true)",
    ),
    # El servidor dedicado de Valheim no incluye consola de comandos.
    "Valheim": GameConsole(supported=False),
}

_DEFAULT = GameConsole(list_players="list", chat="say {msg}", admin="op {player}", stop="stop")


def get_console(game: str) -> GameConsole:
    return CONSOLES.get(game, _DEFAULT)


def _clean(text: str) -> str:
    # Evita romper comandos que van entre comillas.
    return text.replace('"', "'").replace("\r", " ").replace("\n", " ").strip()


def list_players_command(game: str) -> str | None:
    return get_console(game).list_players


def chat_command(game: str, message: str) -> str | None:
    fmt = get_console(game).chat
    return fmt.format(msg=_clean(message)) if fmt else None


def admin_command(game: str, player: str) -> str | None:
    fmt = get_console(game).admin
    return fmt.format(player=_clean(player)) if fmt else None


def stop_command(game: str) -> str | None:
    return get_console(game).stop
