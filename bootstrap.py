"""Thin PyInstaller entrypoint loading the installed lnwork_cas Wheel, never src/."""

from lnwork_cas.__main__ import main

if __name__ == "__main__":
    main()
