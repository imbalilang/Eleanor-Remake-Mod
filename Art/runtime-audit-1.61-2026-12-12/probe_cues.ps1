#requires -Version 7.0
# Offline tag lookup only. Pass -AssemblyPath to retest another build with the same cues.
param(
    [string]$GameManaged = (Join-Path $PSScriptRoot '../../../Probably Stolen_Data/Managed'),
    [string]$AssemblyPath = (Join-Path $PSScriptRoot '../../dist/workshop-1.61/EleanorRomance/EleanorRomance.dll'),
    [switch]$RequireMatch
)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$assemblyFile = (Resolve-Path $AssemblyPath).Path
"SHA256 $((Get-FileHash -LiteralPath $assemblyFile).Hash)"
. (Join-Path $projectRoot 'tools/test_runtime_flows.ps1') -Managed (Resolve-Path $GameManaged).Path -ModDll $assemblyFile -SmokeOnly -ChapterNight
$script:TestPhase = 'CG portrait cues'
$flags = [Reflection.BindingFlags]'Public,NonPublic,Static'
$asm = [EleanorRomance.PortraitExpression].Assembly
$build = $asm.GetType('EleanorRomance.ChapterVisits').GetMethod('DialogueFor',$flags)
$getTag = [EleanorRomance.PortraitExpression].GetMethod('TryGetTag',$flags)
$byKey = $asm.GetType('EleanorRomance.ExpressionContent').GetField('ByKey',$flags).GetValue($null)
$artCues = (Get-Content (Join-Path $projectRoot 'Content/cg_expressions_v1.json') -Encoding utf8 -Raw | ConvertFrom-Json -AsHashtable).scenes
$chapters = $asm.GetType('EleanorRomance.ChapterScripts').GetField('All',$flags).GetValue($null)
# Only the speaker and line number are used here. The two finales are assembled inline in ChapterFinales.cs.
$finaleSpeakers = @{
    dual_final_shop = @('莉迪亚','埃莉诺')
    rev_final_second_knock = @('旁白','埃莉诺','店主','埃莉诺')
}
$summary = foreach ($sceneID in $artCues.Keys) {
  $expectedCount=0
  $tagged=0
  $directCount=0
  foreach ($sectionName in $artCues[$sceneID].Keys) {
    $cues=$artCues[$sceneID][$sectionName]
    if ($finaleSpeakers.ContainsKey($sceneID)) {
      [string[]]$lines = $finaleSpeakers[$sceneID] | ForEach-Object { $_ + '　test' }
    } else {
      $chapter = $chapters | Where-Object { $_.GetType().GetField('Id','Instance,NonPublic').GetValue($_) -eq $sceneID }
      $field = $chapter.GetType().GetField($sectionName,'Instance,NonPublic,IgnoreCase')
      [string[]]$lines = $field.GetValue($chapter)
    }
    $node=$build.Invoke($null,@($sceneID,$sectionName,$lines,$null))
    foreach ($lineNo in $cues.Keys) {
      if ([int]$lineNo -lt 1 -or [int]$lineNo -gt $lines.Count) { throw "Bad cue $sceneID $sectionName $lineNo" }
    }
    for($n=1;$n -le $lines.Count;$n++) {
      if ($cues.Contains([string]$n)) {
        if (!$lines[$n-1].StartsWith('埃莉诺　')) { throw "Check speaker $sceneID $sectionName $n" }
        $expectedCount++
        $correctKey='er_cg_{0}_{1}_{2:D2}' -f $sceneID,$sectionName,$n
        if($byKey[$correctKey] -ne $cues[[string]$n]) {throw $correctKey}
        $probeArgs=@($node,$null,$null)
        if($getTag.Invoke($null,$probeArgs) -and $probeArgs[1] -ceq $byKey[$correctKey]){$tagged++}
        [EleanorRomance.PortraitExpression]::Apply($node,$correctKey,'埃莉诺')
        if($getTag.Invoke($null,$probeArgs) -and $probeArgs[1] -ceq $byKey[$correctKey]){$directCount++}
      }
      $node=$node.nextDialogue
    }
  }
  [pscustomobject]@{Scene=$sceneID;Expected=$expectedCount;ViaDialogueFor=$tagged;ViaCorrectKey=$directCount}
}
$summary | Format-Table
"Total for $($summary.Count) scenes: expected $(($summary.Expected | Measure-Object -Sum).Sum), actual $(($summary.ViaDialogueFor | Measure-Object -Sum).Sum), correct format $(($summary.ViaCorrectKey | Measure-Object -Sum).Sum)"
foreach ($row in $summary) {
    if ($row.ViaCorrectKey -ne $row.Expected) { throw "Control failed for $($row.Scene)" }
    if ($RequireMatch -and $row.ViaDialogueFor -ne $row.Expected) { throw "Cue mismatch for $($row.Scene)" }
}
