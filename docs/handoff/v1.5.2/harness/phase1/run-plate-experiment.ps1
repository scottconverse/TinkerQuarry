# Headless SolidCraft plate experiment harness
# SolidCraft v0.52.0 (tangency-labs/solidcraft), Windows x64 CLI.
#
# Runs, in order:
#   plate-5mm-rep1..3   fresh 50x50x10 mm plate, centered through-bore driven by
#                       named parameter bore_d = 5 mm; save; cold reopen; STEP+STL
#   plate-8mm-01        edit bore_d to 8 mm from the saved 5 mm document; save;
#                       cold reopen; STEP+STL
#   fails-invalid-diameter, fails-zero-diameter, fails-broken-reference,
#   fails-unsupported-operation, fails-unsupported-format, fails-interruption
#   observations-bore-60mm  (accepted but splits the body; recorded, not a pass)
#
# Every attempt gets a fresh staging directory under runs\. Complete runs are
# copied to evidence\promoted\. Commands, versions, hashes, artifacts, warnings
# and checks are written per run (manifest.json) and aggregated in
# evidence\manifest.json.
#
# Usage:
#   pwsh -NoProfile -File run-plate-experiment.ps1 [-Root C:\path]
#   -SkipDownload reuses verified archives already in <Root>\downloads.

param(
    [Parameter(Mandatory)][string]$Root,
    [switch]$SkipDownload
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$script:Exe = $null
$RunsDir = Join-Path $Root 'runs'
$EvidenceDir = Join-Path $Root 'evidence'
$PromotedDir = Join-Path $EvidenceDir 'promoted'
$IntroDir = Join-Path $EvidenceDir 'introspection'
$DownloadDir = Join-Path $Root 'downloads'
$ToolDir = Join-Path $Root 'tool'

$ReleaseTag = 'v0.52.0'
$ReleaseBase = "https://github.com/tangency-labs/solidcraft/releases/download/$ReleaseTag"
$Assets = @(
    @{ Name = 'solidcraft-cli-0.52.0-windows-x64.zip'
       Sha  = 'f4116ed0385ca3cb788ceba84bd01c0996685c0ca5dfeef20e6137d479909f85' },
    @{ Name = 'solidcraft-windows-x64-portable.zip'
       Sha  = 'f994c8b452f05cfb56569765ef3074c953f01b21260301d7944c1ca995ba04da' },
    @{ Name = 'SHA256SUMS.txt'
       Sha  = '321786c95717acbbafa9104dcaca651aaa546d6e1d1f0a118ecf073dbbba9b7b' }
)

foreach ($d in @($RunsDir, $EvidenceDir, $PromotedDir, $IntroDir, $DownloadDir, $ToolDir)) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}

# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
function Get-Sha([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Write-JsonFile([string]$Path, $Object) {
    $json = ConvertTo-Json -InputObject $Object -Depth 30
    [IO.File]::WriteAllText($Path, $json + "`n", [Text.UTF8Encoding]::new($false))
}

function Read-JsonFile([string]$Path) {
    $raw = [IO.File]::ReadAllText($Path)
    if ([string]::IsNullOrWhiteSpace($raw)) { return $null }
    return ConvertFrom-Json -InputObject $raw -Depth 50
}

function Invoke-Cli {
    param(
        [string[]]$CliArgs,
        [string]$OutFile,
        [string]$ErrFile,
        [string]$WorkingDirectory
    )
    $psi = [System.Diagnostics.ProcessStartInfo]::new()
    $psi.FileName = $script:Exe
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    if ($WorkingDirectory) { $psi.WorkingDirectory = $WorkingDirectory }
    foreach ($a in $CliArgs) { [void]$psi.ArgumentList.Add([string]$a) }

    $p = [System.Diagnostics.Process]::Start($psi)
    $soTask = $p.StandardOutput.ReadToEndAsync()
    $seTask = $p.StandardError.ReadToEndAsync()
    $p.WaitForExit()
    $stdout = $soTask.Result
    $stderr = $seTask.Result
    if ($OutFile) { [IO.File]::WriteAllText($OutFile, $stdout, [Text.UTF8Encoding]::new($false)) }
    if ($ErrFile) { [IO.File]::WriteAllText($ErrFile, $stderr, [Text.UTF8Encoding]::new($false)) }
    [pscustomobject]@{
        ExitCode = $p.ExitCode
        Stdout   = $stdout
        Stderr   = $stderr
        ArgumentLine = ($CliArgs -join ' ')
    }
}

function Invoke-Logged {
    param(
        [string]$Stage,
        [string]$Log,
        [string]$Name,
        [string[]]$CliArgs
    )
    $quoted = $CliArgs | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
    Add-Content -LiteralPath $Log -Value ("[" + (Get-Date).ToUniversalTime().ToString('o') + "] " + $script:Exe + " " + ($quoted -join ' '))
    Invoke-Cli -CliArgs $CliArgs -OutFile (Join-Path $Stage "$Name.out.txt") `
        -ErrFile (Join-Path $Stage "$Name.err.txt") -WorkingDirectory $Stage
}

function New-Stage([string]$Id) {
    $stage = Join-Path $RunsDir $Id
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $stage | Out-Null
    return $stage
}

function Add-Check {
    param($Checks, [string]$Name, [bool]$Pass, $Expected, $Actual)
    $Checks.Add([pscustomobject]@{
        name     = $Name
        pass     = $Pass
        expected = $Expected
        actual   = $Actual
    })
}

function Get-Warnings {
    param($BuildResults, $EvalJson, $ExportResults, $StderrText, [string[]]$Extra)
    $w = [System.Collections.Generic.List[string]]::new()
    foreach ($r in @($BuildResults)) {
        if ($null -ne $r -and $r.PSObject.Properties['warning'] -and $r.warning) { $w.Add("step $($r.feature) $($r.name): $($r.warning)") }
    }
    if ($EvalJson) {
        foreach ($f in @($EvalJson.timeline)) {
            if ($null -ne $f -and $f.PSObject.Properties['warning'] -and $f.warning) { $w.Add("timeline $($f.name): $($f.warning)") }
        }
        foreach ($b in @($EvalJson.bodies)) {
            if ($null -ne $b -and $b.PSObject.Properties['notes']) {
                foreach ($n in @($b.notes)) { if ($n) { $w.Add("body $($b.name): $n") } }
            }
        }
    }
    foreach ($r in @($ExportResults)) {
        if ($null -eq $r) { continue }
        if ($r.PSObject.Properties['warnings']) {
            foreach ($x in @($r.warnings)) { if ($x) { $w.Add("export $($r.path): $x") } }
        }
        if ($r.PSObject.Properties['skipped']) {
            foreach ($x in @($r.skipped)) { if ($x) { $w.Add("export skipped $($r.path): $x") } }
        }
    }
    foreach ($line in ([string]$StderrText -split "`r?`n")) {
        if ($line -match '(?i)warning|skipped') { $w.Add("stderr: $line") }
    }
    foreach ($x in @($Extra)) { if ($x) { $w.Add($x) } }
    return @($w | Select-Object -Unique)
}

function Read-FirstJson([string]$Text) {
    $i = $Text.IndexOf('{')
    if ($i -lt 0) { return $null }
    return ConvertFrom-Json -InputObject $Text.Substring($i) -Depth 50
}

function Get-TextconvDocument([string]$Text) {
    # textconv prints "# SolidCraft container {...}", then "# document.json",
    # then the design JSON, then one line per other file.
    $lines = $Text -split "`r?`n"
    $start = -1
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match '^#\s*document\.json\s*$') { $start = $i + 1; break }
    }
    if ($start -lt 0) {
        for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i].Trim() -eq '{') { $start = $i; break } }
    }
    if ($start -lt 0) { return $null }
    $end = -1
    for ($i = $start; $i -lt $lines.Count; $i++) { if ($lines[$i] -eq '}') { $end = $i; break } }
    if ($end -lt 0) { return $null }
    return ConvertFrom-Json -InputObject (($lines[$start..$end]) -join "`n") -Depth 50
}

# --------------------------------------------------------------------------
# 1. acquire and verify the pinned release assets, then extract the CLI
# --------------------------------------------------------------------------
Write-Host "== acquiring $ReleaseTag assets =="
$assetRecords = @()
foreach ($a in $Assets) {
    $dest = Join-Path $DownloadDir $a.Name
    if ($SkipDownload -and -not (Test-Path -LiteralPath $dest)) {
        throw "-SkipDownload given but $dest is missing"
    }
    if (-not (Test-Path -LiteralPath $dest) -or (Get-Sha $dest) -ne $a.Sha) {
        Write-Host "downloading $($a.Name)"
        & curl.exe -sS -L --retry 3 --retry-delay 2 -o $dest "$ReleaseBase/$($a.Name)"
        if ($LASTEXITCODE -ne 0) { throw "download failed for $($a.Name)" }
    }
    $actual = Get-Sha $dest
    $bytes = (Get-Item -LiteralPath $dest).Length
    if ($actual -ne $a.Sha) { throw "SHA-256 mismatch for $($a.Name): expected $($a.Sha), got $actual" }
    $assetRecords += [pscustomobject]@{
        name = $a.Name; url = "$ReleaseBase/$($a.Name)"; bytes = $bytes
        sha256 = $actual; expected_sha256 = $a.Sha; verified = $true
    }
}

$sumsPath = Join-Path $DownloadDir 'SHA256SUMS.txt'
$sumsOk = $true
foreach ($a in $Assets) {
    if ($a.Name -eq 'SHA256SUMS.txt') { continue }
    $line = (Get-Content -LiteralPath $sumsPath | Where-Object { $_ -match [regex]::Escape($a.Name) + '$' })
    if (-not $line -or -not $line.StartsWith($a.Sha)) { $sumsOk = $false }
}
if (-not $sumsOk) { throw "SHA256SUMS.txt does not list the expected hashes" }

$cliZip = Join-Path $DownloadDir 'solidcraft-cli-0.52.0-windows-x64.zip'
$extractDir = Join-Path $ToolDir 'solidcraft-cli-0.52.0-windows-x64'
if (Test-Path -LiteralPath $extractDir) { Remove-Item -LiteralPath $extractDir -Recurse -Force }
Expand-Archive -LiteralPath $cliZip -DestinationPath $ToolDir -Force
$script:Exe = Join-Path $extractDir 'solidcraft-cli.exe'
if (-not (Test-Path -LiteralPath $script:Exe)) { throw "solidcraft-cli.exe not found after extraction" }
$exeSha = Get-Sha $script:Exe
$exeBytes = (Get-Item -LiteralPath $script:Exe).Length

# Refuse to run if Defender/SmartScreen never let the binary start; report instead.
$probe = Invoke-Cli -CliArgs @('--version')
if ($probe.ExitCode -ne 0) {
    throw "CLI did not run (exit $($probe.ExitCode)): $($probe.Stderr). Stop: do not disable protections."
}

# --------------------------------------------------------------------------
# 2. introspection
# --------------------------------------------------------------------------
Write-Host "== introspection =="
$ver = Invoke-Cli -CliArgs @('--version')
[IO.File]::WriteAllText((Join-Path $IntroDir 'version.txt'), $ver.Stdout + $ver.Stderr, [Text.UTF8Encoding]::new($false))
$help = Invoke-Cli -CliArgs @('--help')
[IO.File]::WriteAllText((Join-Path $IntroDir 'help.txt'), $help.Stdout + $help.Stderr, [Text.UTF8Encoding]::new($false))
$schemas = Invoke-Cli -CliArgs @('commands', '--schemas')
[IO.File]::WriteAllText((Join-Path $IntroDir 'commands-schemas.json'), $schemas.Stdout, [Text.UTF8Encoding]::new($false))
$registry = Invoke-Cli -CliArgs @('commands')
[IO.File]::WriteAllText((Join-Path $IntroDir 'commands-list.json'), $registry.Stdout, [Text.UTF8Encoding]::new($false))
foreach ($c in @('sketch.circle.center', 'sketch.create', 'sketch.finish', 'solid.box', 'solid.extrude',
        'file.save_as', 'file.export', 'file.export_step', 'file.export_stl', 'parameters.add',
        'parameters.change', 'parameters.list', 'timeline.inspect')) {
    $r = Invoke-Cli -CliArgs @('commands', '--id', $c)
    [IO.File]::WriteAllText((Join-Path $IntroDir "cmd-$c.json"), $r.Stdout, [Text.UTF8Encoding]::new($false))
}
$versionLine = ([string]$ver.Stdout).Trim()
if ($versionLine -notmatch '0\.52\.0') { throw "unexpected CLI version: $versionLine" }

# --------------------------------------------------------------------------
# 3. experiment definitions
# --------------------------------------------------------------------------
$BuildCommands = @{
    commands = @(
        @{ command = 'parameters.add'; params = @{ name = 'plate_w'; expression = '50 mm'; comment = 'plate width' } },
        @{ command = 'parameters.add'; params = @{ name = 'plate_d'; expression = '50 mm'; comment = 'plate depth' } },
        @{ command = 'parameters.add'; params = @{ name = 'plate_h'; expression = '10 mm'; comment = 'plate height' } },
        @{ command = 'parameters.add'; params = @{ name = 'bore_d'; expression = '5 mm'; comment = 'driving bore diameter' } },
        @{ command = 'solid.box'; params = @{ length = 'plate_w'; width = 'plate_d'; height = 'plate_h'; corner = @(0, 0, 0); body_name = 'Plate'; name = 'Plate' } },
        @{ command = 'sketch.create'; params = @{ plane = 'XY'; name = 'Bore' } },
        @{ command = 'sketch.circle.center'; params = @{ center = @('plate_w / 2', 'plate_d / 2'); diameter = 'bore_d'; id = 'bore_circle' } },
        @{ command = 'sketch.finish'; params = @{} },
        @{ command = 'solid.extrude'; params = @{ distance = 'plate_h'; direction = 'positive'; operation = 'cut'; name = 'Bore Cut' } }
    )
}

function Get-AnalyticVolume([double]$d) {
    return 50.0 * 50.0 * 10.0 - [math]::PI * [math]::Pow($d / 2.0, 2) * 10.0
}

$script:AllRuns = [System.Collections.Generic.List[object]]::new()
$script:AllWarnings = [System.Collections.Generic.List[string]]::new()
$script:AnyFailure = $false

function Complete-Run {
    param(
        [string]$Id,
        [string]$Stage,
        $Checks,
        [string]$Kind,
        [hashtable]$Extra = @{}
    )
    $failed = @($Checks | Where-Object { -not $_.pass })
    $status = if ($failed.Count -eq 0) { 'complete' } else { 'incomplete' }

    $artifacts = @()
    foreach ($f in (Get-ChildItem -LiteralPath $Stage -File | Sort-Object Name)) {
        $artifacts += [pscustomobject]@{
            name = $f.Name; bytes = $f.Length; sha256 = (Get-Sha $f.FullName)
        }
    }

    $commandsLog = Join-Path $Stage 'commands.log'
    $commandLines = if (Test-Path -LiteralPath $commandsLog) { @(Get-Content -LiteralPath $commandsLog) } else { @() }

    $manifest = [ordered]@{
        run_id = $Id
        kind = $Kind
        status = $status
        started_utc = $Extra['started_utc']
        finished_utc = (Get-Date).ToUniversalTime().ToString('o')
        tool = [ordered]@{
            name = 'solidcraft-cli'; version = $versionLine; exe_sha256 = $exeSha; exe_bytes = $exeBytes
        }
        commands = $commandLines
        checks = @($Checks)
        warnings = @($Extra['warnings'])
        artifacts = $artifacts
        notes = @($Extra['notes'])
    }
    Write-JsonFile (Join-Path $Stage 'manifest.json') $manifest

    $script:AllRuns.Add([pscustomobject]@{
        run_id = $Id; status = $status; kind = $Kind; path = $Stage
        failed_checks = @($failed | ForEach-Object { $_.name })
        manifest = (Join-Path $Stage 'manifest.json')
    })
    foreach ($w in @($Extra['warnings'])) { if ($w) { $script:AllWarnings.Add("${Id}: $w") } }

    if ($status -eq 'complete') {
        $dest = Join-Path $PromotedDir $Id
        if (Test-Path -LiteralPath $dest) { Remove-Item -LiteralPath $dest -Recurse -Force }
        Copy-Item -LiteralPath $Stage -Destination $dest -Recurse
        Write-Host "  promoted $Id"
    } else {
        Write-Host "  INCOMPLETE $Id : $($failed.name -join ', ')"
    }
    if ($status -ne 'complete') { $script:AnyFailure = $true }
}

function Get-DocChecks {
    param($Doc, [double]$Diameter, $Checks, [string]$Prefix = '')
    $expectedVolume = Get-AnalyticVolume $Diameter
    $boreParam = @($Doc.params | Where-Object { $_.name -eq 'bore_d' })
    $drivenParam = @($Doc.params | Where-Object { $_.name -eq 'd4' })
    $featureNames = @($Doc.features | ForEach-Object { $_.name })
    $dim = $null; $circle = $null; $center = $null
    foreach ($f in @($Doc.features)) {
        if ($f.type -eq 'sketch') {
            foreach ($k in @($f.sketch.constraints)) { if ($k.type -eq 'diameter') { $dim = $k } }
            foreach ($c in @($f.sketch.curves)) { if ($c.type -eq 'circle') { $circle = $c } }
            foreach ($p in @($f.sketch.points)) { if ($p.id -eq 'p1') { $center = $p } }
        }
    }
    Add-Check $Checks "${Prefix}doc_format" ($Doc.format -eq 'solidcraft/75') 'solidcraft/75' $Doc.format
    Add-Check $Checks "${Prefix}feature_count" (@($Doc.features).Count -eq 3) 3 @($Doc.features).Count
    Add-Check $Checks "${Prefix}feature_names" (($featureNames -join ',') -eq 'Plate,Bore,Bore Cut') 'Plate,Bore,Bore Cut' ($featureNames -join ',')
    Add-Check $Checks "${Prefix}bore_param_expression" ($boreParam.Count -eq 1 -and $boreParam[0].expr -eq "$Diameter mm") "$Diameter mm" $(if ($boreParam.Count) { $boreParam[0].expr } else { 'missing' })
    Add-Check $Checks "${Prefix}driven_dimension_identity" ($drivenParam.Count -eq 1 -and $drivenParam[0].expr -eq 'bore_d' -and $drivenParam[0].model -eq $true) 'd4.expr = bore_d' $(if ($drivenParam.Count) { "d4.expr = $($drivenParam[0].expr)" } else { 'missing' })
    Add-Check $Checks "${Prefix}diameter_constraint" ($null -ne $dim -and $dim.param -eq 'd4' -and [math]::Abs([double]$dim.value - $Diameter) -lt 1e-9) "diameter $Diameter driven by d4" $(if ($dim) { "diameter $($dim.value) driven by $($dim.param)" } else { 'missing' })
    Add-Check $Checks "${Prefix}circle_radius" ($null -ne $circle -and [math]::Abs([double]$circle.r - ($Diameter / 2.0)) -lt 1e-9) ($Diameter / 2.0) $(if ($circle) { $circle.r } else { 'missing' })
    Add-Check $Checks "${Prefix}centered_by_expressions" ($null -ne $center -and $center.exprs.x -eq 'plate_w / 2' -and $center.exprs.y -eq 'plate_d / 2') 'plate_w / 2, plate_d / 2' $(if ($center) { "$($center.exprs.x), $($center.exprs.y)" } else { 'missing' })
}

function Invoke-PlateBuild {
    param([string]$Id)
    $stage = New-Stage $Id
    $log = Join-Path $stage 'commands.log'
    $started = (Get-Date).ToUniversalTime().ToString('o')
    $checks = [System.Collections.Generic.List[object]]::new()

    Write-JsonFile (Join-Path $stage 'build.json') $BuildCommands

    # process 1: build and save the native document
    $build = Invoke-Logged -Stage $stage -Log $log -Name 'build' `
        -CliArgs @('run', (Join-Path $stage 'build.json'), '--save', (Join-Path $stage 'plate5.sc'),
                   '--results', '--json-out', (Join-Path $stage 'build-results.json'))
    Add-Check $checks 'build_process_exit' ($build.ExitCode -eq 0) 0 $build.ExitCode
    $saved = Join-Path $stage 'plate5.sc'
    Add-Check $checks 'native_document_saved' (Test-Path -LiteralPath $saved) $true (Test-Path -LiteralPath $saved)
    $savedSha = if (Test-Path -LiteralPath $saved) { Get-Sha $saved } else { $null }

    # process 1b: save a cache-free copy, so the cold reopen must rebuild geometry
    $params = @{ path = (Join-Path $stage 'plate5-cachefree.sc'); cache = $false; overwrite = $true } | ConvertTo-Json -Compress
    $strip = Invoke-Logged -Stage $stage -Log $log -Name 'save-cachefree' `
        -CliArgs @('exec', '--in', $saved, 'file.save_as', $params)
    $cachefree = Join-Path $stage 'plate5-cachefree.sc'
    Add-Check $checks 'cachefree_save_exit' ($strip.ExitCode -eq 0) 0 $strip.ExitCode
    Add-Check $checks 'cachefree_document_exists' (Test-Path -LiteralPath $cachefree) $true (Test-Path -LiteralPath $cachefree)
    Add-Check $checks 'cachefree_is_smaller' ((Test-Path -LiteralPath $cachefree) -and (Get-Item $cachefree).Length -lt (Get-Item $saved).Length) 'smaller than cached save' $(if (Test-Path $cachefree) { (Get-Item $cachefree).Length } else { 'missing' })

    # process 2 onward: cold reopen of the cache-free native document
    $history = Invoke-Logged -Stage $stage -Log $log -Name 'history' -CliArgs @('script', $cachefree, '--out', (Join-Path $stage 'history.json'))
    $eval = Invoke-Logged -Stage $stage -Log $log -Name 'eval' -CliArgs @('eval', '--in', $cachefree, '--json-out', (Join-Path $stage 'eval.json'))
    $textconv = Invoke-Logged -Stage $stage -Log $log -Name 'textconv' -CliArgs @('textconv', $cachefree)
    [IO.File]::WriteAllText((Join-Path $stage 'plate5.textconv.txt'), $textconv.Stdout, [Text.UTF8Encoding]::new($false))
    Add-Check $checks 'cold_reopen_exits' (($history.ExitCode -eq 0) -and ($eval.ExitCode -eq 0) -and ($textconv.ExitCode -eq 0)) '0,0,0' "$($history.ExitCode),$($eval.ExitCode),$($textconv.ExitCode)"

    $exportScript = @{
        commands = @(
            @{ command = 'file.export_step'; params = @{ path = (Join-Path $stage 'plate5.step') } },
            @{ command = 'file.export_stl'; params = @{ path = (Join-Path $stage 'plate5.stl') } }
        )
    }
    Write-JsonFile (Join-Path $stage 'export.json') $exportScript
    $export = Invoke-Logged -Stage $stage -Log $log -Name 'export' `
        -CliArgs @('run', (Join-Path $stage 'export.json'), '--in', $cachefree, '--results', '--json-out', (Join-Path $stage 'export-results.json'))

    $evalJson = if (Test-Path (Join-Path $stage 'eval.json')) { Read-JsonFile (Join-Path $stage 'eval.json') } else { $null }
    $doc = $null
    if ($textconv.Stdout) { $doc = Get-TextconvDocument $textconv.Stdout }
    if ($doc) { Get-DocChecks -Doc $doc -Diameter 5.0 -Checks $checks }

    $historyJson = if (Test-Path (Join-Path $stage 'history.json')) { Read-JsonFile (Join-Path $stage 'history.json') } else { $null }
    Add-Check $checks 'history_design_format' ($historyJson -and $historyJson.about.format -eq 'solidcraft/75') 'solidcraft/75' $(if ($historyJson) { $historyJson.about.format } else { 'missing' })
    $historyNames = if ($historyJson) { @($historyJson.commands | Where-Object { $_.command -eq 'timeline.add' } | ForEach-Object { $_.params.feature.name }) } else { @() }
    Add-Check $checks 'history_has_three_features' (($historyNames -join ',') -eq 'Plate,Bore,Bore Cut') 'Plate,Bore,Bore Cut' ($historyNames -join ',')

    $body = if ($evalJson) { @($evalJson.bodies)[0] } else { $null }
    $expectedVolume = Get-AnalyticVolume 5.0
    Add-Check $checks 'body_count' ($evalJson -and $evalJson.body_count -eq 1) 1 $(if ($evalJson) { $evalJson.body_count } else { 'missing' })
    Add-Check $checks 'body_closed' ($body -and $body.closed -eq $true) $true $(if ($body) { $body.closed } else { 'missing' })
    Add-Check $checks 'volume_within_0.5pct' ($body -and [math]::Abs([double]$body.volume_mm3 - $expectedVolume) / $expectedVolume -lt 0.005) $expectedVolume $(if ($body) { $body.volume_mm3 } else { 'missing' })
    Add-Check $checks 'bbox_50x50x10' ($body -and [math]::Abs($body.bbox.min[0]) -lt 1e-6 -and [math]::Abs($body.bbox.min[1]) -lt 1e-6 -and [math]::Abs($body.bbox.min[2]) -lt 1e-6 -and [math]::Abs($body.bbox.max[0] - 50) -lt 1e-6 -and [math]::Abs($body.bbox.max[1] - 50) -lt 1e-6 -and [math]::Abs($body.bbox.max[2] - 10) -lt 1e-6) '0,0,0..50,50,10' $(if ($body) { "$($body.bbox.min)..$($body.bbox.max)" } else { 'missing' })
    Add-Check $checks 'one_cylindrical_face' ($body -and $body.face_types.cylinder -eq 1) 1 $(if ($body) { $body.face_types.cylinder } else { 'missing' })
    Add-Check $checks 'reopened_param_bore_d' ($evalJson -and @($evalJson.params | Where-Object { $_.name -eq 'bore_d' -and $_.expression -eq '5 mm' }).Count -eq 1) 'bore_d = 5 mm' $(if ($evalJson) { (@($evalJson.params | Where-Object { $_.name -eq 'bore_d' })[0]).expression } else { 'missing' })

    # direct measurement of every face; the cylinder reports the diameter
    if ($body) {
        $cyl = $null
        $faceResults = @()
        for ($i = 0; $i -lt [int]$body.faces; $i++) {
            $measureParams = @{ items = @(@{ type = 'face'; body = 'Plate'; index = $i }) } | ConvertTo-Json -Depth 5 -Compress
            $measure = Invoke-Logged -Stage $stage -Log $log -Name "measure-face-$i" `
                -CliArgs @('exec', '--in', $cachefree, 'inspect.measure', $measureParams)
            $mJson = Read-FirstJson $measure.Stdout
            if ($mJson) {
                $faceResults += $mJson
                foreach ($it in @($mJson.items)) { if ($it.PSObject.Properties['diameter']) { $cyl = $it } }
            }
        }
        Write-JsonFile (Join-Path $stage 'measure-faces.json') @($faceResults)
        Add-Check $checks 'measured_bore_diameter' ($cyl -and [math]::Abs([double]$cyl.diameter - 5.0) -le 0.05) '5.0 +/- 0.05' $(if ($cyl) { $cyl.diameter } else { 'missing' })
        Add-Check $checks 'bore_center' ($cyl -and [math]::Abs($cyl.center[0] - 25) -lt 1e-6 -and [math]::Abs($cyl.center[1] - 25) -lt 1e-6) '25,25' $(if ($cyl) { "$($cyl.center[0]),$($cyl.center[1])" } else { 'missing' })
    }

    $stepPath = Join-Path $stage 'plate5.step'
    $stlPath = Join-Path $stage 'plate5.stl'
    Add-Check $checks 'export_exit' ($export.ExitCode -eq 0) 0 $export.ExitCode
    Add-Check $checks 'step_exists' (Test-Path -LiteralPath $stepPath) $true (Test-Path -LiteralPath $stepPath)
    Add-Check $checks 'stl_exists' (Test-Path -LiteralPath $stlPath) $true (Test-Path -LiteralPath $stlPath)

    if (Test-Path -LiteralPath $stepPath) {
        $stepText = [IO.File]::ReadAllText($stepPath)
        $radii = [regex]::Matches($stepText, "CYLINDRICAL_SURFACE\('[^']*',#\d+,([0-9.]+)\)") | ForEach-Object { [double]$_.Groups[1].Value }
        $okRadius = @($radii | Where-Object { [math]::Abs($_ - 2.5) -lt 1e-6 }).Count -ge 1
        Add-Check $checks 'step_cylinder_radius' $okRadius '2.5' (($radii | ForEach-Object { $_.ToString() }) -join ',')
    }

    if (Test-Path -LiteralPath $stlPath) {
        $stlMeasurePath = Join-Path $stage 'stl-measure.json'
        & python (Join-Path $PSScriptRoot 'measure_stl.py') $stlPath --json-out $stlMeasurePath | Out-Null
        Add-Content -LiteralPath $log -Value ("[" + (Get-Date).ToUniversalTime().ToString('o') + "] python measure_stl.py $stlPath --json-out $stlMeasurePath")
        $stl = if (Test-Path $stlMeasurePath) { Read-JsonFile $stlMeasurePath } else { $null }
        Add-Check $checks 'stl_closed' ($stl -and $stl.closed -eq $true -and $stl.open_edges -eq 0 -and $stl.nonmanifold_edges -eq 0) 'closed, 0 open, 0 non-manifold' $(if ($stl) { "closed=$($stl.closed) open=$($stl.open_edges) nonmanifold=$($stl.nonmanifold_edges)" } else { 'missing' })
        Add-Check $checks 'stl_volume_within_0.5pct' ($stl -and [math]::Abs([double]$stl.signed_volume_mm3 - $expectedVolume) / $expectedVolume -lt 0.005) $expectedVolume $(if ($stl) { $stl.signed_volume_mm3 } else { 'missing' })
        $ringOk = $stl -and $stl.inner_ring.top.count -gt 0 -and $stl.inner_ring.bottom.count -gt 0 -and
            [math]::Abs([double]$stl.inner_ring.top.diameter_min - 5.0) -le 0.05 -and
            [math]::Abs([double]$stl.inner_ring.top.diameter_max - 5.0) -le 0.05 -and
            [math]::Abs([double]$stl.inner_ring.bottom.diameter_min - 5.0) -le 0.05 -and
            [math]::Abs([double]$stl.inner_ring.bottom.diameter_max - 5.0) -le 0.05
        Add-Check $checks 'stl_bore_ring_5mm' $ringOk '5.0 +/- 0.05 top and bottom' $(if ($stl) { "top $($stl.inner_ring.top.diameter_min)..$($stl.inner_ring.top.diameter_max); bottom $($stl.inner_ring.bottom.diameter_min)..$($stl.inner_ring.bottom.diameter_max)" } else { 'missing' })
        Add-Check $checks 'stl_canonical_geometry_hash' ($stl -and $stl.canonical_geometry_sha256) 'recorded' $(if ($stl) { $stl.canonical_geometry_sha256 } else { 'missing' })
    }

    $buildResults = if (Test-Path (Join-Path $stage 'build-results.json')) { @(Read-JsonFile (Join-Path $stage 'build-results.json')) } else { @() }
    $exportResults = if (Test-Path (Join-Path $stage 'export-results.json')) { @(Read-JsonFile (Join-Path $stage 'export-results.json')) } else { @() }
    $warnings = Get-Warnings -BuildResults $buildResults -EvalJson $evalJson -ExportResults $exportResults -StderrText ($build.Stderr + $history.Stderr + $eval.Stderr + $export.Stderr)
    Add-Check $checks 'no_skipped_body_warnings' (@($warnings | Where-Object { $_ -match '(?i)skip|body' }).Count -eq 0) 'none' (($warnings | Where-Object { $_ -match '(?i)skip|body' }) -join ' | ')

    Complete-Run -Id $Id -Stage $stage -Checks $checks -Kind 'clean-5mm' -Extra @{
        started_utc = $started; warnings = $warnings; notes = @("cache-free native document: $cachefree"); saved_doc_sha256 = $savedSha
    }
    $stlJson = $null
    if (Test-Path (Join-Path $stage 'stl-measure.json')) { $stlJson = Read-JsonFile (Join-Path $stage 'stl-measure.json') }
    return [pscustomobject]@{ Stage = $stage; Eval = $evalJson; Stl = $stlJson; Checks = $checks }
}

function Invoke-Plate8Run {
    param([string]$Id, [string]$SourceCachefree)
    $stage = New-Stage $Id
    $log = Join-Path $stage 'commands.log'
    $started = (Get-Date).ToUniversalTime().ToString('o')
    $checks = [System.Collections.Generic.List[object]]::new()

    $source = Join-Path $stage 'plate5-source.sc'
    Copy-Item -LiteralPath $SourceCachefree -Destination $source
    $sourceSha = Get-Sha $source
    $changeScript = @{ commands = @(@{ command = 'parameters.change'; params = @{ name = 'bore_d'; expression = '8 mm' } }) }
    Write-JsonFile (Join-Path $stage 'change8.json') $changeScript

    $change = Invoke-Logged -Stage $stage -Log $log -Name 'change8' `
        -CliArgs @('run', (Join-Path $stage 'change8.json'), '--in', $source, '--save', (Join-Path $stage 'plate8.sc'),
                   '--results', '--json-out', (Join-Path $stage 'change8-results.json'))
    Add-Check $checks 'change_process_exit' ($change.ExitCode -eq 0) 0 $change.ExitCode
    Add-Check $checks 'source_document_unchanged' ((Get-Sha $source) -eq $sourceSha) $sourceSha (Get-Sha $source)

    $saved = Join-Path $stage 'plate8.sc'
    $params = @{ path = (Join-Path $stage 'plate8-cachefree.sc'); cache = $false; overwrite = $true } | ConvertTo-Json -Compress
    $strip = Invoke-Logged -Stage $stage -Log $log -Name 'save-cachefree' -CliArgs @('exec', '--in', $saved, 'file.save_as', $params)
    $cachefree = Join-Path $stage 'plate8-cachefree.sc'
    Add-Check $checks 'cachefree_save_exit' ($strip.ExitCode -eq 0) 0 $strip.ExitCode

    $history = Invoke-Logged -Stage $stage -Log $log -Name 'history' -CliArgs @('script', $cachefree, '--out', (Join-Path $stage 'history.json'))
    $eval = Invoke-Logged -Stage $stage -Log $log -Name 'eval' -CliArgs @('eval', '--in', $cachefree, '--json-out', (Join-Path $stage 'eval.json'))
    $textconv = Invoke-Logged -Stage $stage -Log $log -Name 'textconv' -CliArgs @('textconv', $cachefree)
    [IO.File]::WriteAllText((Join-Path $stage 'plate8.textconv.txt'), $textconv.Stdout, [Text.UTF8Encoding]::new($false))
    Add-Check $checks 'cold_reopen_exits' (($history.ExitCode -eq 0) -and ($eval.ExitCode -eq 0) -and ($textconv.ExitCode -eq 0)) '0,0,0' "$($history.ExitCode),$($eval.ExitCode),$($textconv.ExitCode)"

    $exportScript = @{
        commands = @(
            @{ command = 'file.export_step'; params = @{ path = (Join-Path $stage 'plate8.step') } },
            @{ command = 'file.export_stl'; params = @{ path = (Join-Path $stage 'plate8.stl') } }
        )
    }
    Write-JsonFile (Join-Path $stage 'export.json') $exportScript
    $export = Invoke-Logged -Stage $stage -Log $log -Name 'export' `
        -CliArgs @('run', (Join-Path $stage 'export.json'), '--in', $cachefree, '--results', '--json-out', (Join-Path $stage 'export-results.json'))

    $evalJson = if (Test-Path (Join-Path $stage 'eval.json')) { Read-JsonFile (Join-Path $stage 'eval.json') } else { $null }
    $doc = $null
    if ($textconv.Stdout) { $doc = Get-TextconvDocument $textconv.Stdout }
    if ($doc) { Get-DocChecks -Doc $doc -Diameter 8.0 -Checks $checks }

    $historyJson = if (Test-Path (Join-Path $stage 'history.json')) { Read-JsonFile (Join-Path $stage 'history.json') } else { $null }
    Add-Check $checks 'history_design_format' ($historyJson -and $historyJson.about.format -eq 'solidcraft/75') 'solidcraft/75' $(if ($historyJson) { $historyJson.about.format } else { 'missing' })

    $body = if ($evalJson) { @($evalJson.bodies)[0] } else { $null }
    $expectedVolume = Get-AnalyticVolume 8.0
    Add-Check $checks 'body_count' ($evalJson -and $evalJson.body_count -eq 1) 1 $(if ($evalJson) { $evalJson.body_count } else { 'missing' })
    Add-Check $checks 'body_closed' ($body -and $body.closed -eq $true) $true $(if ($body) { $body.closed } else { 'missing' })
    Add-Check $checks 'volume_within_0.5pct' ($body -and [math]::Abs([double]$body.volume_mm3 - $expectedVolume) / $expectedVolume -lt 0.005) $expectedVolume $(if ($body) { $body.volume_mm3 } else { 'missing' })
    Add-Check $checks 'bbox_50x50x10' ($body -and [math]::Abs($body.bbox.max[0] - 50) -lt 1e-6 -and [math]::Abs($body.bbox.max[1] - 50) -lt 1e-6 -and [math]::Abs($body.bbox.max[2] - 10) -lt 1e-6) '50,50,10' $(if ($body) { "$($body.bbox.min)..$($body.bbox.max)" } else { 'missing' })
    Add-Check $checks 'reopened_param_bore_d' ($evalJson -and @($evalJson.params | Where-Object { $_.name -eq 'bore_d' -and $_.expression -eq '8 mm' }).Count -eq 1) 'bore_d = 8 mm' $(if ($evalJson) { (@($evalJson.params | Where-Object { $_.name -eq 'bore_d' })[0]).expression } else { 'missing' })
    # unchanged envelope parameters
    $envOk = $evalJson -and @($evalJson.params | Where-Object { $_.name -eq 'plate_w' -and $_.value -eq 50 }).Count -eq 1 -and
        @($evalJson.params | Where-Object { $_.name -eq 'plate_d' -and $_.value -eq 50 }).Count -eq 1 -and
        @($evalJson.params | Where-Object { $_.name -eq 'plate_h' -and $_.value -eq 10 }).Count -eq 1
    Add-Check $checks 'envelope_params_unchanged' $envOk 'plate_w=50, plate_d=50, plate_h=10' 'checked'

    if ($body) {
        $cyl = $null
        $faceResults = @()
        for ($i = 0; $i -lt [int]$body.faces; $i++) {
            $measureParams = @{ items = @(@{ type = 'face'; body = 'Plate'; index = $i }) } | ConvertTo-Json -Depth 5 -Compress
            $measure = Invoke-Logged -Stage $stage -Log $log -Name "measure-face-$i" -CliArgs @('exec', '--in', $cachefree, 'inspect.measure', $measureParams)
            $mJson = Read-FirstJson $measure.Stdout
            if ($mJson) {
                $faceResults += $mJson
                foreach ($it in @($mJson.items)) { if ($it.PSObject.Properties['diameter']) { $cyl = $it } }
            }
        }
        Write-JsonFile (Join-Path $stage 'measure-faces.json') @($faceResults)
        Add-Check $checks 'measured_bore_diameter' ($cyl -and [math]::Abs([double]$cyl.diameter - 8.0) -le 0.05) '8.0 +/- 0.05' $(if ($cyl) { $cyl.diameter } else { 'missing' })
        Add-Check $checks 'bore_center' ($cyl -and [math]::Abs($cyl.center[0] - 25) -lt 1e-6 -and [math]::Abs($cyl.center[1] - 25) -lt 1e-6) '25,25' $(if ($cyl) { "$($cyl.center[0]),$($cyl.center[1])" } else { 'missing' })
    }

    $stepPath = Join-Path $stage 'plate8.step'; $stlPath = Join-Path $stage 'plate8.stl'
    Add-Check $checks 'export_exit' ($export.ExitCode -eq 0) 0 $export.ExitCode
    Add-Check $checks 'step_exists' (Test-Path -LiteralPath $stepPath) $true (Test-Path -LiteralPath $stepPath)
    Add-Check $checks 'stl_exists' (Test-Path -LiteralPath $stlPath) $true (Test-Path -LiteralPath $stlPath)
    if (Test-Path -LiteralPath $stepPath) {
        $stepText = [IO.File]::ReadAllText($stepPath)
        $radii = [regex]::Matches($stepText, "CYLINDRICAL_SURFACE\('[^']*',#\d+,([0-9.]+)\)") | ForEach-Object { [double]$_.Groups[1].Value }
        Add-Check $checks 'step_cylinder_radius' (@($radii | Where-Object { [math]::Abs($_ - 4.0) -lt 1e-6 }).Count -ge 1) '4.0' (($radii | ForEach-Object { $_.ToString() }) -join ',')
    }
    if (Test-Path -LiteralPath $stlPath) {
        $stlMeasurePath = Join-Path $stage 'stl-measure.json'
        & python (Join-Path $PSScriptRoot 'measure_stl.py') $stlPath --json-out $stlMeasurePath | Out-Null
        Add-Content -LiteralPath $log -Value ("[" + (Get-Date).ToUniversalTime().ToString('o') + "] python measure_stl.py $stlPath --json-out $stlMeasurePath")
        $stl = if (Test-Path $stlMeasurePath) { Read-JsonFile $stlMeasurePath } else { $null }
        Add-Check $checks 'stl_closed' ($stl -and $stl.closed -eq $true -and $stl.open_edges -eq 0 -and $stl.nonmanifold_edges -eq 0) 'closed' $(if ($stl) { "closed=$($stl.closed) open=$($stl.open_edges)" } else { 'missing' })
        Add-Check $checks 'stl_volume_within_0.5pct' ($stl -and [math]::Abs([double]$stl.signed_volume_mm3 - $expectedVolume) / $expectedVolume -lt 0.005) $expectedVolume $(if ($stl) { $stl.signed_volume_mm3 } else { 'missing' })
        $ringOk = $stl -and $stl.inner_ring.top.count -gt 0 -and $stl.inner_ring.bottom.count -gt 0 -and
            [math]::Abs([double]$stl.inner_ring.top.diameter_min - 8.0) -le 0.05 -and
            [math]::Abs([double]$stl.inner_ring.top.diameter_max - 8.0) -le 0.05 -and
            [math]::Abs([double]$stl.inner_ring.bottom.diameter_min - 8.0) -le 0.05 -and
            [math]::Abs([double]$stl.inner_ring.bottom.diameter_max - 8.0) -le 0.05
        Add-Check $checks 'stl_bore_ring_8mm' $ringOk '8.0 +/- 0.05 top and bottom' $(if ($stl) { "top $($stl.inner_ring.top.diameter_min)..$($stl.inner_ring.top.diameter_max); bottom $($stl.inner_ring.bottom.diameter_min)..$($stl.inner_ring.bottom.diameter_max)" } else { 'missing' })
    }

    $changeResults = if (Test-Path (Join-Path $stage 'change8-results.json')) { @(Read-JsonFile (Join-Path $stage 'change8-results.json')) } else { @() }
    $exportResults = if (Test-Path (Join-Path $stage 'export-results.json')) { @(Read-JsonFile (Join-Path $stage 'export-results.json')) } else { @() }
    $warnings = Get-Warnings -BuildResults $changeResults -EvalJson $evalJson -ExportResults $exportResults -StderrText ($change.Stderr + $history.Stderr + $eval.Stderr + $export.Stderr)
    Add-Check $checks 'no_skipped_body_warnings' (@($warnings | Where-Object { $_ -match '(?i)skip|body' }).Count -eq 0) 'none' (($warnings | Where-Object { $_ -match '(?i)skip|body' }) -join ' | ')

    Complete-Run -Id $Id -Stage $stage -Checks $checks -Kind 'headless-edit-8mm' -Extra @{
        started_utc = $started; warnings = $warnings; notes = @("edited from $SourceCachefree"; "source sha256 $sourceSha")
    }
    return [pscustomobject]@{ Stage = $stage; Eval = $evalJson }
}

function Invoke-FailureRun {
    param(
        [string]$Id,
        [string]$Kind,
        [string]$SourceLastGood,
        [string]$StepScriptJson,
        [string]$ExpectedPattern,
        [switch]$ExpectSuccess
    )
    $stage = New-Stage $Id
    $log = Join-Path $stage 'commands.log'
    $started = (Get-Date).ToUniversalTime().ToString('o')
    $checks = [System.Collections.Generic.List[object]]::new()

    $lastGood = Join-Path $stage 'last-good.sc'
    Copy-Item -LiteralPath $SourceLastGood -Destination $lastGood
    $beforeSha = Get-Sha $lastGood
    Write-JsonFile (Join-Path $stage 'step.json') (ConvertFrom-Json -InputObject $StepScriptJson)
    $target = Join-Path $stage 'should-not-exist.sc'

    $r = Invoke-Logged -Stage $stage -Log $log -Name 'failing-step' `
        -CliArgs @('run', (Join-Path $stage 'step.json'), '--in', $lastGood, '--save', $target, '--results', '--json-out', (Join-Path $stage 'failing-results.json'))
    $combined = $r.Stdout + "`n" + $r.Stderr
    [IO.File]::WriteAllText((Join-Path $stage 'failing-output.txt'), $combined, [Text.UTF8Encoding]::new($false))

    if ($ExpectSuccess) {
        Add-Check $checks 'process_exit' ($r.ExitCode -eq 0) 0 $r.ExitCode
    } else {
        Add-Check $checks 'process_fails' ($r.ExitCode -ne 0) 'non-zero' $r.ExitCode
        Add-Check $checks 'artifacts_unchanged' ((Get-Sha $lastGood) -eq $beforeSha -and -not (Test-Path -LiteralPath $target)) 'last-good unchanged, no save written' "changed=$((Get-Sha $lastGood) -ne $beforeSha) saved=$(Test-Path -LiteralPath $target)"
        Add-Check $checks 'actionable_error' ($combined -match $ExpectedPattern) $ExpectedPattern ($combined.Trim() -replace '\s+', ' ')
    }
    $warnings = Get-Warnings -BuildResults @() -EvalJson $null -ExportResults @() -StderrText $r.Stderr

    Complete-Run -Id $Id -Stage $stage -Checks $checks -Kind $Kind -Extra @{
        started_utc = $started; warnings = $warnings
        notes = @("last-good sha256 before: $beforeSha"); expected = $ExpectedPattern
    }
    return [pscustomobject]@{ Stage = $stage; ExitCode = $r.ExitCode; Output = $combined }
}

function Invoke-InterruptionRun {
    param([string]$Id, [string]$SourceLastGood)
    $stage = New-Stage $Id
    $log = Join-Path $stage 'commands.log'
    $started = (Get-Date).ToUniversalTime().ToString('o')
    $checks = [System.Collections.Generic.List[object]]::new()

    $lastGood = Join-Path $stage 'last-good.sc'
    Copy-Item -LiteralPath $SourceLastGood -Destination $lastGood
    $beforeSha = Get-Sha $lastGood

    # 800 boxes take long enough to guarantee the save point is not reached.
    $cmds = @()
    for ($i = 0; $i -lt 800; $i++) {
        $x = ($i % 20) * 3.0; $y = ([math]::Floor($i / 20) % 20) * 3.0; $z = [math]::Floor($i / 400) * 3.0
        $cmds += @{ command = 'solid.box'; params = @{ length = '2 mm'; width = '2 mm'; height = '2 mm'; corner = @($x, $y, $z); body_name = "B$i"; name = "B$i" } }
    }
    Write-JsonFile (Join-Path $stage 'heavy.json') @{ commands = $cmds }

    $target = Join-Path $stage 'interrupted.sc'
    $psi = [System.Diagnostics.ProcessStartInfo]::new()
    $psi.FileName = $script:Exe
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    foreach ($a in @('run', (Join-Path $stage 'heavy.json'), '--save', $target, '--quiet')) { [void]$psi.ArgumentList.Add([string]$a) }
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $p = [System.Diagnostics.Process]::Start($psi)
    Start-Sleep -Seconds 3
    $aliveAtKill = -not $p.HasExited
    if ($aliveAtKill) { try { $p.Kill($true) } catch { } }
    $p.WaitForExit()
    $sw.Stop()
    Add-Content -LiteralPath $log -Value ("[" + (Get-Date).ToUniversalTime().ToString('o') + "] STARTED then KILLED after 3s: " + $script:Exe + " run heavy.json --save interrupted.sc --quiet (pid $($p.Id))")
    [IO.File]::WriteAllText((Join-Path $stage 'interruption.txt'), "pid=$($p.Id)`nalive_at_kill=$aliveAtKill`nelapsed_ms=$($sw.ElapsedMilliseconds)`nexit_code=$($p.ExitCode)`ntarget_exists=$(Test-Path -LiteralPath $target)`n", [Text.UTF8Encoding]::new($false))

    Add-Check $checks 'process_was_running_when_killed' $aliveAtKill $true $aliveAtKill
    Add-Check $checks 'no_partial_save' (-not (Test-Path -LiteralPath $target)) 'no interrupted.sc' (Test-Path -LiteralPath $target)
    Add-Check $checks 'last_good_unchanged' ((Get-Sha $lastGood) -eq $beforeSha) $beforeSha (Get-Sha $lastGood)

    Complete-Run -Id $Id -Stage $stage -Checks $checks -Kind 'interruption-before-save' -Extra @{
        started_utc = $started; warnings = @(); notes = @("killed pid $($p.Id) after 3 s"; "last-good sha256 $beforeSha")
    }
}

function Invoke-SafeRetry {
    param([string]$Id, [string]$Note)
    $stage = New-Stage $Id
    $log = Join-Path $stage 'commands.log'
    $started = (Get-Date).ToUniversalTime().ToString('o')
    $checks = [System.Collections.Generic.List[object]]::new()
    Write-JsonFile (Join-Path $stage 'build.json') $BuildCommands
    $retry = Invoke-Logged -Stage $stage -Log $log -Name 'retry-build' `
        -CliArgs @('run', (Join-Path $stage 'build.json'), '--save', (Join-Path $stage 'plate5.sc'),
                   '--results', '--json-out', (Join-Path $stage 'build-results.json'))
    $eval = Invoke-Logged -Stage $stage -Log $log -Name 'eval' `
        -CliArgs @('eval', '--in', (Join-Path $stage 'plate5.sc'), '--json-out', (Join-Path $stage 'eval.json'))
    $evalJson = if (Test-Path (Join-Path $stage 'eval.json')) { Read-JsonFile (Join-Path $stage 'eval.json') } else { $null }
    $body = if ($evalJson) { @($evalJson.bodies)[0] } else { $null }
    $expected = Get-AnalyticVolume 5.0
    Add-Check $checks 'retry_exit' ($retry.ExitCode -eq 0) 0 $retry.ExitCode
    Add-Check $checks 'retry_volume' ($body -and [math]::Abs([double]$body.volume_mm3 - $expected) / $expected -lt 0.005) $expected $(if ($body) { $body.volume_mm3 } else { 'missing' })
    Complete-Run -Id $Id -Stage $stage -Checks $checks -Kind 'safe-retry' -Extra @{ started_utc = $started; warnings = @(); notes = @($Note) }
}

# --------------------------------------------------------------------------
# 4. clean 5 mm repeats
# --------------------------------------------------------------------------
$repeatResults = @()
foreach ($n in 1..3) {
    Write-Host "== plate 5 mm repeat $n =="
    $repeatResults += Invoke-PlateBuild -Id "plate-5mm-rep$n"
}

# geometry equivalence across repeats
$repChecks = [System.Collections.Generic.List[object]]::new()
$hashes = @($repeatResults | ForEach-Object { if ($_.Stl) { $_.Stl.canonical_geometry_sha256 } })
$volumes = @($repeatResults | ForEach-Object { if ($_.Eval) { @($_.Eval.bodies)[0].volume_mm3 } })
$hashOk = ($hashes.Count -eq 3 -and (@($hashes | Select-Object -Unique).Count -eq 1))
$volOk = ($volumes.Count -eq 3 -and (($volumes | Measure-Object -Maximum).Maximum - ($volumes | Measure-Object -Minimum).Minimum) -lt 1e-9)
Add-Check $repChecks 'three_repeats_same_canonical_mesh' $hashOk 'one canonical geometry hash' ($hashes -join ',')
Add-Check $repChecks 'three_repeats_same_volume' $volOk 'identical volumes' ($volumes -join ',')
Write-JsonFile (Join-Path $EvidenceDir 'repeat-comparison.json') ([ordered]@{
    canonical_geometry_sha256 = $hashes; volumes_mm3 = $volumes
    same_canonical_mesh = $hashOk; same_volume = $volOk
    checks = @($repChecks)
})
if (@($repChecks | Where-Object { -not $_.pass }).Count -gt 0) { $script:AnyFailure = $true }

# --------------------------------------------------------------------------
# 5. 8 mm headless edit from the saved 5 mm document
# --------------------------------------------------------------------------
Write-Host "== plate 8 mm edit =="
$sourceCachefree = Join-Path $repeatResults[0].Stage 'plate5-cachefree.sc'
$run8 = Invoke-Plate8Run -Id 'plate-8mm-01' -SourceCachefree $sourceCachefree

# --------------------------------------------------------------------------
# 6. failure cases, each with a safe retry in its own fresh stage
# --------------------------------------------------------------------------
Write-Host "== failure cases =="
$lastGood = $sourceCachefree

$neg = Invoke-FailureRun -Id 'fails-invalid-diameter' -Kind 'failure-invalid-diameter' -SourceLastGood $lastGood `
    -StepScriptJson '{"commands":[{"command":"parameters.change","params":{"name":"bore_d","expression":"-5 mm"}}]}' `
    -ExpectedPattern 'invalid value: dimension value -5'
$zero = Invoke-FailureRun -Id 'fails-zero-diameter' -Kind 'failure-zero-diameter' -SourceLastGood $lastGood `
    -StepScriptJson '{"commands":[{"command":"parameters.change","params":{"name":"bore_d","expression":"0 mm"}}]}' `
    -ExpectedPattern 'shrink bore_circle to a point'
$broken = Invoke-FailureRun -Id 'fails-broken-reference' -Kind 'failure-broken-reference' -SourceLastGood $lastGood `
    -StepScriptJson '{"commands":[{"command":"solid.extrude","params":{"sketch":"NoSuchSketch","distance":"plate_h","operation":"cut"}}]}' `
    -ExpectedPattern 'no sketch `NoSuchSketch`'
$unsupported = Invoke-FailureRun -Id 'fails-unsupported-operation' -Kind 'failure-unsupported-operation' -SourceLastGood $lastGood `
    -StepScriptJson '{"commands":[{"command":"solid.nonexistent","params":{}}]}' `
    -ExpectedPattern 'unknown command `solid.nonexistent`'
$unsupportedFmt = Invoke-FailureRun -Id 'fails-unsupported-format' -Kind 'failure-unsupported-format' -SourceLastGood $lastGood `
    -StepScriptJson '{"commands":[{"command":"file.export","params":{"path":"bad.fcstd","format":"fcstd"}}]}' `
    -ExpectedPattern 'fcstd'
Invoke-InterruptionRun -Id 'fails-interruption' -SourceLastGood $lastGood | Out-Null

# Safe retries: one fresh stage for every failure case.
Write-Host "== retries =="
Invoke-SafeRetry -Id 'retry-invalid-diameter' -Note 'clean 5 mm build after a rejected -5 mm diameter'
Invoke-SafeRetry -Id 'retry-zero-diameter' -Note 'clean 5 mm build after a rejected 0 mm diameter'
Invoke-SafeRetry -Id 'retry-broken-reference' -Note 'clean 5 mm build after a broken sketch reference'
Invoke-SafeRetry -Id 'retry-unsupported-operation' -Note 'clean 5 mm build after an unknown command'
Invoke-SafeRetry -Id 'retry-unsupported-format' -Note 'clean 5 mm build after a refused export format'
Invoke-SafeRetry -Id 'retry-interruption' -Note 'clean 5 mm build after the killed pre-save process'

# --------------------------------------------------------------------------
# 7. boundary observation: the CLI accepts a 60 mm bore on a 50 mm plate
# --------------------------------------------------------------------------
Write-Host "== boundary observation: 60 mm bore =="
$obsStage = New-Stage 'observations-bore-60mm'
$logO = Join-Path $obsStage 'commands.log'
$startedO = (Get-Date).ToUniversalTime().ToString('o')
$obsChecks = [System.Collections.Generic.List[object]]::new()
Copy-Item -LiteralPath $lastGood -Destination (Join-Path $obsStage 'plate5-source.sc')
Write-JsonFile (Join-Path $obsStage 'change60.json') @{ commands = @(@{ command = 'parameters.change'; params = @{ name = 'bore_d'; expression = '60 mm' } }) }
$obs = Invoke-Logged -Stage $obsStage -Log $logO -Name 'change60' -CliArgs @('run', (Join-Path $obsStage 'change60.json'), '--in', (Join-Path $obsStage 'plate5-source.sc'), '--save', (Join-Path $obsStage 'plate60.sc'), '--results', '--json-out', (Join-Path $obsStage 'change60-results.json'))
$obsEval = Invoke-Logged -Stage $obsStage -Log $logO -Name 'eval' -CliArgs @('eval', '--in', (Join-Path $obsStage 'plate60.sc'), '--json-out', (Join-Path $obsStage 'eval.json'))
$obsEvalJson = if (Test-Path (Join-Path $obsStage 'eval.json')) { Read-JsonFile (Join-Path $obsStage 'eval.json') } else { $null }
Add-Check $obsChecks 'accepted_without_error' ($obs.ExitCode -eq 0) 'exit 0 (observed)' $obs.ExitCode
Add-Check $obsChecks 'body_count_after_oversize_bore' ($obsEvalJson -and $obsEvalJson.body_count -gt 1) 'more than 1 (observed)' $(if ($obsEvalJson) { $obsEvalJson.body_count } else { 'missing' })
Complete-Run -Id 'observations-bore-60mm' -Stage $obsStage -Checks $obsChecks -Kind 'boundary-observation' -Extra @{
    started_utc = $startedO; warnings = @(); notes = @('60 mm bore on a 50 mm plate is accepted; the plate splits into four bodies with no error')
}

# --------------------------------------------------------------------------
# 8. aggregate manifest and warnings
# --------------------------------------------------------------------------
$experiment = [ordered]@{
    experiment = 'solidcraft-headless-plate'
    pin = [ordered]@{ repository = 'https://github.com/tangency-labs/solidcraft'; tag = $ReleaseTag; commit = '4ae1032cb75d15c45d07621107834ada04294aa7' }
    host = [ordered]@{ os = [System.Environment]::OSVersion.VersionString; powershell = $PSVersionTable.PSVersion.ToString() }
    generated_utc = (Get-Date).ToUniversalTime().ToString('o')
    assets = $assetRecords
    tool = [ordered]@{ version = $versionLine; exe = $script:Exe; exe_sha256 = $exeSha; exe_bytes = $exeBytes; design_format = 'solidcraft/75'; container_format = 'solidcraft-container/1' }
    analytics = [ordered]@{ volume_5mm_mm3 = (Get-AnalyticVolume 5.0); volume_8mm_mm3 = (Get-AnalyticVolume 8.0); envelope = '50 x 50 x 10 mm' }
    runs = @($script:AllRuns)
    warnings = @($script:AllWarnings)
    all_complete = (-not $script:AnyFailure)
}
Write-JsonFile (Join-Path $EvidenceDir 'manifest.json') $experiment
Write-JsonFile (Join-Path $EvidenceDir 'warnings.json') @($script:AllWarnings)

Write-Host ""
if ($script:AnyFailure) {
    Write-Host "RESULT: incomplete runs present; see evidence\manifest.json"
    exit 1
}
Write-Host "RESULT: all runs complete"
exit 0
