# Agentic Browser — multi-platform skill installer (Windows PowerShell)
# Usage:
#   irm https://raw.githubusercontent.com/BrendownFerreira/agentic-browser/main/install/install.ps1 | iex
#   .\install\install.ps1 -Target all -From .
param(
  [ValidateSet("all", "grok", "claude", "cursor", "codex", "agents", "cli")]
  [string]$Target = "all",
  [string]$From = "",
  [string]$Ref = "main",
  [string]$RepoUrl = "https://github.com/BrendownFerreira/agentic-browser.git"
)

$ErrorActionPreference = "Stop"
$SkillName = "agentic-browser"
$Managed = Join-Path $env:USERPROFILE ".agentic-browser"

function Resolve-Source {
  if ($From -and (Test-Path -LiteralPath $From -PathType Container)) {
    return (Resolve-Path $From).Path
  }
  $here = Split-Path -Parent $PSScriptRoot
  if (Test-Path (Join-Path $here "skill\SKILL.md")) {
    return $here
  }
  $tmp = Join-Path $env:TEMP ("agentic-browser-install-" + [guid]::NewGuid().ToString("n"))
  New-Item -ItemType Directory -Path $tmp | Out-Null
  $url = if ($From) { $From } else { $RepoUrl }
  Write-Host "Cloning $url ($Ref) ..."
  try {
    git clone --depth 1 --branch $Ref $url $tmp 2>$null
  } catch {
    git clone --depth 1 $url $tmp
  }
  return $tmp
}

function Install-SkillDir([string]$Dest, [string]$SrcSkill) {
  $parent = Split-Path -Parent $Dest
  New-Item -ItemType Directory -Force -Path $parent | Out-Null
  if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
  Copy-Item -Recurse $SrcSkill $Dest
  Write-Host "  skill → $Dest"
}

function Install-Cli {
  $bindir = Join-Path $env:USERPROFILE ".local\bin"
  New-Item -ItemType Directory -Force -Path $bindir | Out-Null
  $abPy = Join-Path $Managed "skill\scripts\ab.py"
  @"
@echo off
python "%USERPROFILE%\.agentic-browser\skill\scripts\ab.py" %*
"@ | Set-Content -Encoding ASCII (Join-Path $bindir "agentic-browser.cmd")
  @"
@echo off
"%~dp0agentic-browser.cmd" %*
"@ | Set-Content -Encoding ASCII (Join-Path $bindir "ab.cmd")
  Write-Host "  cli  → $bindir\agentic-browser.cmd (+ ab.cmd)"
  $pathUser = [Environment]::GetEnvironmentVariable("Path", "User")
  if ($pathUser -notlike "*$bindir*") {
    [Environment]::SetEnvironmentVariable("Path", "$pathUser;$bindir", "User")
    $env:Path = "$env:Path;$bindir"
    Write-Host "  PATH updated (User) — open a new terminal if needed"
  }
}

Write-Host "Installing Agentic Browser ($Ref) ..."
$src = Resolve-Source
$skillSrc = Join-Path $src "skill"
if (-not (Test-Path (Join-Path $skillSrc "SKILL.md"))) {
  throw "No skill/SKILL.md in $src"
}

New-Item -ItemType Directory -Force -Path $Managed | Out-Null
$managedSkill = Join-Path $Managed "skill"
if (Test-Path $managedSkill) { Remove-Item -Recurse -Force $managedSkill }
Copy-Item -Recurse $skillSrc $managedSkill

@{
  skill = $SkillName
  ref = $Ref
  source = $src
  installed_at = (Get-Date).ToUniversalTime().ToString("o")
} | ConvertTo-Json | Set-Content (Join-Path $Managed "install.json")

switch ($Target) {
  "all" {
    Install-SkillDir (Join-Path $env:USERPROFILE ".grok\skills\$SkillName") $managedSkill
    Install-SkillDir (Join-Path $env:USERPROFILE ".claude\skills\$SkillName") $managedSkill
    Install-SkillDir (Join-Path $env:USERPROFILE ".cursor\skills\$SkillName") $managedSkill
    Install-SkillDir (Join-Path $env:USERPROFILE ".codex\skills\$SkillName") $managedSkill
    Install-SkillDir (Join-Path $env:USERPROFILE ".agents\skills\$SkillName") $managedSkill
    Install-Cli
  }
  "grok"   { Install-SkillDir (Join-Path $env:USERPROFILE ".grok\skills\$SkillName") $managedSkill; Install-Cli }
  "claude" { Install-SkillDir (Join-Path $env:USERPROFILE ".claude\skills\$SkillName") $managedSkill; Install-Cli }
  "cursor" { Install-SkillDir (Join-Path $env:USERPROFILE ".cursor\skills\$SkillName") $managedSkill; Install-Cli }
  "codex"  { Install-SkillDir (Join-Path $env:USERPROFILE ".codex\skills\$SkillName") $managedSkill; Install-Cli }
  "agents" { Install-SkillDir (Join-Path $env:USERPROFILE ".agents\skills\$SkillName") $managedSkill; Install-Cli }
  "cli"    { Install-Cli }
}

Write-Host "Installing Playwright runtime ..."
python (Join-Path $managedSkill "scripts\ab.py") setup

Write-Host ""
Write-Host "Done. Try:"
Write-Host "  agentic-browser doctor"
Write-Host "  agentic-browser qa https://example.com"
