param(
    [string]$CoreRoot = "D:\Actual Project Files\Project Nirqoba"
)

# Links the Nirqoba SDK libraries (Vulkan loader, Win32, standard library)
# into the graphics checkout at lib/, the same relative layout used by an
# installed SDK. The junctions are git-ignored and never committed.

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$libRoot = Join-Path $repoRoot "lib"
if (!(Test-Path $libRoot)) {
    New-Item -ItemType Directory -Path $libRoot | Out-Null
}

foreach ($name in @("vulkan", "win32", "std")) {
    $target = Join-Path $CoreRoot "lib\$name"
    if (!(Test-Path $target)) {
        throw "Nirqoba SDK library not found: $target"
    }
    $link = Join-Path $libRoot $name
    if (Test-Path $link) {
        Write-Host "exists  lib/$name"
        continue
    }
    New-Item -ItemType Junction -Path $link -Target $target | Out-Null
    Write-Host "linked  lib/$name -> $target"
}
