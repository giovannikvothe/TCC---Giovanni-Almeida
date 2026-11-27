#!/usr/bin/env bash
set -euo pipefail
SOURCE="$(cd "$(dirname "$0")/../../app" && pwd)"
TOOLS=/opt/wifi-token-android-tools
BUILD=/opt/wifi-token-apk-20261127
mkdir -p "$TOOLS" "$BUILD"
if [ ! -x "$TOOLS/node/bin/node" ]; then
  curl -fL --retry 3 https://nodejs.org/dist/v24.18.0/node-v24.18.0-linux-x64.tar.xz -o "$TOOLS/node.tar.xz"
  curl -fL --retry 3 https://nodejs.org/dist/v24.18.0/SHASUMS256.txt -o "$TOOLS/node-shasums.txt"
  expected=$(grep ' node-v24.18.0-linux-x64.tar.xz$' "$TOOLS/node-shasums.txt" | cut -d' ' -f1)
  echo "$expected  $TOOLS/node.tar.xz" | sha256sum -c -
  mkdir -p "$TOOLS/node"
  tar -xJf "$TOOLS/node.tar.xz" -C "$TOOLS/node" --strip-components=1
fi
export PATH="$TOOLS/node/bin:$PATH"
export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
export ANDROID_HOME="$TOOLS/sdk"
export ANDROID_SDK_ROOT="$ANDROID_HOME"
export NODE_ENV=production
export CI=1
if [ ! -x "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" ]; then
  curl -fL --retry 3 https://dl.google.com/android/repository/commandlinetools-linux-15859902_latest.zip -o "$TOOLS/cmdline.zip"
  echo "4e4c464f145a7512b57d088ac6c278c03c9eea610886b35a5e0804e74eedf583  $TOOLS/cmdline.zip" | sha256sum -c -
  mkdir -p "$ANDROID_HOME/cmdline-tools"
  unzip -q "$TOOLS/cmdline.zip" -d "$TOOLS/cmdline-unpacked"
  mv "$TOOLS/cmdline-unpacked/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest"
fi
set +o pipefail
yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --licenses > "$TOOLS/licenses.log"
set -o pipefail
"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" 'platform-tools' 'platforms;android-36' 'build-tools;36.0.0'
for file in App.js app.json babel.config.js index.js package.json package-lock.json .gitignore; do cp "$SOURCE/$file" "$BUILD/"; done
cp -r "$SOURCE/src" "$SOURCE/assets" "$BUILD/"
cd "$BUILD"
npm ci --include=dev --no-audit
npx expo prebuild --platform android --no-install
# Verify the standard development signing identity matches the previous APK.
fingerprint=$(keytool -list -v -keystore android/app/debug.keystore -storepass android 2>/dev/null | awk '/SHA256:/{print $2}' | tr -d ':' | tr '[:upper:]' '[:lower:]')
if [ "$fingerprint" != fac61745dc0903786fb9ede62a962b399f7348f0bb6f899b8332667591033b9c ]; then
  echo 'Signing certificate differs from previous APK; refusing an incompatible update.' >&2
  exit 2
fi
chmod +x android/gradlew
android/gradlew -p android assembleRelease --console=plain --max-workers=2
APK="$BUILD/android/app/build/outputs/apk/release/app-release.apk"
"$ANDROID_HOME/build-tools/36.0.0/apksigner" verify --verbose --print-certs "$APK"
"$ANDROID_HOME/build-tools/36.0.0/zipalign" -c -P 16 4 "$APK"
"$ANDROID_HOME/build-tools/36.0.0/aapt" dump badging "$APK" > "$BUILD/apk-manifest.txt"
OUTPUT="$SOURCE/build-output/wifi-token-generator-1.0.2-cpf-visivel-2026-11-27.apk"
cp "$APK" "$OUTPUT"
sha256sum "$OUTPUT" > "$OUTPUT.sha256"
echo "APK: $OUTPUT"
