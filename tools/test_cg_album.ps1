#requires -Version 7.0
# Real mod code with an in-memory album. No local game profile, game install or save is modified.
param([string]$Managed=(Join-Path $PSScriptRoot '../../Probably Stolen_Data/Managed'))
. (Join-Path $PSScriptRoot 'test_runtime_flows.ps1') -Managed (Resolve-Path $Managed).Path -SmokeOnly
$script:TestPhase='CG album'
$root=Split-Path -Parent $PSScriptRoot
$albumType=[EleanorRomance.ModEntry].Assembly.GetType('EleanorRomance.CgAlbum')
$instanceFlags=[Reflection.BindingFlags]'NonPublic,Instance'
$staticFlags=[Reflection.BindingFlags]'NonPublic,Static'
$routes=$albumType.GetField('Routes',$staticFlags).GetValue($null)
$sync=$albumType.GetMethod('Sync',$instanceFlags)
$count=$albumType.GetProperty('CountAll',$instanceFlags)
$seen=$albumType.GetMethod('Seen',$instanceFlags)
$ctor=$albumType.GetConstructors($instanceFlags)[0]
$store=@{text=$null; writes=0; failRead=$false; failWrite=$false}
$read=[Func[string]]{ if ($store.failRead) { throw 'simulated read error' }; return $store.text }
$write=[Action[string]]{ param($data)
    if ($store.failWrite) { throw 'simulated write error' }
    $store.text=$data; $store.writes++
}
function New-TestAlbum { $ctor.Invoke([object[]]@($read,$write)) }
function Get-AlbumField($obj,$field) { $obj.GetType().GetField($field,$instanceFlags).GetValue($obj) }
function Sync-TestAlbum($obj,[string]$key='') { $sync.Invoke($obj,[object[]]@($key)) }

$album=New-TestAlbum
$keys=@()
$titles=@()
$entries=@()
Assert ($routes.Count -eq 4) 'Expected 4 routes'
foreach ($route in $routes) {
    $photos=Get-AlbumField $route 'Photos'
    Assert ($photos.Count -eq 9) 'Each route needs 9 entries'
    $titles+=Get-AlbumField $route 'Title'
    foreach ($photo in $photos) {
        $keys+=Get-AlbumField $photo 'Key'
        $titles+=Get-AlbumField $photo 'Title'
        $entries+=$photo
        Assert (!$seen.Invoke($album,@($photo))) 'Unexpected early unlock'
    }
}
$plan=Get-Content (Join-Path $root 'docs/CG_CURRENT_PLAN.md') -Raw -Encoding utf8
$expected=@([regex]::Matches($plan,'(?m)^\| \d+ \|.*?`(er_(?:event|ending)_\w+)\.png` \|') | ForEach-Object { $_.Groups[1].Value })
Assert (($keys|Sort-Object -Unique).Count -eq 36 -and ($expected -join '|') -ceq ($keys -join '|')) 'Gallery order differs from CG_CURRENT_PLAN'
foreach ($key in $keys) {
    Assert (Test-Path -LiteralPath (Join-Path $root "Textures/Items/$key.png")) "Missing CG $key"
}
$source=(Get-Content (Join-Path $root 'src/CgAlbum*.cs') -Raw -Encoding utf8) -join ' '
$labels=@([regex]::Matches($source,'"(er_album_\w+)"')|ForEach-Object { $_.Groups[1].Value }|Sort-Object -Unique)
foreach ($lang in 'zh','en','ja','ko') {
    $map=@{}
    Import-Csv (Join-Path $root "Localization/$lang.csv") -Header 'key','text' -Encoding utf8 | ForEach-Object { $map[$_.key]=$_.text }
    foreach ($k in ($titles+$labels)) { Assert (![string]::IsNullOrWhiteSpace($map[$k])) "$lang missing $k" }
}
'PASS 4 routes x 9 CGs in the planned order, runtime files and four languages.'

Assert (Sync-TestAlbum $album) 'Fresh album did not open'
Assert (Sync-TestAlbum $album 'er_fake_cg') 'Unrecognized key raised an error'
Assert ($store.writes -eq 0 -and $count.GetValue($album) -eq 0) 'Browsing or missing art granted progress'
foreach ($slot in 16,16,6,27,35,6) { Assert (Sync-TestAlbum $album $keys[$slot]) 'Record failed' }
Assert ($store.writes -eq 4 -and $count.GetValue($album) -eq 4) 'Repeated views were not idempotent'
$reopened=New-TestAlbum
Assert (Sync-TestAlbum $reopened) 'Album failed to reload'
for ($i=0;$i -lt 36;$i++) {
    Assert ($seen.Invoke($reopened,@($entries[$i])) -eq ($i -in 6,16,27,35)) "Wrong unlock at slot $i"
}
Assert ($store.writes -eq 4) 'Review modified the album'
'PASS empty album, exact unlocks, deduplication and cross-session reload.'

$store.text+="`r`nfuture_key`r`n"+$keys[6]
$store.failRead=$true
$retry=New-TestAlbum
Assert (!(Sync-TestAlbum $retry $keys[3])) 'Read failure went unnoticed'
Assert ($store.writes -eq 4 -and $count.GetValue($retry) -eq 1) 'Read failure clobbered storage or lost this viewing'
$store.failRead=$false
$store.failWrite=$true
Assert (!(Sync-TestAlbum $retry)) 'Write failure went unnoticed'
Assert ($store.writes -eq 4 -and $count.GetValue($retry) -eq 5) 'Viewings did not merge after recovery'
$store.failWrite=$false
Assert (Sync-TestAlbum $retry) 'Save did not recover on next open'
Assert ($store.writes -eq 5 -and $store.text.Contains('future_key')) 'Lost unknown entries'
foreach ($key in $keys) { Assert (Sync-TestAlbum $retry $key) "Could not unlock $key" }
$complete=New-TestAlbum
Assert ((Sync-TestAlbum $complete) -and $count.GetValue($complete) -eq 36) 'Album cannot reach 36/36'
'PASS storage recovery, preservation of previous keys and 36/36 completion.'

# Guard the story/view boundary in the compiled assembly. The fixture does not run a Unity renderer.
$uiType=GetCType $mod 'EleanorRomance.EndingPageUI'
foreach ($pair in @(@('ShowRoutePage',2),@('SetPage',1),@('GetCgSprite',0))) {
    $calls=($uiType.Methods|Where-Object Name -eq $pair[0]).Body.Instructions |
        Where-Object { $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.Name -eq 'TrackCg' }
    Assert (@($calls).Count -eq $pair[1]) "Unexpected capture paths in $($pair[0])"
}
$view=$mod.MainModule.GetTypes()|Where-Object FullName -like 'EleanorRomance.EndingPageUI/AlbumView*'
$forbidden=@($view.Methods.Body.Instructions | Where-Object {
    $_.Operand -is [Mono.Cecil.MethodReference] -and $_.Operand.Name -in 'TrackCg','ShowRoutePage','ShowStoryScene','ShowChapterPage','BindContinue','SetPage'
})
Assert ($view -and $forbidden.Count -eq 0) 'Album can start a story or grant an unlock'
'PASS capture sites and read-only viewer boundary.'
