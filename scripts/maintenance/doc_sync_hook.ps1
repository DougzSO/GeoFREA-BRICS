# Claude Code hook wrapper for doc_sync (SessionStart and Stop).
# Light by design: no tests, no pipelines, no data processing. The hook payload arrives on stdin and
# is forwarded unchanged. The exit code of doc_sync is preserved; a launch failure never blocks.
# Plain param block on purpose: an advanced (attributed) script would reject the piped hook payload.
param([string]$Event)
if ($Event -notin @('SessionStart', 'Stop')) { exit 0 }

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { $python = 'python' }
$command = if ($Event -eq 'SessionStart') { 'session-start' } else { 'stop-check' }
$script = Join-Path $PSScriptRoot 'doc_sync.py'

$payload = ($input | Out-String)
try {
    $syncScript = Join-Path $PSScriptRoot 'status_sync.py'
    $syncOutput = & $python -I $syncScript --root $root 2>&1
    $syncCode = $LASTEXITCODE
    if ($syncCode -ne 0) {
        if ($Event -eq 'Stop') {
            $active = $false
            try { $active = [bool](($payload | ConvertFrom-Json).stop_hook_active) } catch { }
            if ($active) { '{"systemMessage":"status_sync failed; projection is not confirmed."}' }
            else { '{"decision":"block","reason":"status_sync failed; projection is not confirmed."}' }
        }
        else {
            '{"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext":"status_sync failed; projection is not confirmed."}}'
        }
        exit 0
    }
    $payload | & $python -I $script --root $root $command --hook
    exit $LASTEXITCODE
}
catch {
    # Best-effort evidence of a launch error; only the four allowed fields are written.
    try {
        $line = '{"event": "' + $Event + '", "ts": "' + (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') + '", "outcome": "error", "exit_code": 0}'
        Add-Content -LiteralPath (Join-Path $root '.claude\doc-sync-events.jsonl') -Value $line -Encoding utf8
    }
    catch { }
    exit 0
}
