#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build the Android app without Gradle and without any library:
# self-check -> aapt2 -> javac -> d8 -> zip -> zipalign -> apksigner. The result is out/tv-remote.apk.
#
# Two tool sets, chosen automatically:
#   SDK   the Android SDK of a GitHub-hosted runner ($ANDROID_HOME or $ANDROID_SDK_ROOT): newest installed
#         build-tools and newest installed stable platform.
#   APT   a plain Ubuntu 24.04 without the SDK: packages aapt, zipalign and apksigner, D8 from Google's R8
#         release bucket and an android.jar substitute from Maven Central (org.robolectric:android-all),
#         both checked against a fixed SHA-256.
#
# Settings (environment variables, all optional):
#   MIN_SDK, TARGET_SDK, VERSION_CODE, VERSION_NAME
#   KEYSTORE      path of a PKCS12 keystore. Unset = a throwaway key is made in out/ (pull-request builds).
#   KEY_ALIAS     alias inside the keystore (default: key)
#   KS_PASS       keystore password. It is read from the environment by keytool and apksigner, never put on a command line.
#   ANDROID_JAR   APT mode only: path of the android.jar substitute (default: downloaded to cache/)
#   R8LIB         APT mode only: path of r8lib.jar (default: downloaded to cache/)
#   JAVAC         javac to use (default: the one on PATH)
#   JAVA_RELEASE  javac --release value (default 11: no warning on JDK 17, 21, 25 and read by every recent d8)
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/out"
MIN_SDK="${MIN_SDK:-29}"
TARGET_SDK="${TARGET_SDK:-36}"      # a behaviour contract with Android: raise it by hand, never automatically
VERSION_CODE="${VERSION_CODE:-1}"
VERSION_NAME="${VERSION_NAME:-0.1.0}"
KEY_ALIAS="${KEY_ALIAS:-key}"
JAVAC="${JAVAC:-javac}"

say() { printf '\n== %s\n' "$*"; }

# ---------------------------------------------------------------- 1. find the tools
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
if [ -n "$SDK" ] && [ -d "$SDK/build-tools" ] && [ -d "$SDK/platforms" ]; then
    MODE=SDK
    # Newest build-tools: plain x.y.z folders only (no -rc), highest version last.
    BT_VERSION="$(ls -1 "$SDK/build-tools" | grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -n 1 || true)"
    # Newest stable platform: android-36, android-36.1, android-37.0 ... but not android-36-ext19 or android-37.2-beta3,
    # and never a platform of a later major version than the build-tools: an older aapt2 cannot read a newer
    # framework (measured: aapt2 2.19 fails on every framework newer than API 34).
    BT_MAJOR="${BT_VERSION%%.*}"
    PLATFORM="$(ls -1 "$SDK/platforms" | grep -E '^android-[0-9]+(\.[0-9]+)?$' | sort -V \
        | awk -F'[-.]' -v m="$BT_MAJOR" '$2 <= m' | tail -n 1 || true)"
    [ -n "$BT_VERSION" ] && [ -n "$PLATFORM" ] || { echo "no build-tools or platform found in $SDK"; exit 1; }
    BT="$SDK/build-tools/$BT_VERSION"
    ANDROID_JAR="$SDK/platforms/$PLATFORM/android.jar"
    PLATFORM_API="${PLATFORM#android-}"; PLATFORM_API="${PLATFORM_API%%.*}"
    [ "$PLATFORM_API" -ge "$TARGET_SDK" ] || { echo "newest platform $PLATFORM is older than TARGET_SDK $TARGET_SDK"; exit 1; }
    AAPT2="$BT/aapt2"; ZIPALIGN="$BT/zipalign"; APKSIGNER="$BT/apksigner"
    D8=("$BT/d8")
    D8_LIBS=(--lib "$ANDROID_JAR")      # the real android.jar holds the java.* classes too
    for tool in "$AAPT2" "$ZIPALIGN" "$APKSIGNER" "${D8[0]}"; do
        [ -x "$tool" ] || { echo "missing $tool"; exit 1; }
    done
    echo "mode SDK: build-tools $BT_VERSION, platform $PLATFORM"
else
    MODE=APT
    AAPT2=aapt2; ZIPALIGN=zipalign; APKSIGNER=apksigner
    for tool in "$AAPT2" "$ZIPALIGN" "$APKSIGNER" java curl zip; do
        command -v "$tool" >/dev/null || { echo "missing $tool: apt-get install -y aapt zipalign apksigner zip curl"; exit 1; }
    done
    fetch() {   # fetch <url> <file> <sha256>: download once, always check the hash
        [ -s "$2" ] || { mkdir -p "$(dirname "$2")"; curl -sS --fail --retry 5 --retry-delay 10 -o "$2" "$1"; }
        echo "$3  $2" | sha256sum --check --quiet
    }
    if [ -z "${R8LIB:-}" ]; then
        # 9.5.36 reads the class files of JDK 25 (major version 69). 8.5.35 stops at JDK 21 and then fails
        # on the --lib "$JDK_HOME" below with "Unsupported class file major version 69".
        R8LIB="$HERE/cache/r8lib-9.5.36.jar"
        fetch https://storage.googleapis.com/r8-releases/raw/9.5.36/r8lib.jar "$R8LIB" \
            a49726bc0e15ea0db9a5a29e2cb79a32d9c04d77df6abe7568acd66cc394e7c8
    fi
    D8=(java -cp "$R8LIB" com.android.tools.r8.D8)
    if [ -z "${ANDROID_JAR:-}" ]; then
        # API 34 is the newest framework the aapt2 of Ubuntu 24.04 (2.19) can read. Checked by its SHA-256.
        ALL=android-all-14-robolectric-10818077.jar
        ALL_SHA=6be2218c6a53fe3c57bc22ebdc723edcb7270a8a6f187545708aa5c0ed813977
        ANDROID_JAR="$HERE/cache/$ALL"
        fetch "https://repo1.maven.org/maven2/org/robolectric/android-all/14-robolectric-10818077/$ALL" "$ANDROID_JAR" "$ALL_SHA"
    fi
    # android-all holds the android.* classes but no java.* classes, so d8 also gets the JDK as a library.
    JDK_HOME="$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")"
    D8_LIBS=(--lib "$ANDROID_JAR" --lib "$JDK_HOME")
    echo "mode APT: $("$AAPT2" version 2>&1), android.jar substitute $(basename "$ANDROID_JAR")"
fi
JAVA_RELEASE="${JAVA_RELEASE:-11}"
"$JAVAC" -version
"${D8[@]}" --version

rm -rf "$OUT"
mkdir -p "$OUT/gen" "$OUT/classes" "$OUT/dex"

# ---------------------------------------------------------------- 2. self-check of the link parser (plain Java, no Android)
say "self-check: Link.java against test/LinkTest.java"
mkdir -p "$OUT/selftest"
"$JAVAC" --release "$JAVA_RELEASE" -Xlint:all -Xlint:-options -Werror -encoding UTF-8 -d "$OUT/selftest" \
    "$HERE/src/io/github/sga95/tvremote/Link.java" "$HERE/test/LinkTest.java"
java -cp "$OUT/selftest" io.github.sga95.tvremote.LinkTest

# ---------------------------------------------------------------- 3. resources
say "aapt2 compile: every file under res/ becomes a .flat file inside one zip"
"$AAPT2" compile --dir "$HERE/res" -o "$OUT/res.zip"

say "aapt2 link: binary manifest + resources.arsc + R.java"
"$AAPT2" link -o "$OUT/base.apk" \
    --manifest "$HERE/AndroidManifest.xml" \
    -I "$ANDROID_JAR" \
    --java "$OUT/gen" \
    --min-sdk-version "$MIN_SDK" --target-sdk-version "$TARGET_SDK" \
    --version-code "$VERSION_CODE" --version-name "$VERSION_NAME" \
    "$OUT/res.zip"

# ---------------------------------------------------------------- 4. Java to dex
say "javac --release $JAVA_RELEASE"
# --release fixes the language level and the class file version whatever JDK the machine has (a JDK 25
# default would otherwise write class files that an older d8 refuses). The android.jar goes on the class
# path: --release forbids -bootclasspath. -Xlint:-classfile hides only the notes about annotations inside the
# android.jar substitute of APT mode; every warning about our own source is an error.
find "$HERE/src" "$OUT/gen" -name '*.java' > "$OUT/sources.txt"
"$JAVAC" --release "$JAVA_RELEASE" -Xlint:all -Xlint:-options -Xlint:-classfile -Werror -encoding UTF-8 \
    -classpath "$ANDROID_JAR" -d "$OUT/classes" @"$OUT/sources.txt"

say "d8: class files to classes.dex"
find "$OUT/classes" -name '*.class' > "$OUT/classes.txt"
"${D8[@]}" --release --min-api "$MIN_SDK" "${D8_LIBS[@]}" --output "$OUT/dex" @"$OUT/classes.txt"

# ---------------------------------------------------------------- 5. package, align, sign
say "zip: add classes.dex at the top level of the APK"
cp "$OUT/base.apk" "$OUT/unaligned.apk"
TZ=UTC touch -d '1980-01-01 00:00:00' "$OUT/dex/classes.dex"     # a fixed date keeps the APK reproducible
(cd "$OUT/dex" && TZ=UTC zip -q -X -9 "$OUT/unaligned.apk" classes.dex)

say "zipalign: uncompressed entries start on a 4-byte boundary (must come before apksigner)"
# No -p and no -P 16: those only place uncompressed .so files on a page boundary and this APK has none.
"$ZIPALIGN" -f 4 "$OUT/unaligned.apk" "$OUT/aligned.apk"
"$ZIPALIGN" -c 4 "$OUT/aligned.apk"

if [ -z "${KEYSTORE:-}" ]; then
    say "keytool: throwaway signing key (this build cannot update an app signed with another key)"
    KEYSTORE="$OUT/throwaway.p12"
    KS_PASS="$(head -c 24 /dev/urandom | base64 | tr -d '/+=')"
    export KS_PASS
    keytool -genkeypair -keystore "$KEYSTORE" -storetype PKCS12 -storepass:env KS_PASS \
        -alias "$KEY_ALIAS" -keyalg EC -groupname secp256r1 -sigalg SHA256withECDSA \
        -validity 30 -dname "CN=tv-remote throwaway build"
fi
: "${KS_PASS:?KS_PASS must hold the keystore password}"
export KS_PASS

say "apksigner sign: APK Signature Scheme v2 and v3 (v1 is not needed from Android 7)"
"$APKSIGNER" sign --ks "$KEYSTORE" --ks-key-alias "$KEY_ALIAS" --ks-pass env:KS_PASS \
    --min-sdk-version "$MIN_SDK" \
    --v1-signing-enabled false --v2-signing-enabled true --v3-signing-enabled true --v4-signing-enabled false \
    --out "$OUT/tv-remote.apk" "$OUT/aligned.apk"

say "apksigner verify"
"$APKSIGNER" verify --verbose --print-certs --min-sdk-version "$MIN_SDK" "$OUT/tv-remote.apk"

say "result"
"$AAPT2" dump badging "$OUT/tv-remote.apk" | grep -E "^(package|sdkVersion|targetSdkVersion|uses-permission|application-label|launchable-activity)" || true
ls -l "$OUT/tv-remote.apk"
sha256sum "$OUT/tv-remote.apk"
