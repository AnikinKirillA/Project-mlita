import sys
import argparse
from gui.app import run_gui
from cli.app import run_cli


def main() -> int:
    # Парсинг аргументов командной строки
    parser = argparse.ArgumentParser(
        prog='app',
        description='Верификатор программ'
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument("-i", "--input_file", help="Любой текстовый файл с программой")
    group.add_argument("-g", "--gui", action="store_true", help="Запуск программы в графическом режиме")

    args = parser.parse_args()

    if len(sys.argv) == 1: # Если аргументов нет - выводим справку
        parser.print_help()
        return 0

    if args.input_file:
        return run_cli(args.input_file)
    
    if args.gui:
        return run_gui()

    return 0

if __name__ == "__main__":
    sys.exit(main())
