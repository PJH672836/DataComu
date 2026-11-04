import argparse

from .config import DEFAULT_PORT
from .logging_setup import configure_logging


def main():
    parser = argparse.ArgumentParser(description="Channel Server - simulated RF")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--local", action="store_true", help="Run the local spectrum dashboard")
    mode.add_argument("--smoke", action="store_true", help="Verify local scan and spectrum")
    mode.add_argument('--gui', action='store_true', help='Open the UDP server dashboard')
    mode.add_argument("--udp", action="store_true", help="Run the UDP channel server")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--seconds", type=float)
    args = parser.parse_args()
    configure_logging()
    if args.smoke:
        from .local import smoke
        smoke()
    elif args.local:
        from .dashboard import run_local
        return run_local()
    elif args.gui:
        from .server_panel import run_gui
        return run_gui(args)
    elif args.udp:
        from .network import ChannelServer, ticks
        try:
            server = ChannelServer(args.bind, args.port)
        except (OSError, OverflowError) as exc:
            parser.exit(2, f"Channel Server: {exc}\n")
        print("UDP listening on {}:{}".format(*server.address), flush=True)
        try:
            for now in ticks(args.seconds):
                server.tick(now)
        except KeyboardInterrupt:
            pass
        finally:
            server.close()
    else:
        print("Channel Server ready. Use --local, --smoke, --gui or --udp.")


if __name__ == "__main__":
    raise SystemExit(main())
