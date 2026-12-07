import sys

from instagram_automation.cli import main


if __name__ == "__main__":
    sys.argv[1:1] = ["migrate"]
    sys.exit(main())
