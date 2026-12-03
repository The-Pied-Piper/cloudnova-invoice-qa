"""The command-line adapter."""

import argparse


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser; it has no commands yet."""
    return argparse.ArgumentParser(prog="cloudnova")
