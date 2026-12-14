"""Lance l'API en production (image Docker, Railway) : IPv4 et IPv6 sur le même port.

    python -m scripts.serveur          # port lu dans PORT (8000 par défaut)

`uvicorn --host ::` n'écoute qu'en IPv6 (asyncio active IPV6_V6ONLY) et `--host 0.0.0.0`
qu'en IPv4 ; or le réseau privé de Railway est en IPv6 dans les anciens environnements et en
IPv4 dans les récents. On ouvre donc une socket double pile, transmise à uvicorn.
"""

from __future__ import annotations

import os
import socket

import uvicorn


def socket_double_pile(port: int) -> socket.socket:
    try:
        sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        adresse: tuple = ("::", port)
    except OSError:  # IPv6 indisponible sur l'hôte : IPv4 seul
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        adresse = ("0.0.0.0", port)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(adresse)
    sock.set_inheritable(True)
    return sock


def main() -> None:
    port = int(os.getenv("PORT", "8000"))
    serveur = uvicorn.Server(uvicorn.Config("app.main:app", proxy_headers=False))
    print(f"API à l'écoute sur le port {port} (IPv4 et IPv6)", flush=True)
    serveur.run(sockets=[socket_double_pile(port)])


if __name__ == "__main__":
    main()
