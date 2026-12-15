"""Render the Drive-backed main segment."""

from bizbolt.cloud import run_command
from bizbolt.stages import render_main, run_standalone


def main():
    run_standalone(render_main)


if __name__ == "__main__":
    run_command(main)
