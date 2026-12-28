import sys

from .cli import main as cli_main


def main() -> int:
    if len(sys.argv) > 1:
        return cli_main(sys.argv[1:])
    from .ui.app import main as gui_main
    gui_main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
