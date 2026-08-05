param(
  [string]$RepoUrl = "https://github.com/BrendownFerreira/agentic-browser.git",
  [string]$Ref = "main",
  [ValidateSet("all", "grok", "claude", "cursor", "codex", "agents", "cli")]
  [string]$Target = "all"
)
$ErrorActionPreference = "Stop"
& "$PSScriptRoot\install.ps1" -Target $Target -From $RepoUrl -Ref $Ref
