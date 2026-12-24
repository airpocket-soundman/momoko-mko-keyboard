"""Blanks the user name in source paths that libraries compile in (__FILE__).

Runs on the linked ELF, before the flashable files are made from it. (Must be
a "pre:" script: the RP2040 platform makes its .uf2 right after linking.) The
length stays the same, so nothing moves and the checksums come out right.
"""
import os
import re

Import("env")  # noqa: F821  (PlatformIO)


def scrub(target, source, env):
    name = os.path.basename(os.path.expanduser("~")).encode()
    path = str(target[0])
    with open(path, "rb") as f:
        old = f.read()
    new, count = re.subn(rb"(?i)(?<=[\\/])" + re.escape(name) + rb"(?=[\\/])",
                         b"x" * len(name), old)
    with open(path, "wb") as f:
        f.write(new)
    print(f"scrub_paths: {count} paths")


env.AddPostAction(  # noqa: F821
    "$BUILD_DIR/${PROGNAME}.elf",
    env.VerboseAction(scrub, "Removing user name from paths"))  # noqa: F821
