param([switch]$WholeRepository)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$env:GIT_TERMINAL_PROMPT = '0'
$env:GCM_INTERACTIVE = 'Never'

$repositoryRoot = $PSScriptRoot
$managedFolderName = 'agent' + [char]0x5B66 + [char]0x4E60
$sourceRoot = Join-Path ([Environment]::GetFolderPath('Desktop')) $managedFolderName
$destinationRoot = Join-Path $repositoryRoot $managedFolderName
$copyHelper = Join-Path $repositoryRoot 'sync_agent_files.ps1'
$expectedOrigin = 'https://github.com/poembelief4/note.git'
$maxRegularGitFileBytes = 100MB
$maxBatchBytes = 1GB

function Invoke-Git {
    param(
        [Parameter(Mandatory = $true)]
        [string[]]$Arguments,

        [int[]]$AllowedExitCodes = @(0)
    )

    & git -C $repositoryRoot @Arguments
    $exitCode = $LASTEXITCODE
    if ($AllowedExitCodes -notcontains $exitCode) {
        throw "git $($Arguments -join ' ') failed with exit code $exitCode."
    }

    return $exitCode
}

function Test-StagedChanges {
    & git -C $repositoryRoot diff --cached --quiet
    $exitCode = $LASTEXITCODE
    if ($exitCode -eq 0) {
        return $false
    }
    if ($exitCode -eq 1) {
        return $true
    }

    throw "Could not inspect staged changes; git diff exited with $exitCode."
}

function Remove-OversizedFilesFromIndex {
    $stagedOutput = & git -C $repositoryRoot diff --cached --name-only --no-renames --diff-filter=AM -z
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not inspect staged file sizes.'
    }

    foreach ($relativePath in ($stagedOutput -split "`0" | Where-Object { $_ })) {
        $absolutePath = Join-Path $repositoryRoot $relativePath
        if ((Test-Path -LiteralPath $absolutePath -PathType Leaf) -and
            (Get-Item -LiteralPath $absolutePath).Length -gt $maxRegularGitFileBytes) {
            $blobBytes = & git -C $repositoryRoot cat-file -s ":$relativePath"
            if ($LASTEXITCODE -ne 0) {
                throw "Could not inspect the staged version of $relativePath."
            }
            if ([long]$blobBytes -gt $maxRegularGitFileBytes) {
                Write-Warning "Skipping file larger than 100 MiB: $relativePath"
                Invoke-Git -Arguments @('--literal-pathspecs', 'restore', '--staged', '--', $relativePath) | Out-Null
            }
        }
    }
}

function Update-FromOrigin {
    Invoke-Git -Arguments @('fetch', 'origin', 'main') | Out-Null

    & git -C $repositoryRoot merge-base --is-ancestor origin/main HEAD
    if ($LASTEXITCODE -eq 0) {
        return
    }

    Write-Output 'Integrating remote changes with a safe rebase.'
    & git -C $repositoryRoot rebase origin/main
    if ($LASTEXITCODE -ne 0) {
        & git -C $repositoryRoot rebase --abort | Out-Null
        throw 'Rebase conflict. The rebase was aborted and nothing was pushed.'
    }
}

function Push-WithOneRetry {
    & git -C $repositoryRoot push origin HEAD:main
    if ($LASTEXITCODE -eq 0) {
        return
    }

    Write-Warning 'Initial push failed; refreshing main and retrying once.'
    Update-FromOrigin
    & git -C $repositoryRoot push origin HEAD:main
    if ($LASTEXITCODE -ne 0) {
        throw 'Push failed after one safe retry.'
    }
}

function Publish-SyncChanges {
    Remove-OversizedFilesFromIndex
    if (Test-StagedChanges) {
        Invoke-Git -Arguments @('commit', '-m', "Auto-sync notes: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz')") | Out-Null
    }

    $aheadCount = & git -C $repositoryRoot rev-list --count origin/main..HEAD
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not determine whether commits need pushing.'
    }
    if ([int]$aheadCount -gt 0) {
        Write-Output "Pushing $aheadCount commit(s) to origin/main."
        Push-WithOneRetry
    }
}

function Publish-FileBatch {
    param([string[]]$Paths)

    $pathList = [IO.Path]::GetTempFileName()
    try {
        [IO.File]::WriteAllText($pathList, ($Paths -join "`0") + "`0", [Console]::OutputEncoding)
        Invoke-Git -Arguments @('--literal-pathspecs', 'add', '-A', "--pathspec-from-file=$pathList", '--pathspec-file-nul') | Out-Null
        Publish-SyncChanges
    }
    finally {
        Remove-Item -LiteralPath $pathList -Force
    }
}

function Sync-RepositoryFiles {
    # Retry any previously committed batch before creating the next push.
    Publish-SyncChanges
    $changedPaths = & git -C $repositoryRoot ls-files --modified --others --exclude-standard --deduplicate -z
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not list repository changes.'
    }

    $batch = [Collections.Generic.List[string]]::new()
    $batchBytes = 0L
    foreach ($relativePath in ($changedPaths -split "`0" | Where-Object { $_ })) {
        $absolutePath = Join-Path $repositoryRoot $relativePath
        $file = Get-Item -LiteralPath $absolutePath -Force -ErrorAction SilentlyContinue
        $fileBytes = 0L
        if ($file -is [IO.FileInfo]) {
            $fileBytes = $file.Length
            if ($fileBytes -gt $maxRegularGitFileBytes) {
                $filter = & git -C $repositoryRoot check-attr filter -- $relativePath
                if ($LASTEXITCODE -ne 0) {
                    throw "Could not inspect the Git filter for $relativePath."
                }
                if ($filter -notlike '*: filter: lfs') {
                    Write-Warning "Skipping file larger than 100 MiB: $relativePath"
                    continue
                }
                $fileBytes = 0L
            }
        }

        if ($batchBytes + $fileBytes -gt $maxBatchBytes) {
            Publish-FileBatch -Paths $batch.ToArray()
            $batch.Clear()
            $batchBytes = 0L
        }
        $batch.Add($relativePath)
        $batchBytes += $fileBytes
    }

    if ($batch.Count -gt 0) {
        Publish-FileBatch -Paths $batch.ToArray()
    }
}

function Invoke-Sync {
    Write-Output ''
    Write-Output "==== [$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz')] GitAutoSync started ===="

    Invoke-Git -Arguments @('rev-parse', '--is-inside-work-tree') | Out-Null
    $originUrl = & git -C $repositoryRoot remote get-url --push origin
    if ($LASTEXITCODE -ne 0 -or $originUrl -ne $expectedOrigin) {
        throw "origin must be $expectedOrigin but is $originUrl."
    }
    $branch = & git -C $repositoryRoot symbolic-ref --quiet --short HEAD
    if ($LASTEXITCODE -ne 0 -or $branch -ne 'main') {
        throw 'The repository must be on the main branch.'
    }

    foreach ($operationPath in @('.git\rebase-merge', '.git\rebase-apply', '.git\MERGE_HEAD', '.git\CHERRY_PICK_HEAD', '.git\REVERT_HEAD')) {
        if (Test-Path -LiteralPath (Join-Path $repositoryRoot $operationPath)) {
            throw "A Git operation is already in progress: $operationPath"
        }
    }

    if ($WholeRepository) {
        Update-FromOrigin
        Sync-RepositoryFiles
    }
    else {
        $mirrorStatus = @(& git -C $repositoryRoot status --porcelain -- $managedFolderName)
        if ($LASTEXITCODE -ne 0) {
            throw 'Could not inspect the managed mirror.'
        }
        if ($mirrorStatus.Count -gt 0) {
            throw 'The managed agent study mirror has local edits. Edit the source folder instead.'
        }

        Update-FromOrigin

        & $copyHelper -SourceRoot $sourceRoot -DestinationRoot $destinationRoot
        if (-not $?) {
            throw 'Agent study file validation or copy failed.'
        }

        # The manual mirror sync stages only files in the managed folder.
        Invoke-Git -Arguments @('add', '--', $managedFolderName) | Out-Null
        Publish-SyncChanges
    }

    Write-Output "==== [$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz')] GitAutoSync completed ===="
}

try {
    Invoke-Sync
    exit 0
}
catch {
    Write-Error $_.Exception.Message -ErrorAction Continue
    exit 1
}
