#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fill the version numbers into Info.plist. Standard library only.
Usage: mkplist.py <template> <version> <build> <min-ios> <out>"""
import plistlib, re, sys

def main(template, version, build, min_ios, out):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit("version must be three integers separated by full stops")
    if not re.fullmatch(r"\d+(\.\d+){0,2}", build):
        sys.exit("build must be one to three integers")
    with open(template, "rb") as f:
        d = plistlib.load(f)
    d["CFBundleShortVersionString"] = version
    d["CFBundleVersion"] = build
    d["MinimumOSVersion"] = min_ios
    with open(out, "wb") as f:
        plistlib.dump(d, f, fmt=plistlib.FMT_XML)

if __name__ == "__main__":
    main(*sys.argv[1:6])
