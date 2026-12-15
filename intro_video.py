"""Render the Drive-backed hook segment."""

from bizbolt.cloud import run_command
from bizbolt.stages import render_intro, run_standalone


def main():
    run_standalone(render_intro)


if __name__ == "__main__":
    run_command(main)
