$ErrorActionPreference = 'Stop'
$sdk = "$env:LOCALAPPDATA\Android\Sdk"
$env:JAVA_HOME = 'C:\Program Files\Microsoft\jdk-17.0.19.10-hotspot'
$env:PATH = "$env:JAVA_HOME\bin;$sdk\platform-tools;$env:PATH"
$out = 'C:\tccapk-20261025\labtools'
New-Item -ItemType Directory -Force "$out\probe-classes", "$out\probe-dex" | Out-Null
New-Item -ItemType Directory -Force "$out\ui-classes" | Out-Null
& javac -source 8 -target 8 -encoding UTF-8 -cp "$sdk\platforms\android-36\android.jar;$sdk\platforms\android-36\uiautomator.jar;$sdk\platforms\android-36\optional\android.test.base.jar" -d "$out\ui-classes" "$PSScriptRoot\UiDump.java"
if ($LASTEXITCODE) { throw 'javac do coletor UI falhou' }
& "$sdk\build-tools\36.0.0\d8.bat" --lib "$sdk\platforms\android-36\android.jar" --min-api 24 --output "$out\tcc-ui.jar" "$out\ui-classes\lab\UiDump.class"
if ($LASTEXITCODE) { throw 'd8 do coletor UI falhou' }
& javac -source 8 -target 8 -encoding UTF-8 -cp "$sdk\platforms\android-36\android.jar" -d "$out\probe-classes" "$PSScriptRoot\StorageProbe.java"
if ($LASTEXITCODE) { throw 'javac falhou' }
& "$sdk\build-tools\36.0.0\d8.bat" --lib "$sdk\platforms\android-36\android.jar" --min-api 24 --output "$out\probe-dex" "$out\probe-classes\lab\StorageProbe.class"
if ($LASTEXITCODE) { throw 'd8 falhou' }
& "$sdk\build-tools\36.0.0\aapt.exe" package -f -M "$PSScriptRoot\AndroidManifest.xml" -I "$sdk\platforms\android-36\android.jar" -F "$out\probe-unsigned.apk"
if ($LASTEXITCODE) { throw 'aapt falhou' }
Push-Location "$out\probe-dex"
try { & "$sdk\build-tools\36.0.0\aapt.exe" add "$out\probe-unsigned.apk" classes.dex } finally { Pop-Location }
& "$sdk\build-tools\36.0.0\zipalign.exe" -f 4 "$out\probe-unsigned.apk" "$out\probe-aligned.apk"
& "$sdk\build-tools\36.0.0\apksigner.bat" sign --ks C:\tccapk-20261025\android\app\debug.keystore --ks-key-alias androiddebugkey --ks-pass pass:android --key-pass pass:android --out "$out\tcc-storage-probe.apk" "$out\probe-aligned.apk"
if ($LASTEXITCODE) { throw 'Assinatura falhou' }
