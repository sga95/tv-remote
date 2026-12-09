#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build the iPhone app on a Mac with Xcode, without an Xcode project and without any library:
# self-check -> swiftc -> Info.plist and icon -> ad-hoc signature -> zip. The result is out/TVRemote-<version>-unsigned.ipa.
# "Unsigned" means: not signed by an Apple account. SideStore signs it on the phone with the owner's own account.
# Usage: bash ios/build.sh [version] [build number]     (works with the Bash 3.2 of macOS)
set -euo pipefail
NAME=TVRemote
MIN=15.0
VERSION="${1:-0.1.0}"
BUILD="${2:-1}"
SRC="$(cd "$(dirname "$0")" && pwd)"
OUT="$SRC/out"
APP="$OUT/Payload/$NAME.app"

rm -rf "$OUT"
mkdir -p "$APP"

xcodebuild -version
xcrun swiftc --version

# 1. Self-test of the pure logic, compiled for the runner itself. No XCTest.
xcrun swiftc -swift-version 5 -parse-as-library -O "$SRC/Logic.swift" "$SRC/SelfTest.swift" -o "$OUT/selftest"
"$OUT/selftest"

# 2. Compile and link for the device.
SDK="$(xcrun --sdk iphoneos --show-sdk-path)"
xcrun --sdk iphoneos swiftc \
  -target "arm64-apple-ios$MIN" -sdk "$SDK" \
  -swift-version 5 -parse-as-library -O -wmo \
  -module-name "$NAME" \
  "$SRC/Logic.swift" "$SRC/App.swift" "$SRC/Intro.swift" \
  -o "$APP/$NAME" 2>&1 | tee "$OUT/swiftc.log"
# A delegate method whose shape is slightly off still compiles, with a warning, and is then never called.
# For this app that would switch off the certificate check, so every warning stops the build.
if grep -q 'warning:' "$OUT/swiftc.log"; then
  echo "The compiler gave a warning: read it above and fix it." >&2
  exit 1
fi

# 3. Bundle files.
python3 "$SRC/mkplist.py" "$SRC/Info.plist" "$VERSION" "$BUILD" "$MIN" "$APP/Info.plist"
printf 'APPL????' > "$APP/PkgInfo"
python3 "$SRC/mkicon.py" 120 "$APP/AppIcon60x60@2x.png"
python3 "$SRC/mkicon.py" 180 "$APP/AppIcon60x60@3x.png"

# 4. Checks that fail the build.
file "$APP/$NAME" | grep -q 'Mach-O 64-bit executable arm64'
xcrun otool -L "$APP/$NAME"
if xcrun otool -L "$APP/$NAME" | tail -n +2 | grep -v -E '^[[:space:]]+(/usr/lib/|/System/Library/)'; then
  echo "The binary depends on a library that is not part of iOS." >&2
  exit 1
fi

# 5. Ad-hoc signature. SideStore deletes it and signs again on the phone.
codesign --force --sign - "$APP"
codesign --verify --verbose "$APP"

# 6. Package.
( cd "$OUT" && zip -qry "$NAME-$VERSION-unsigned.ipa" Payload )
unzip -l "$OUT/$NAME-$VERSION-unsigned.ipa"
shasum -a 256 "$OUT/$NAME-$VERSION-unsigned.ipa"
